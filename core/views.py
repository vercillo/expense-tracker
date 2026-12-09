
from decimal import Decimal
from .forms import RegisterForm, TransactionForm, CategoryForm
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST
from django.db.models import Sum
from django.utils import timezone
from .models import Transaction, Budget, Category


# --------------------------------------------------
# REGULAR USER DASHBOARD
# --------------------------------------------------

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


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

def register(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("dashboard")

    else:
        form = RegisterForm()

    return render(
        request,
        "core/register.html",
        {"form": form}
    )


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

def user_login(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("dashboard")

    else:
        form = AuthenticationForm()

    return render(
        request,
        "core/login.html",
        {"form": form}
    )


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@require_POST
def user_logout(request):
    logout(request)
    return redirect("login")


# --------------------------------------------------
# ADMINISTRATOR DASHBOARD
# --------------------------------------------------

@login_required
def admin_dashboard(request):

    if not request.user.is_superuser:
        return redirect("dashboard")

    users = User.objects.filter(
        is_superuser=False
    ).order_by("-date_joined")

    total_users = users.count()
    active_users = users.filter(is_active=True).count()

    context = {
        "users": users,
        "total_users": total_users,
        "active_users": active_users,
    }

    return render(
        request,
        "core/admin_dashboard.html",
        context
    )


# --------------------------------------------------
# ADMINISTRATOR: VIEW AN INDIVIDUAL USER DASHBOARD
# --------------------------------------------------

@login_required
def admin_user_dashboard(request, user_id):

    if not request.user.is_superuser:
        return redirect("dashboard")

    selected_user = get_object_or_404(
        User,
        id=user_id,
        is_superuser=False
    )

    context = build_dashboard_context(selected_user)

    context.update({
        "display_user": selected_user,
        "is_admin_view": True,
    })

    return render(
        request,
        "core/dashboard.html",
        context
    )


# --------------------------------------------------
# DASHBOARD CALCULATIONS
# --------------------------------------------------

def build_dashboard_context(user):

    today = timezone.localdate()

    # Completed transactions for the current month
    monthly_transactions = Transaction.objects.filter(
        user=user,
        status="completed",
        date__year=today.year,
        date__month=today.month
    )

    # Monthly income
    monthly_income = monthly_transactions.filter(
        transaction_type="income"
    ).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    # Monthly expenses
    monthly_expenses = monthly_transactions.filter(
        transaction_type="expense"
    ).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    # Overall available balance
    all_transactions = Transaction.objects.filter(
        user=user,
        status="completed",
        date__lte=today
    )

    total_income = all_transactions.filter(
        transaction_type="income"
    ).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    total_expenses = all_transactions.filter(
        transaction_type="expense"
    ).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    balance = total_income - total_expenses

    # Recent transactions
    recent_transactions = (
        Transaction.objects
        .filter(user=user)
        .select_related("category")
        .order_by("-date", "-created_at")[:5]
    )

    # Current month's budget
    monthly_budget = Budget.objects.filter(
        user=user,
        month=today.month,
        year=today.year
    ).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    if monthly_budget > 0:
        budget_percentage = round(
            float(monthly_expenses / monthly_budget * 100)
        )
    else:
        budget_percentage = 0

    progress_percentage = min(budget_percentage, 100)

    return {
        "balance": balance,
        "monthly_income": monthly_income,
        "monthly_expenses": monthly_expenses,
        "recent_transactions": recent_transactions,
        "monthly_budget": monthly_budget,
        "budget_percentage": budget_percentage,
        "progress_percentage": progress_percentage,
        "current_date": today,
    }


# --------------------------------------------------
# CREATE A TRANSACTION
# --------------------------------------------------

@login_required
def transaction_create(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    if request.method == "POST":
        form = TransactionForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():
            form.save()
            return redirect("transaction_list")

    else:
        form = TransactionForm(user=request.user)

    return render(
        request,
        "core/transaction_form.html",
        {"form": form}
    )



@login_required
def transaction_update(request, transaction_id):
    if request.user.is_superuser:
        return redirect("admin_dashboard")

    # Only retrieve transactions belonging to the logged-in user
    transaction = get_object_or_404(
        Transaction,
        id=transaction_id,
        user=request.user
    )

    if request.method == "POST":
        form = TransactionForm(
            request.POST,
            instance=transaction,
            user=request.user
        )

        if form.is_valid():
            form.save()
            return redirect("transaction_list")
    else:
        form = TransactionForm(
            instance=transaction,
            user=request.user
        )

    return render(
        request,
        "core/transaction_form.html",
        {
            "form": form,
            "is_edit": True,
            "transaction": transaction,
        }
    )


# --------------------------------------------------
# TRANSACTION HISTORY
# --------------------------------------------------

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

    context = {
        "transactions": transactions,
    }

    return render(
        request,
        "core/transaction_list.html",
        context
    )


# --------------------------------------------------
# CATEGORY MANAGEMENT
# --------------------------------------------------

@login_required
def category_management(request):

    if request.user.is_superuser:
        return redirect("admin_dashboard")

    if request.method == "POST":
        form = CategoryForm(
            request.POST,
            user=request.user
        )

        if form.is_valid():
            form.save()
            return redirect("category_management")

    else:
        form = CategoryForm(user=request.user)

    categories = Category.objects.filter(
        user=request.user
    ).order_by("transaction_type", "name")

    context = {
        "form": form,
        "categories": categories,
    }

    return render(
        request,
        "core/category_management.html",
        context
    )
