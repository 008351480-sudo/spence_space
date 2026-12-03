import logging
from pytesseract import TesseractNotFoundError
from django.http import HttpResponseForbidden
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from datetime import timedelta

from .barcodes import lookup_product, read_barcode_from_image
from .forms import (
    BarcodePhotoForm,
    FridgeForm,
    IngredientForm,
    ReceiptForm,
    EditIngredientForm,
    UseIngredientForm,
    ManualIngredientFormSet,
)
from receipt_scanner.ocr import process_receipt
from .models import Fridge, Ingredient, SavedRecipe
from grocery.models import GroceryItem

from .recipes import ALL_RECIPES, FEATURED_RECIPES, get_recipe, has_ingredient, recipes_you_can_make


def get_household(request):
    return request.user.profile.household

logger = logging.getLogger(__name__)


def get_fridge(request, fridge_id):
    """Gets a fridge, but only if it belongs to the logged-in user's household."""
    return get_object_or_404(Fridge, id=fridge_id, household=get_household(request))

def is_household_owner(request):
    profile = request.user.profile
    return (
        profile.role == "owner"
        and profile.household_id is not None
        and profile.household.owner_id == request.user.id
    )
# ---------- My Fridges ----------

@login_required
def my_fridges_view(request):
    fridges = get_household(request).fridges.all()
    return render(request, "fridge/index.html", {
        "fridges": fridges,
        "is_owner": is_household_owner(request),
    })

@login_required
def add_fridge_view(request):
    if not is_household_owner(request):
        return HttpResponseForbidden("Only household owners can create refrigerators.")
    if request.method == "POST":
        form = FridgeForm(request.POST)
        if form.is_valid():
            fridge = form.save(commit=False)
            fridge.household = get_household(request)
            fridge.save()
            return redirect("fridge_created", fridge_id=fridge.id)
    else:
        form = FridgeForm()
    return render(request, "fridge/add-fridge.html", {
        "form": form,
        "locations": Fridge.LOCATION_CHOICES,
    })


@login_required
def fridge_created_view(request, fridge_id):
    """fridge-created.html - shown right after making a fridge."""
    return render(request, "fridge/fridge-created.html", {"fridge": get_fridge(request, fridge_id)})


@login_required
def fridge_view(request, fridge_id):
    return render(request, "fridge/fridge.html", {
        "fridge": get_fridge(request, fridge_id),
        "is_owner": is_household_owner(request),
    })

@login_required
def edit_fridge_view(request, fridge_id):
    fridge = get_fridge(request, fridge_id)
    if not is_household_owner(request):
        return HttpResponseForbidden("Only household owners can edit refrigerators.")
    if request.method == "POST":
        form = FridgeForm(request.POST, instance=fridge)
        if form.is_valid():
            form.save()
            messages.success(request, "Refrigerator updated successfully.")
            return redirect("fridge", fridge_id=fridge.id)
    else:
        form = FridgeForm(instance=fridge)
    return render(request, "fridge/edit-fridge.html", {
        "fridge": fridge,
        "form": form,
        "locations": Fridge.LOCATION_CHOICES,
    })

@login_required
@require_POST
def delete_fridge_view(request, fridge_id):
    fridge = get_fridge(request, fridge_id)
    if not is_household_owner(request):
        return HttpResponseForbidden("Only household owners can delete refrigerators.")
    fridge_name = fridge.name
    fridge.delete()
    messages.success(request, f"{fridge_name} has been deleted.")
    return redirect("my_fridges")


@login_required
def fridge_stock_view(request, fridge_id):
    fridge = get_fridge(request, fridge_id)
    all_ingredients = fridge.ingredients.all()
    ingredients = all_ingredients
    search = request.GET.get("search", "").strip()
    sort = request.GET.get("sort", "expiration")
    if search:
        ingredients = ingredients.filter(name__icontains=search)
    sort_options = {
        "name": ["name", "id"],
        "name_desc": ["-name", "id"],
        "quantity": ["quantity", "name"],
        "quantity_desc": ["-quantity", "name"],
        "expiration": [F("expiration_date").asc(nulls_last=True), "name"],
        "expiration_desc": [F("expiration_date").desc(nulls_last=True), "name"],
        "newest": ["-added_at"],
    }
    if sort not in sort_options:
        sort = "expiration"
    ingredients = ingredients.order_by(*sort_options[sort])
    today = timezone.localdate()
    return render(request, "fridge/fridge-stock.html", {
        "fridge": fridge,
        "ingredients": ingredients,
        "search": search,
        "sort": sort,
        "total_items": all_ingredients.count(),
        "expired_count": all_ingredients.filter(expiration_date__lt=today).count(),
        "expiring_count": all_ingredients.filter(
            expiration_date__gte=today,
            expiration_date__lte=today + timedelta(days=3),
        ).count(),
    })


@login_required
def edit_ingredient_view(request, ingredient_id):
    ingredient = get_object_or_404(
        Ingredient,
        id=ingredient_id,
        fridge__household=get_household(request),
    )
    fridge = ingredient.fridge
    if request.method == "POST":
        form = EditIngredientForm(
            request.POST,
            request.FILES,
            instance=ingredient,
        )
        if form.is_valid():
            form.save()
            messages.success(request, f"Updated {ingredient.name}.")
            return redirect("fridge_stock", fridge_id=fridge.id)
    else:
        form = EditIngredientForm(instance=ingredient)
    return render(request, "fridge/edit-ingredient.html", {
        "ingredient": ingredient,
        "fridge": fridge,
        "form": form,
    })

@login_required
@transaction.atomic
def use_ingredient_view(request, ingredient_id):
    ingredient = get_object_or_404(
        Ingredient.objects.select_for_update(),
        id=ingredient_id,
        fridge__household=get_household(request),
    )
    fridge = ingredient.fridge
    if request.method == "POST":
        form = UseIngredientForm(
            request.POST,
            ingredient=ingredient,
        )
        if form.is_valid():
            quantity_used = form.cleaned_data["quantity"]
            remaining = ingredient.quantity - quantity_used
            ingredient_name = ingredient.name
            if remaining == 0:
                photo = ingredient.photo
                ingredient.delete()
                if photo:
                    transaction.on_commit(lambda: photo.delete(save=False))
                messages.success(
                    request,
                    f"Used all remaining {ingredient_name}.",
                )
            else:
                ingredient.quantity = remaining
                ingredient.save(update_fields=["quantity"])
                messages.success(
                    request,
                    f"Used {quantity_used.normalize():f} {ingredient.unit} of {ingredient_name}.",
                )
            return redirect("fridge_stock", fridge_id=fridge.id)
    else:
        form = UseIngredientForm(ingredient=ingredient)
    return render(request, "fridge/use-ingredient.html", {
        "ingredient": ingredient,
        "fridge": fridge,
        "form": form,
    })




@login_required
@require_POST
@transaction.atomic
def remove_ingredient_view(request, ingredient_id):
    ingredient = get_object_or_404(
        Ingredient.objects.select_for_update(),
        id=ingredient_id,
        fridge__household=get_household(request),
    )
    fridge_id = ingredient.fridge_id
    ingredient_name = ingredient.name
    photo = ingredient.photo
    ingredient.delete()
    if photo:
        transaction.on_commit(lambda: photo.delete(save=False))
    messages.success(request, f"Removed {ingredient_name}.")
    return redirect("fridge_stock", fridge_id=fridge_id)


# ---------- Adding ingredients ----------

@login_required
def add_ingredients_view(request, fridge_id):
    """add-ingredients.html - pick receipt, barcode or manual."""
    return render(request, "fridge/add-ingredients.html", {"fridge": get_fridge(request, fridge_id)})


def save_ingredient(request, fridge, template):
    """
    Shared by the manual page and the barcode page since they save
    the same thing. Returns the response to send back.
    """
    if request.method == "POST":
        form = IngredientForm(request.POST, request.FILES)
        if form.is_valid():
            ingredient = form.save(commit=False)
            ingredient.fridge = fridge
            ingredient.added_by = request.user
            ingredient.save()
            messages.success(request, f"Added {ingredient.name} to {fridge.name}.")
            return redirect("fridge_stock", fridge_id=fridge.id)
    else:
        form = IngredientForm()

    return render(request, template, {"fridge": fridge, "form": form})


@login_required
def manual_ingredients_view(request, fridge_id):
    fridge = get_fridge(request, fridge_id)

    if request.method == "POST":
        formset = ManualIngredientFormSet(
            request.POST,
            request.FILES,
            prefix="ingredients",
        )

        if formset.is_valid():
            added = 0

            with transaction.atomic():
                for form in formset:
                    if not form.cleaned_data:
                        continue

                    if form.cleaned_data.get("DELETE"):
                        continue

                    ingredient = form.save(commit=False)
                    ingredient.fridge = fridge
                    ingredient.added_by = request.user
                    ingredient.save()
                    added += 1

            messages.success(
                request,
                f"Added {added} ingredient(s) to {fridge.name}.",
            )

            return redirect("fridge_stock", fridge_id=fridge.id)

    else:
        formset = ManualIngredientFormSet(prefix="ingredients")

    return render(
        request,
        "fridge/manual-ingredients.html",
        {
            "fridge": fridge,
            "formset": formset,
        },
    )

@login_required
def scan_barcode_view(request, fridge_id):
    """
    scan-barcode.html - the camera scanning happens in the browser.
    Barcode photos and product lookups get sent to the two views below.
    """
    return save_ingredient(request, get_fridge(request, fridge_id), "fridge/scan-barcode.html")


@login_required
@require_POST
def read_barcode_photo_view(request):
    form = BarcodePhotoForm(request.POST, request.FILES)

    if not form.is_valid():
        errors = form.errors.get("barcode_photo", [])

        return JsonResponse({
            "error": str(errors[0]) if errors else "Invalid barcode image."
        }, status=400)

    try:
        photo = form.cleaned_data["barcode_photo"]
        photo.seek(0)
        code = read_barcode_from_image(photo)

    except Exception:
        logger.exception("Barcode image processing failed.")

        return JsonResponse({
            "error": "Unable to process the barcode image."
        }, status=500)

    if not code:
        return JsonResponse({
            "error": "No barcode found. Try a clearer photo."
        }, status=404)

    return JsonResponse({"barcode": code})


@login_required
@require_GET
def lookup_barcode_view(request, barcode):
    """Looks up a barcode on Open Food Facts and returns the product name."""
    product = lookup_product(barcode)
    if not product or not product["name"]:
        return JsonResponse({"barcode": barcode, "found": False})
    return JsonResponse({"barcode": barcode, "found": True, **product})


@login_required
def scan_receipt_view(request, fridge_id):
    fridge = get_fridge(request, fridge_id)

    if request.method == "POST":
        form = ReceiptForm(request.POST, request.FILES)

        if form.is_valid():
            receipt = form.cleaned_data["receipt"]

            try:
                receipt.seek(0)
                result = process_receipt(receipt.read())

            except TesseractNotFoundError:
                messages.error(
                    request,
                    "The OCR engine is unavailable."
                )

            except ValueError as error:
                messages.error(request, str(error))

            except Exception:
                logger.exception("Receipt processing failed.")
                messages.error(
                    request,
                    "Unable to process the receipt. Please try again."
                )

            else:
                items = result.get("items", [])

                if len(items) > 50:
                    messages.warning(
                        request,
                        "Only the first 50 recognized items are displayed."
                    )

                initial = [
                    {
                        "name": item["name"],
                        "quantity": item.get("quantity", "1"),
                        "unit": item.get("unit", "pieces"),
                    }
                    for item in items[:50]
                ]

                request.session[f"receipt_items_{fridge.id}"] = initial
                request.session[f"receipt_text_{fridge.id}"] = (
                    result.get("text", "")[:20000]
                )

                if not initial:
                    messages.warning(
                        request,
                        "No ingredients were recognized. "
                        "You can enter them manually."
                    )
                else:
                    messages.success(
                        request,
                        f"Recognized {len(initial)} possible ingredient(s). "
                        "Review them before saving."
                    )

                return redirect(
                    "verify_receipt",
                    fridge_id=fridge.id
                )

        else:
            messages.error(
                request,
                "Please upload a valid receipt image."
            )

    else:
        form = ReceiptForm()

    return render(
        request,
        "fridge/scan-receipt.html",
        {
            "fridge": fridge,
            "form": form,
        }
    )


@login_required
def verify_receipt_view(request, fridge_id):
    fridge = get_fridge(request, fridge_id)

    items_key = f"receipt_items_{fridge.id}"
    text_key = f"receipt_text_{fridge.id}"

    if items_key not in request.session:
        messages.info(
            request,
            "Upload or capture a receipt first."
        )
        return redirect(
            "scan_receipt",
            fridge_id=fridge.id
        )

    initial = request.session.get(items_key, [])
    receipt_text = request.session.get(text_key, "")

    if request.method == "POST":
        formset = ManualIngredientFormSet(
            request.POST,
            request.FILES,
            initial=initial,
            prefix="ingredients"
        )

        for form in formset:
            form.empty_permitted = False

        if formset.is_valid():
            added = 0

            with transaction.atomic():
                for form in formset:
                    if form.cleaned_data.get("DELETE"):
                        continue

                    ingredient = form.save(commit=False)
                    ingredient.fridge = fridge
                    ingredient.added_by = request.user
                    ingredient.save()

                    added += 1

            request.session.pop(items_key, None)
            request.session.pop(text_key, None)

            messages.success(
                request,
                f"Added {added} ingredient(s) to {fridge.name}."
            )

            return redirect(
                "fridge_stock",
                fridge_id=fridge.id
            )

    else:
        formset = ManualIngredientFormSet(
            initial=initial,
            prefix="ingredients"
        )

    return render(
        request,
        "fridge/verify-receipt.html",
        {
            "fridge": fridge,
            "formset": formset,
            "receipt_text": receipt_text,
            "recognized_count": len(initial),
        }
    )

# ---------- Recipes ----------

@login_required
def discover_view(request):
    """discover.html - featured recipes and the ones you can make with what you have."""
    household = get_household(request)
    ingredient_names = Ingredient.objects.filter(fridge__household=household).values_list("name", flat=True)

    featured = FEATURED_RECIPES
    can_make = recipes_you_can_make(ingredient_names)

    search = request.GET.get("search", "").strip().lower()
    cuisine = request.GET.get("cuisine", "")
    if search:
        featured = [r for r in ALL_RECIPES if search in r["name"].lower() or search in r["category"].lower()]
        can_make = [r for r in can_make if search in r["name"].lower() or search in r["category"].lower()]
    elif cuisine:
        featured = [r for r in ALL_RECIPES if r["category"] == cuisine]
        can_make = [r for r in can_make if r["category"] == cuisine]

    saved_ids = set(request.user.saved_recipes.values_list("recipe_id", flat=True))

    return render(
        request,
        "fridge/discover.html",
        {
            "featured": featured,
            "can_make": can_make,
            "saved_ids": saved_ids,
            "search": request.GET.get("search", ""),
            "cuisine": cuisine,
            "cuisines": ["Italian", "Filipino", "Hispanic", "Mediterranean", "American", "Nigerian", "Soul Food", "Thai"],
        },
    )


@login_required
@require_POST
def save_recipe_view(request):
    """The heart button. Saves the recipe, or unsaves it if it was already saved."""
    recipe_id = request.POST.get("recipe_id", "")
    recipe = get_recipe(recipe_id)

    if recipe:
        saved = SavedRecipe.objects.filter(user=request.user, recipe_id=recipe_id)
        if saved.exists():
            saved.delete()
        else:
            SavedRecipe.objects.create(user=request.user, recipe_id=recipe_id)

    next_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("discover")


@login_required
def my_recipes_view(request):
    """recipes.html - the recipes you hearted."""
    saved_ids = request.user.saved_recipes.values_list("recipe_id", flat=True)
    recipes = [get_recipe(recipe_id) for recipe_id in saved_ids]
    recipes = [r for r in recipes if r]
    return render(
        request,
        "fridge/recipes.html",
        {"recipes": recipes, "saved_ids": set(saved_ids)},
    )


@login_required
@require_POST
def add_missing_to_grocery_view(request, recipe_id):
    """
    The "+ Grocery List" button on Recipes You Can Make. Puts the
    ingredients you don't have yet onto the household grocery list.
    """
    recipe = get_recipe(recipe_id)
    if not recipe:
        return redirect("discover")

    household = get_household(request)
    have = [name.lower() for name in Ingredient.objects.filter(fridge__household=household).values_list("name", flat=True)]
    missing = [needed for needed in recipe["ingredients"] if not has_ingredient(needed, have)]

    for name in missing:
        # Same as the grocery page: if it's already on the list, don't add it twice
        if not GroceryItem.objects.filter(name__iexact=name, household=household).exists():
            GroceryItem.objects.create(name=name.title(), quantity=1, household=household)

    if missing:
        messages.success(request, f"Added {len(missing)} item(s) for {recipe['name']} to your grocery list.")
    else:
        messages.success(request, f"You already have everything for {recipe['name']}.")

    next_url = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("discover")
