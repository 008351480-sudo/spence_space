from django.urls import path
from . import views

urlpatterns = [
    path("discover/", views.discover, name="discover"),
    path("recipes/", views.my_recipes, name="my_recipes"),
    path("recipes/<int:recipe_id>/", views.recipe_details, name="recipe_details"),
    path("save-recipe/", views.save_recipe, name="save_recipe"),
    path("recipes/<int:recipe_id>/add-to-grocery-list/", views.add_missing_to_grocery, name="add_missing_to_grocery"),
]