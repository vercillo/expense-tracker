
from decimal import Decimal
from calendar import monthrange
from datetime import date
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Sum
from django.db import transaction
from django.utils import timezone

from .forms import (
    RegisterForm,
    TransactionForm,
    CategoryForm,
    RecurringBillForm,
)

from .models import (
    Transaction,
    Budget,
    Category,
    RecurringBill,
)


# ============================================================
# DASHBOARD
# ============================================================

@login_required
def dashboard(request):
    if request.user.is_superuser:
        return redirect("admin_dashboard")

    context = build_dashboard_context(request.user)

    context.update({
        "display_user": request.user,
        "is_admin_view": False,
    })

    return render(request, "core/dashboard.html", context)


# ============================================================
# AUTHENTICATION
# ============================================================

def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("dashboard")
    else:
        form = RegisterForm()

    return render(request, "core/register.html", {"form": form})


def user_login(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("dashboard")
    else:
        form = AuthenticationForm()

    return render(request, "core/login.html", {"form": form})


@require_POST
def user_logout(request):
    logout(request)
    return redirect("login")


# ============================================================
# ADMINISTRATOR DASHBOARD
# ============================================================

@login_required
def admin_dashboard(request):
    if not request.user.is_superuser:
        return redirect("dashboard")

    users = User.objects.filter(
        is_superuser=False
    ).order_by("username")

    return render(
        request,
        "core/admin_dashboard.html",
        {"users": users},
    )


@login_required
def admin_user_dashboard(request, user_id):
    if not request.user.is_superuser:
        return redirect("dashboard")

    selected_user = get_object_or_404(
        User,
        id=user_id,
        is_superuser=False,
    )

    context = build_dashboard_context(selected_user)

    context.update({
        "display_user": selected_user,
        "is_admin_view": True,
    })

    return render(request, "core/dashboard.html", context)


# ============================================================
# RECURRING BILL DATE HELPERS
# ============================================================

def get_next_due_date(bill, current_due_date):
    """
    Calculate the next monthly or yearly occurrence.

    Monthly bills preserve the original day of the month.
    Example: January 31 -> February 28 -> March 31.
    """

    if bill.frequency == RecurringBill.MONTHLY:

        next_month = current_due_date.month + 1
        next_year = current_due_date.year

        if next_month > 12:
            next_month = 1
            next_year += 1

        day = min(
            bill.start_date.day,
            monthrange(next_year, next_month)[1],
        )

        return date(next_year, next_month, day)

    next_year = current_due_date.year + 1

    day = min(
        bill.start_date.day,
        monthrange(
            next_year,
            bill.start_date.month,
        )[1],
    )

    return date(
        next_year,
        bill.start_date.month,
        day,
    )


def advance_recurring_bill(bill):
    """
    Advance the recurring bill after its current occurrence
    has been recorded as paid.
    """

    bill.next_due_date = get_next_due_date(
        bill,
        bill.next_due_date,
    )

    bill.save(update_fields=["next_due_date"])


# ============================================================
# RECURRING BILL PAYMENT PROCESSING
# ============================================================

def record_bill_payment(bill, due_date, payment_date):
    """
    Create one completed expense for a recurring occurrence.

    The unique database constraint on recurring_bill and
    recurring_due_date prevents duplicate payments.
    """

    transaction_record, created = Transaction.objects.get_or_create(
        recurring_bill=bill,
        recurring_due_date=due_date,
        defaults={
            "user": bill.user,
            "category": bill.category,
            "description": bill.description,
            "amount": bill.amount,
            "transaction_type": Transaction.EXPENSE,
            "status": Transaction.COMPLETED,
            "date": payment_date,
        },
    )

    return transaction_record, created


def process_overdue_bills(user):
    """
    Automatically record overdue recurring bills.

    Bills due today remain available for manual confirmation.
    Bills whose due date has passed are automatically recorded.

    If the application was not accessed for several months,
    every missed occurrence is processed separately.
    """

    today = timezone.localdate()

    with transaction.atomic():

        bills = (
            RecurringBill.objects
            .select_for_update()
            .filter(
                user=user,
                is_active=True,
            )
            .order_by("next_due_date")
        )

        for bill in bills:

            while (
                bill.is_active
                and bill.next_due_date < today
            ):

                due_date = bill.next_due_date

                record_bill_payment(
                    bill=bill,
                    due_date=due_date,
                    payment_date=due_date,
                )

                advance_recurring_bill(bill)


# ============================================================
# DASHBOARD FINANCIAL CALCULATIONS
# ============================================================

def build_dashboard_context(user):

    today = timezone.localdate()

    # Automatically process overdue bills before calculating totals.
    process_overdue_bills(user)

    monthly_transactions = Transaction.objects.filter(
        user=user,
        status=Transaction.COMPLETED,
        date__year=today.year,
        date__month=today.month,
    )

    monthly_income = (
        monthly_transactions
        .filter(transaction_type=Transaction.INCOME)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    monthly_expenses = (
        monthly_transactions
        .filter(transaction_type=Transaction.EXPENSE)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    # --------------------------------------------------------
    # EXPENSES BY CATEGORY
    # --------------------------------------------------------

    category_totals = (
        monthly_transactions
        .filter(transaction_type=Transaction.EXPENSE)
        .values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )

    category_colors = [
        "#3689CC",
        "#B9DCFF",
        "#173B5E",
        "#8BC5F5",
        "#32A982",
        "#E8B86D",
        "#A995D8",
        "#E87979",
        "#6FA8A8",
        "#7890A8",
    ]

    category_expenses = []

    for index, item in enumerate(category_totals):

        total = item["total"] or Decimal("0.00")

        percentage = (
            float(total / monthly_expenses * 100)
            if monthly_expenses > 0
            else 0
        )

        category_expenses.append({
            "name": item["category__name"] or "Sem categoria",
            "total": total,
            "percentage": percentage,
            "color": category_colors[
                index % len(category_colors)
            ],
        })

    # Calculate donut chart angles.
    current_angle = 0

    for item in category_expenses:

        angle = (item["percentage"] / 100) * 360

        item["start_angle"] = current_angle
        item["end_angle"] = current_angle + angle

        current_angle += angle

    # --------------------------------------------------------
    # AVAILABLE BALANCE
    # --------------------------------------------------------

    all_transactions = Transaction.objects.filter(
        user=user,
        status=Transaction.COMPLETED,
        date__lte=today,
    )

    total_income = (
        all_transactions
        .filter(transaction_type=Transaction.INCOME)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    total_expenses = (
        all_transactions
        .filter(transaction_type=Transaction.EXPENSE)
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    balance = total_income - total_expenses

    # --------------------------------------------------------
    # RECENT TRANSACTIONS
    # --------------------------------------------------------

    recent_transactions = (
        Transaction.objects
        .filter(user=user)
        .select_related("category")
        .order_by("-date", "-created_at")[:5]
    )

    # --------------------------------------------------------
    # MONTHLY BUDGET
    # --------------------------------------------------------

    monthly_budget = (
        Budget.objects
        .filter(
            user=user,
            month=today.month,
            year=today.year,
        )
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    budget_percentage = (
        round(float(monthly_expenses / monthly_budget * 100))
        if monthly_budget > 0
        else 0
    )

    progress_percentage = min(budget_percentage, 100)

    # --------------------------------------------------------
    # UPCOMING RECURRING BILLS
    # --------------------------------------------------------

    upcoming_bills = (
        RecurringBill.objects
        .filter(
            user=user,
            is_active=True,
            next_due_date__gte=today,
        )
        .select_related("category")
        .order_by("next_due_date")[:5]
    )

    return {
        "balance": balance,
        "monthly_income": monthly_income,
        "monthly_expenses": monthly_expenses,
        "category_expenses": category_expenses,
        "recent_transactions": recent_transactions,
        "monthly_budget": monthly_budget,
        "budget_percentage": budget_percentage,
        "progress_percentage": progress_percentage,
        "current_date": today,
        "upcoming_bills": upcoming_bills,
    }


# ============================================================
# TRANSACTION MANAGEMENT
# ============================================================

@login_required
def transaction_create(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    if request.method == "POST":
        form = TransactionForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect("transaction_list")
    else:
        form = TransactionForm(user=request.user)

    return render(
        request,
        "core/transaction_form.html",
        {"form": form},
    )


@login_required
def transaction_update(request, transaction_id):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    transaction_record = get_object_or_404(
        Transaction,
        id=transaction_id,
        user=request.user,
    )

    if request.method == "POST":
        form = TransactionForm(
            request.POST,
            instance=transaction_record,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect("transaction_list")
    else:
        form = TransactionForm(
            instance=transaction_record,
            user=request.user,
        )

    return render(
        request,
        "core/transaction_form.html",
        {
            "form": form,
            "is_edit": True,
            "transaction": transaction_record,
        },
    )


@login_required
@require_POST
def transaction_delete(request, transaction_id):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    transaction_record = get_object_or_404(
        Transaction,
        id=transaction_id,
        user=request.user,
    )

    transaction_record.delete()

    messages.success(
        request,
        "Movimentação excluída com sucesso."
    )

    return redirect("transaction_list")



@login_required
def transaction_list(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    transactions = (
        Transaction.objects
        .filter(user=request.user)
        .select_related("category")
        .order_by("-date", "-created_at")
    )

    return render(
        request,
        "core/transaction_list.html",
        {"transactions": transactions},
    )


# ============================================================
# CATEGORY MANAGEMENT
# ============================================================

@login_required
def category_management(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    if request.method == "POST":
        form = CategoryForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect("category_management")
    else:
        form = CategoryForm(user=request.user)

    categories = (
        Category.objects
        .filter(user=request.user)
        .order_by("transaction_type", "name")
    )

    return render(
        request,
        "core/category_management.html",
        {
            "form": form,
            "categories": categories,
        },
    )


# ============================================================
# RECURRING BILL MANAGEMENT
# ============================================================

@login_required
def recurring_bill_list(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    process_overdue_bills(request.user)

    bills = (
        RecurringBill.objects
        .filter(user=request.user)
        .select_related("category")
        .order_by("next_due_date")
    )

    return render(
        request,
        "core/recurring_bill_list.html",
        {"bills": bills},
    )


@login_required
def recurring_bill_create(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    if request.method == "POST":
        form = RecurringBillForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect("recurring_bill_list")
    else:
        form = RecurringBillForm(user=request.user)

    return render(
        request,
        "core/recurring_bill_form.html",
        {"form": form},
    )


@login_required
def recurring_bill_update(request, bill_id):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    bill = get_object_or_404(
        RecurringBill,
        id=bill_id,
        user=request.user,
    )

    if request.method == "POST":
        form = RecurringBillForm(
            request.POST,
            instance=bill,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            return redirect("recurring_bill_list")
    else:
        form = RecurringBillForm(
            instance=bill,
            user=request.user,
        )

    return render(
        request,
        "core/recurring_bill_form.html",
        {
            "form": form,
            "bill": bill,
            "is_edit": True,
        },
    )


@login_required
@require_POST
def recurring_bill_toggle(request, bill_id):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    bill = get_object_or_404(
        RecurringBill,
        id=bill_id,
        user=request.user,
    )

    bill.is_active = not bill.is_active
    bill.save(update_fields=["is_active"])

    return redirect("recurring_bill_list")



@login_required
@require_POST
def recurring_bill_pay(request, bill_id):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    today = timezone.localdate()

    # Process any older unpaid occurrences first.
    process_overdue_bills(request.user)

    with transaction.atomic():

        bill = get_object_or_404(
            RecurringBill.objects.select_for_update(),
            id=bill_id,
            user=request.user,
            is_active=True,
        )

        due_date = bill.next_due_date

        # Payment is only allowed during the exact due month and year.
        if (
            due_date.year != today.year
            or due_date.month != today.month
        ):
            return redirect("recurring_bill_list")

        # Create the expense for this occurrence.
        # The database uniqueness constraint prevents duplicate occurrences.
        record_bill_payment(
            bill=bill,
            due_date=due_date,
            payment_date=today,
        )

        # Advance only after recording the payment.
        advance_recurring_bill(bill)

    return redirect("dashboard")


@login_required
@require_POST
def recurring_bill_delete(request, bill_id):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    with transaction.atomic():
        bill = get_object_or_404(
            RecurringBill.objects.select_for_update(),
            id=bill_id,
            user=request.user,
        )

        # Preserve previously recorded expenses.
        Transaction.objects.filter(
            recurring_bill=bill
        ).update(
            recurring_bill=None,
            recurring_due_date=None,
        )

        bill.delete()

    messages.success(
        request,
        "Conta fixa excluída com sucesso."
    )

    return redirect("recurring_bill_list")