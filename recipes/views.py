from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from fridge.models import Ingredient as FridgeIngredient, SavedRecipe
from grocery.models import GroceryItem
from .models import Recipe

def get_inventory_names(request):
    return {
        name.strip().casefold()
        for name in FridgeIngredient.objects.filter(
            fridge__household=request.user.profile.household,
            quantity__gt=0
        ).filter(
            Q(expiration_date__isnull=True) |
            Q(expiration_date__gte=timezone.localdate())
        ).values_list("name", flat=True)
    }

def normalize_name(name):
    name = " ".join(name.casefold().strip().split())
    aliases = {
        "eggs": "egg",
        "tomatoes": "tomato",
        "onions": "onion",
        "potatoes": "potato",
        "carrots": "carrot",
        "whole milk": "milk",
        "all-purpose flour": "flour",
        "all purpose flour": "flour"
    }
    return aliases.get(name, name)

def get_recipe_match(recipe, inventory_names):
    inventory = {normalize_name(name) for name in inventory_names}
    ingredients = list(recipe.recipe_ingredients.all())
    missing = []
    available = []
    for item in ingredients:
        if normalize_name(item.ingredient.name) in inventory:
            available.append(item)
        else:
            missing.append(item)
    recipe.have = len(available)
    recipe.total = len(ingredients)
    recipe.percent = round(recipe.have / recipe.total * 100, 2) if recipe.total else 0
    recipe.available_ingredients = available
    recipe.missing_ingredients = missing
    recipe.has_ingredient_data = recipe.total > 0
    return recipe

def get_saved_ids(request):
    return set(
        SavedRecipe.objects.filter(user=request.user)
        .values_list("recipe_id", flat=True)
    )

def recipe_queryset():
    return Recipe.objects.prefetch_related(
        "recipe_ingredients__ingredient"
    ).order_by("name")

def safe_redirect(request, fallback):
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(fallback)

@login_required
def discover(request):
    search = request.GET.get("search", "").strip()
    cuisine = request.GET.get("cuisine", "").strip()
    recipes = recipe_queryset()
    if search:
        recipes = recipes.filter(
            Q(name__icontains=search) |
            Q(cuisine__icontains=search)
        )
    if cuisine:
        recipes = recipes.filter(cuisine__iexact=cuisine)
    inventory_names = get_inventory_names(request)
    saved_ids = get_saved_ids(request)
    results = []
    for recipe in recipes:
        recipe = get_recipe_match(recipe, inventory_names)
        recipe.is_saved = str(recipe.id) in saved_ids
        results.append(recipe)
    can_make = sorted(
        [recipe for recipe in results if recipe.total > 0 and recipe.have == recipe.total],
        key=lambda recipe: recipe.name
    )
    partial_matches = sorted(
        [recipe for recipe in results if 0 < recipe.have < recipe.total],
        key=lambda recipe: recipe.percent,
        reverse=True
    )
    cuisines = Recipe.objects.exclude(
        cuisine=""
    ).order_by("cuisine").values_list(
        "cuisine", flat=True
    ).distinct()
    return render(request, "recipes/discover.html", {
        "featured": results,
        "can_make": can_make,
        "partial_matches": partial_matches,
        "cuisines": cuisines,
        "search": search,
        "cuisine": cuisine,
        "total_recipes": len(results)
    })

@login_required
def recipe_details(request, recipe_id):
    recipe = get_object_or_404(recipe_queryset(), pk=recipe_id)
    recipe = get_recipe_match(recipe, get_inventory_names(request))
    recipe.is_saved = str(recipe.id) in get_saved_ids(request)
    return render(request, "recipes/recipe-details.html", {
        "recipe": recipe
    })

@login_required
@require_POST
def save_recipe(request):
    recipe_id = request.POST.get("recipe_id", "")
    if not recipe_id.isdecimal():
        messages.error(request, "Invalid recipe.")
        return safe_redirect(request, "discover")
    recipe = get_object_or_404(Recipe, pk=int(recipe_id))
    saved, created = SavedRecipe.objects.get_or_create(
        user=request.user,
        recipe_id=str(recipe.id)
    )
    if created:
        messages.success(request, f"{recipe.name} saved.")
    else:
        saved.delete()
        messages.success(request, f"{recipe.name} removed from My Recipes.")
    return safe_redirect(request, "discover")

@login_required
def my_recipes(request):
    saved_ids = get_saved_ids(request)
    valid_ids = [int(value) for value in saved_ids if value.isdecimal()]
    inventory_names = get_inventory_names(request)
    recipes = []
    for recipe in recipe_queryset().filter(id__in=valid_ids):
        recipe = get_recipe_match(recipe, inventory_names)
        recipe.is_saved = True
        recipes.append(recipe)
    return render(request, "recipes/my-recipes.html", {
        "recipes": recipes,
        "total_saved": len(recipes)
    })

@login_required
@require_POST
def add_missing_to_grocery(request, recipe_id):
    recipe = get_object_or_404(recipe_queryset(), pk=recipe_id)
    recipe = get_recipe_match(recipe, get_inventory_names(request))
    if not recipe.has_ingredient_data:
        messages.error(request, "Ingredient information is unavailable for this recipe.")
        return safe_redirect(request, "discover")
    household = request.user.profile.household
    added = 0
    for item in recipe.missing_ingredients:
        name = item.ingredient.name.strip()
        if len(name) > 100:
            messages.warning(request, f"Please add {name} manually.")
            continue
        if not GroceryItem.objects.filter(
            household=household,
            name__iexact=name
        ).exists():
            GroceryItem.objects.create(
                household=household,
                name=name,
                quantity=1
            )
            added += 1
    if added:
        messages.success(request, f"{added} missing ingredient(s) added to your grocery list.")
    else:
        messages.info(request, "No additional ingredients were added.")
    return safe_redirect(request, "discover")