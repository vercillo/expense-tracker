
from django.contrib import admin
from .models import (
    Category,
    Transaction,
    RecurringBill,
    Budget,
    FinancialGoal,
    Receipt,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "transaction_type", "user")
    list_filter = ("transaction_type",)
    search_fields = ("name", "user__username")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "description",
        "amount",
        "transaction_type",
        "category",
        "date",
        "status",
        "user",
    )
    list_filter = ("transaction_type", "status", "date", "category")
    search_fields = ("description", "notes", "user__username")
    date_hierarchy = "date"
    readonly_fields = ("created_at", "updated_at")


@admin.register(RecurringBill)
class RecurringBillAdmin(admin.ModelAdmin):
    list_display = (
        "description",
        "amount",
        "frequency",
        "next_due_date",
        "is_active",
        "user",
    )
    list_filter = ("frequency", "is_active")
    search_fields = ("description", "user__username")


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("user", "category", "amount", "month", "year")
    list_filter = ("month", "year")
    search_fields = ("user__username",)


@admin.register(FinancialGoal)
class FinancialGoalAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "target_amount",
        "current_amount",
        "status",
        "user",
    )
    list_filter = ("status",)
    search_fields = ("name", "user__username")


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ("transaction", "uploaded_at")
    search_fields = ("transaction__description",)
    readonly_fields = ("uploaded_at",)
