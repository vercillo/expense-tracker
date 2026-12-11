
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm

from .models import Transaction, Category, RecurringBill


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=150,
        required=True,
        label="Nome"
    )

    last_name = forms.CharField(
        max_length=150,
        required=True,
        label="Sobrenome"
    )

    email = forms.EmailField(
        required=True,
        label="E-mail"
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        ]

        labels = {
            "username": "Nome de usuário",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Este e-mail já está cadastrado."
            )

        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]

        user.is_staff = False
        user.is_superuser = False
        user.is_active = True

        if commit:
            user.save()

        return user


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction

        fields = [
            "category",
            "amount",
            "transaction_type",
            "date",
            "payment_method",
            "notes",
        ]

        widgets = {
            "date": forms.DateInput(attrs={
                "type": "date"
            }),
            "amount": forms.NumberInput(attrs={
                "step": "0.01",
                "min": "0.01",
                "placeholder": "0,00",
            }),
            "payment_method": forms.TextInput(attrs={
                "placeholder": "Ex.: Pix, dinheiro, cartão..."
            }),
            "notes": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Observações (opcional)",
            }),
        }

        labels = {
            "category": "Categoria",
            "amount": "Valor (R$)",
            "transaction_type": "Tipo de movimentação",
            "date": "Data",
            "payment_method": "Forma de pagamento",
            "notes": "Observações",
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user

        if self.user is not None:
            self.instance.user = self.user

            self.fields["category"].queryset = (
                Category.objects.filter(
                    user=self.user
                ).order_by("name")
            )
        else:
            self.fields["category"].queryset = Category.objects.none()

        self.fields["category"].required = True

    def clean(self):
        cleaned_data = super().clean()

        category = cleaned_data.get("category")
        transaction_type = cleaned_data.get("transaction_type")

        if self.user is None:
            raise forms.ValidationError(
                "Não foi possível identificar o usuário."
            )

        if category:
            if category.user_id != self.user.id:
                self.add_error(
                    "category",
                    "Categoria inválida."
                )

            elif category.transaction_type != transaction_type:
                self.add_error(
                    "category",
                    "Esta categoria não corresponde ao tipo de movimentação."
                )

        return cleaned_data

    def save(self, commit=True):
        transaction_record = super().save(commit=False)

        transaction_record.user = self.user

        if commit:
            transaction_record.save()

        return transaction_record


class CategoryForm(forms.ModelForm):

    class Meta:
        model = Category
        fields = ["name", "transaction_type"]

        labels = {
            "name": "Nome da categoria",
            "transaction_type": "Tipo",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Ex.: Alimentação"
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        transaction_type = self.cleaned_data.get("transaction_type")

        existing = Category.objects.filter(
            user=self.user,
            name__iexact=name,
            transaction_type=transaction_type
        )

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "Você já possui uma categoria com esse nome e tipo."
            )

        return name

    def save(self, commit=True):
        category = super().save(commit=False)
        category.user = self.user

        if commit:
            category.save()

        return category


class RecurringBillForm(forms.ModelForm):

    class Meta:
        model = RecurringBill

        fields = [
            "description",
            "category",
            "amount",
            "frequency",
            "start_date",
        ]

        widgets = {
            "description": forms.TextInput(attrs={
                "placeholder": "Ex.: Conta de luz, Internet, Aluguel..."
            }),
            "amount": forms.NumberInput(attrs={
                "step": "0.01",
                "min": "0.01",
                "placeholder": "0,00",
            }),
            "start_date": forms.DateInput(attrs={
                "type": "date"
            }),
        }

        labels = {
            "description": "Nome da conta",
            "category": "Categoria",
            "amount": "Valor (R$)",
            "frequency": "Frequência",
            "start_date": "Vencimento",
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user

        if self.user is not None:
            self.instance.user = self.user

            self.fields["category"].queryset = (
                Category.objects.filter(
                    user=self.user,
                    transaction_type=Category.EXPENSE,
                ).order_by("name")
            )
        else:
            self.fields["category"].queryset = Category.objects.none()

        self.fields["category"].required = True

    def clean(self):
        cleaned_data = super().clean()

        category = cleaned_data.get("category")

        if self.user is None:
            raise forms.ValidationError(
                "Não foi possível identificar o usuário."
            )

        if category:
            if category.user_id != self.user.id:
                self.add_error(
                    "category",
                    "Categoria inválida."
                )

            elif category.transaction_type != Category.EXPENSE:
                self.add_error(
                    "category",
                    "Contas fixas precisam de uma categoria de despesa."
                )

        return cleaned_data

    def save(self, commit=True):
        bill = super().save(commit=False)

        bill.user = self.user

        # Always synchronize the next due date with the date
        # selected in the form, including when editing.
        bill.next_due_date = bill.start_date

        if commit:
            bill.save()

        return bill
