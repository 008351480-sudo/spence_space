from django.urls import path
from . import views

urlpatterns = [
    path("", views.receipt_scanner, name="receipt_scanner"),
    path("process/", views.process_receipt_view, name="process_receipt"),
]