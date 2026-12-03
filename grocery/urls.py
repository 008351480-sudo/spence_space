from django.urls import path
from . import views

urlpatterns = [
    path("", views.grocery_list, name="grocery_list"),
    path("remove/<int:item_id>/", views.remove_item, name="remove_item"),
    path("edit/<int:item_id>/", views.edit_item, name="edit_grocery_item"),
    path("update/<int:item_id>/", views.update_quantity, name="update_quantity"),
    path("bought/<int:item_id>/", views.mark_bought, name="mark_bought"),
    path("unmark/<int:item_id>/", views.unmark_bought, name="unmark_bought"),
    path("add-again/<int:item_id>/", views.add_again, name="add_again"),
    path("purchased/edit/<int:item_id>/", views.edit_purchased_item, name="edit_purchased_item"),
    path("purchased/remove/<int:item_id>/", views.remove_purchased_item, name="remove_purchased_item"),
    path("transfer/", views.transfer_to_fridge, name="transfer_to_fridge"),
]