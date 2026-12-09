
from django.urls import path
from . import views

urlpatterns = [
    # Main dashboard
    path("", views.dashboard, name="dashboard"),

    # Authentication
    path("register/", views.register, name="register"),
    path("login/", views.user_login, name="login"),
    path("logout/", views.user_logout, name="logout"),

    # Administrator dashboard
    path(
        "admin-dashboard/",
        views.admin_dashboard,
        name="admin_dashboard",
    ),
    path(
        "admin-dashboard/users/<int:user_id>/",
        views.admin_user_dashboard,
        name="admin_user_dashboard",
    ),

    # Transactions
    path("transactions/", views.transaction_list, name="transaction_list"),
    path("transactions/new/", views.transaction_create, name="transaction_create"),
    path(
        "transactions/<int:transaction_id>/edit/",
        views.transaction_update,
        name="transaction_update",
    ),

    # Categories
    path("categories/", views.category_management, name="category_management"),
]
