from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db import transaction
from django.core.exceptions import ValidationError

from .forms import (
    GroceryItemForm,
    GroceryItemFormSet,
    PurchasedItemForm,
    FridgeSelectionForm,
    GroceryTransferFormSet,
)
from .models import GroceryItem, PurchasedItem
from fridge.models import Ingredient

def get_household(request):
    return request.user.profile.household

def merge_item(model, household, name, quantity, unit):
    item = model.objects.select_for_update().filter(
        household=household,
        name__iexact=name,
        unit=unit,
    ).first()

    if item:
        item.quantity += quantity
    else:
        item = model(
            household=household,
            name=name,
            quantity=quantity,
            unit=unit,
        )

    item.full_clean()
    item.save()
    return item

@login_required
def grocery_list(request):
    household = get_household(request)

    if request.method == "POST":
        formset = GroceryItemFormSet(
            request.POST,
            prefix="groceries",
        )

        for form in formset:
            form.empty_permitted = False

        if formset.is_valid():
            try:
                with transaction.atomic():
                    added = 0

                    for form in formset:
                        if form.cleaned_data.get("DELETE"):
                            continue

                        merge_item(
                            GroceryItem,
                            household,
                            form.cleaned_data["name"],
                            form.cleaned_data["quantity"],
                            form.cleaned_data["unit"],
                        )
                        added += 1

                messages.success(
                    request,
                    f"Added {added} item(s) to your grocery list.",
                )
                return redirect("grocery_list")

            except ValidationError:
                messages.error(
                    request,
                    "Unable to add items. Check the quantities.",
                )
    else:
        formset = GroceryItemFormSet(prefix="groceries")

    items = GroceryItem.objects.filter(household=household)
    purchased_items = PurchasedItem.objects.filter(
        household=household
    )

    remaining_count = items.count()
    purchased_count = purchased_items.count()
    total_count = remaining_count + purchased_count

    progress = (
        round(purchased_count / total_count * 100)
        if total_count else 0
    )

    return render(
        request,
        "grocery/grocery_list.html",
        {
            "formset": formset,
            "items": items,
            "purchased_items": purchased_items,
            "remaining_count": remaining_count,
            "purchased_count": purchased_count,
            "total_count": total_count,
            "progress": progress,
        },
    )

@login_required
@require_POST
def remove_item(request, item_id):
    item = get_object_or_404(
        GroceryItem,
        id=item_id,
        household=get_household(request),
    )

    item.delete()
    messages.success(request, "Grocery item removed.")
    return redirect("grocery_list")

@login_required
def edit_item(request, item_id):
    household = get_household(request)

    item = get_object_or_404(
        GroceryItem,
        id=item_id,
        household=household,
    )

    if request.method == "POST":
        form = GroceryItemForm(request.POST, instance=item)

        if form.is_valid():
            form.save()
            messages.success(request, "Grocery item updated.")
            return redirect("grocery_list")
    else:
        form = GroceryItemForm(instance=item)

    return render(
        request,
        "grocery/edit_item.html",
        {
            "form": form,
            "item": item,
            "purchased": False,
        },
    )

@login_required
@require_POST
def update_quantity(request, item_id):
    item = get_object_or_404(
        GroceryItem,
        id=item_id,
        household=get_household(request),
    )

    form = GroceryItemForm(
        {
            "name": item.name,
            "quantity": request.POST.get("quantity"),
            "unit": item.unit,
        },
        instance=item,
    )

    if form.is_valid():
        form.save()
        messages.success(request, "Quantity updated.")
    else:
        messages.error(request, "Enter a valid quantity.")

    return redirect("grocery_list")

@login_required
@require_POST
def mark_bought(request, item_id):
    household = get_household(request)

    try:
        with transaction.atomic():
            item = get_object_or_404(
                GroceryItem.objects.select_for_update(),
                id=item_id,
                household=household,
            )

            merge_item(
                PurchasedItem,
                household,
                item.name,
                item.quantity,
                item.unit,
            )

            item.delete()

        messages.success(request, "Item marked as purchased.")

    except ValidationError:
        messages.error(request, "Unable to combine purchased quantities.")

    return redirect("grocery_list")

@login_required
@require_POST
def unmark_bought(request, item_id):
    household = get_household(request)

    try:
        with transaction.atomic():
            item = get_object_or_404(
                PurchasedItem.objects.select_for_update(),
                id=item_id,
                household=household,
            )

            merge_item(
                GroceryItem,
                household,
                item.name,
                item.quantity,
                item.unit,
            )

            item.delete()

        messages.success(request, "Item returned to grocery list.")

    except ValidationError:
        messages.error(request, "Unable to combine grocery quantities.")

    return redirect("grocery_list")

@login_required
@require_POST
def add_again(request, item_id):
    household = get_household(request)

    item = get_object_or_404(
        PurchasedItem,
        id=item_id,
        household=household,
    )

    try:
        with transaction.atomic():
            merge_item(
                GroceryItem,
                household,
                item.name,
                item.quantity,
                item.unit,
            )

        messages.success(request, "Item added again.")

    except ValidationError:
        messages.error(request, "Unable to combine grocery quantities.")

    return redirect("grocery_list")

@login_required
def edit_purchased_item(request, item_id):
    item = get_object_or_404(
        PurchasedItem,
        id=item_id,
        household=get_household(request),
    )

    if request.method == "POST":
        form = PurchasedItemForm(request.POST, instance=item)

        if form.is_valid():
            form.save()
            messages.success(request, "Purchased item updated.")
            return redirect("grocery_list")
    else:
        form = PurchasedItemForm(instance=item)

    return render(
        request,
        "grocery/edit_item.html",
        {
            "form": form,
            "item": item,
            "purchased": True,
        },
    )

@login_required
@require_POST
def remove_purchased_item(request, item_id):
    item = get_object_or_404(
        PurchasedItem,
        id=item_id,
        household=get_household(request),
    )

    item.delete()
    messages.success(request, "Purchased item removed.")
    return redirect("grocery_list")

@login_required
@require_POST
def transfer_to_fridge(request):
    household = get_household(request)

    if request.POST.get("confirm_transfer") == "1":
        fridge_form = FridgeSelectionForm(
            request.POST,
            household=household,
        )

        formset = GroceryTransferFormSet(
            request.POST,
            request.FILES,
            prefix="transfer",
        )

        for form in formset:
            form.empty_permitted = False

        fridge_valid = fridge_form.is_valid()
        items_valid = formset.is_valid()

        if fridge_valid and items_valid:
            fridge = fridge_form.cleaned_data["fridge"]

            purchased_ids = [
                form.cleaned_data["purchased_id"]
                for form in formset
            ]

            if len(purchased_ids) != len(set(purchased_ids)):
                messages.error(
                    request,
                    "Duplicate purchased items are not allowed.",
                )
            else:
                try:
                    with transaction.atomic():
                        purchased_items = {
                            item.id: item
                            for item in PurchasedItem.objects.select_for_update().filter(
                                household=household,
                                id__in=purchased_ids,
                            )
                        }

                        if len(purchased_items) != len(purchased_ids):
                            raise ValidationError(
                                "One or more purchased items are no longer available."
                            )

                        for form in formset:
                            purchased_item = purchased_items[
                                form.cleaned_data["purchased_id"]
                            ]

                            ingredient = form.save(commit=False)
                            ingredient.fridge = fridge
                            ingredient.added_by = request.user
                            ingredient.full_clean()
                            ingredient.save()

                            purchased_item.delete()

                    messages.success(
                        request,
                        f"Transferred {len(purchased_ids)} item(s) to {fridge.name}.",
                    )

                    return redirect(
                        "fridge_stock",
                        fridge_id=fridge.id,
                    )

                except ValidationError as error:
                    messages.error(
                        request,
                        " ".join(error.messages),
                    )

    else:
        try:
            selected_ids = {
                int(item_id)
                for item_id in request.POST.getlist("selected_items")
            }
        except (TypeError, ValueError):
            messages.error(request, "Invalid item selection.")
            return redirect("grocery_list")

        if not selected_ids:
            messages.error(
                request,
                "Select at least one purchased item.",
            )
            return redirect("grocery_list")

        if len(selected_ids) > 50:
            messages.error(
                request,
                "Select no more than 50 items at a time.",
            )
            return redirect("grocery_list")

        selected_items = list(
            PurchasedItem.objects.filter(
                household=household,
                id__in=selected_ids,
            )
        )

        if len(selected_items) != len(selected_ids):
            messages.error(
                request,
                "One or more selected items are unavailable.",
            )
            return redirect("grocery_list")

        fridge_form = FridgeSelectionForm(
            household=household
        )

        formset = GroceryTransferFormSet(
            prefix="transfer",
            initial=[
                {
                    "purchased_id": item.id,
                    "name": item.name,
                    "quantity": item.quantity,
                    "unit": item.unit,
                }
                for item in selected_items
            ],
        )

    return render(
        request,
        "grocery/transfer_to_fridge.html",
        {
            "fridge_form": fridge_form,
            "formset": formset,
        },
    )