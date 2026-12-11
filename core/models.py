
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    EXPENSE = "expense"
    INCOME = "income"

    TYPE_CHOICES = [
        (EXPENSE, "Despesa"),
        (INCOME, "Receita"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="categories"
    )
    name = models.CharField(max_length=100)
    transaction_type = models.CharField(
        max_length=10,
        choices=TYPE_CHOICES
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "name", "transaction_type"],
                name="unique_user_category"
            )
        ]

    def __str__(self):
        return self.name


class RecurringBill(models.Model):
    MONTHLY = "monthly"
    YEARLY = "yearly"

    FREQUENCY_CHOICES = [
        (MONTHLY, "Mensal"),
        (YEARLY, "Anual"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recurring_bills"
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_bills"
    )
    description = models.CharField(max_length=200)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )
    frequency = models.CharField(
        max_length=10,
        choices=FREQUENCY_CHOICES,
        default=MONTHLY
    )
    start_date = models.DateField()
    next_due_date = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()

        if self.category_id:
            if self.category.user_id != self.user_id:
                raise ValidationError({
                    "category": "Categoria não pertence a este usuário."
                })

            if self.category.transaction_type != Category.EXPENSE:
                raise ValidationError({
                    "category": (
                        "Contas fixas precisam de uma categoria de despesa."
                    )
                })

    def __str__(self):
        return self.description


class Transaction(models.Model):
    EXPENSE = "expense"
    INCOME = "income"

    TYPE_CHOICES = [
        (EXPENSE, "Despesa"),
        (INCOME, "Receita"),
    ]

    PENDING = "pending"
    COMPLETED = "completed"

    STATUS_CHOICES = [
        (PENDING, "Pendente"),
        (COMPLETED, "Concluída"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transactions"
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions"
    )
    recurring_bill = models.ForeignKey(
        RecurringBill,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions"
    )
    recurring_due_date = models.DateField(
        null=True,
        blank=True
    )
    description = models.CharField(
        max_length=200,
        blank=True,
        default=""
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )
    transaction_type = models.CharField(
        max_length=10,
        choices=TYPE_CHOICES
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=COMPLETED
    )
    date = models.DateField(default=timezone.localdate)
    payment_method = models.CharField(
        max_length=50,
        blank=True
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        indexes = [
            models.Index(fields=["user", "date"]),
            models.Index(fields=["user", "transaction_type", "date"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["recurring_bill", "recurring_due_date"],
                condition=models.Q(
                    recurring_bill__isnull=False,
                    recurring_due_date__isnull=False,
                ),
                name="unique_recurring_bill_occurrence",
            )
        ]

    def clean(self):
        super().clean()

        if self.category_id:
            if not self.user_id:
                raise ValidationError(
                    {"user": "A movimentação precisa ter um usuário."}
                )

            if self.category.user_id != self.user_id:
                raise ValidationError(
                    {"category": "Categoria não pertence a este usuário."}
                )

            if self.category.transaction_type != self.transaction_type:
                raise ValidationError(
                    {"category": "Tipo de categoria incompatível."}
                )

        if self.recurring_bill_id:
            if not self.user_id:
                raise ValidationError(
                    {"user": "A movimentação precisa ter um usuário."}
                )

            if self.recurring_bill.user_id != self.user_id:
                raise ValidationError({
                    "recurring_bill": (
                        "Conta recorrente não pertence a este usuário."
                    )
                })

            if self.transaction_type != self.EXPENSE:
                raise ValidationError({
                    "transaction_type": (
                        "Uma conta fixa deve ser uma despesa."
                    )
                })

            if not self.recurring_due_date:
                raise ValidationError({
                    "recurring_due_date": (
                        "Informe o vencimento desta conta recorrente."
                    )
                })

        elif self.recurring_due_date:
            raise ValidationError({
                "recurring_due_date": (
                    "Informe uma conta recorrente para este vencimento."
                )
            })

    def __str__(self):
        if self.description:
            return self.description

        if self.category:
            return (
                f"{self.category.name} - "
                f"{self.date.strftime('%d/%m/%Y')}"
            )

        return (
            f"{self.get_transaction_type_display()} - "
            f"{self.date.strftime('%d/%m/%Y')}"
        )


class Budget(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="budgets"
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="budgets"
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )
    month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)]
    )
    year = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year", "-month"]

    def clean(self):
        super().clean()

        if self.category_id:
            if not self.user_id:
                raise ValidationError(
                    {"user": "O orçamento precisa ter um usuário."}
                )

            if self.category.user_id != self.user_id:
                raise ValidationError(
                    {"category": "Categoria não pertence a este usuário."}
                )

        if self.month > 12:
            raise ValidationError({"month": "Mês inválido."})

        duplicate = Budget.objects.filter(
            user=self.user,
            category=self.category,
            month=self.month,
            year=self.year
        ).exclude(pk=self.pk).exists()

        if duplicate:
            raise ValidationError(
                "Já existe um orçamento para esta categoria e período."
            )

    def __str__(self):
        return f"Orçamento {self.month}/{self.year}"


class FinancialGoal(models.Model):
    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"

    STATUS_CHOICES = [
        (ACTIVE, "Ativa"),
        (COMPLETED, "Concluída"),
        (PAUSED, "Pausada"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="financial_goals"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    target_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)]
    )
    current_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    start_date = models.DateField(default=timezone.localdate)
    target_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=ACTIVE
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Receipt(models.Model):
    transaction = models.OneToOneField(
        Transaction,
        on_delete=models.CASCADE,
        related_name="receipt"
    )
    image = models.ImageField(upload_to="receipts/%Y/%m/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        description = self.transaction.description or (
            self.transaction.category.name
            if self.transaction.category
            else "Movimentação"
        )
        return f"Comprovante - {description}"
