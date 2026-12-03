from django.urls import path, include
from . import dashboard_views
from . import home_views

urlpatterns = [
    path("", home_views.home, name="home"),

    path(
        "dashboard/",
        dashboard_views.dashboard,
        name="dashboard"
    ),

    path(
        "",
        include("SpenceSpace.accounts.accounts.urls")
    ),

    path(
        "api/inventory/",
        include("SpenceSpace.inventory.urls")
    ),
]
