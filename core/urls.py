
from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("register/", views.register, name="register"),
    path("login/", views.user_login, name="login"),
    path("logout/", views.user_logout, name="logout"),

    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path(
        "admin-dashboard/users/<int:user_id>/",
        views.admin_user_dashboard,
        name="admin_user_dashboard",
    ),

    path("transactions/", views.transaction_list, name="transaction_list"),
    path("transactions/new/", views.transaction_create, name="transaction_create"),
    path(
        "transactions/<int:transaction_id>/edit/",
        views.transaction_update,
        name="transaction_update",
    ),
    path(
        "transactions/<int:transaction_id>/delete/",
        views.transaction_delete,
        name="transaction_delete",
    ),

    path("categories/", views.category_management, name="category_management"),

    path("contas-fixas/", views.recurring_bill_list, name="recurring_bill_list"),
    path("contas-fixas/nova/", views.recurring_bill_create, name="recurring_bill_create"),
    path(
        "contas-fixas/<int:bill_id>/editar/",
        views.recurring_bill_update,
        name="recurring_bill_update",
    ),
    path(
        "contas-fixas/<int:bill_id>/alternar-status/",
        views.recurring_bill_toggle,
        name="recurring_bill_toggle",
    ),
    path(
        "contas-fixas/<int:bill_id>/pagar/",
        views.recurring_bill_pay,
        name="recurring_bill_pay",
    ),
    path(
        "contas-fixas/<int:bill_id>/excluir/",
        views.recurring_bill_delete,
        name="recurring_bill_delete",
    ),
]
