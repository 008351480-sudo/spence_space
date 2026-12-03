from django import forms
from django.forms import formset_factory
from .models import GroceryItem, PurchasedItem
from fridge.models import Fridge, Ingredient

class GroceryItemForm(forms.ModelForm):
    class Meta:
        model = GroceryItem
        fields = ["name", "quantity", "unit"]
        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "e.g. Eggs",
                "maxlength": "100",
            }),
            "quantity": forms.NumberInput(attrs={
                "min": "0.001",
                "step": "0.001",
                "placeholder": "e.g. 1.5",
            }),
        }

GroceryItemFormSet = formset_factory(
    GroceryItemForm,
    extra=0,
    min_num=1,
    max_num=50,
    validate_min=True,
    validate_max=True,
    can_delete=True,
)

class PurchasedItemForm(forms.ModelForm):
    class Meta:
        model = PurchasedItem
        fields = ["name", "quantity", "unit"]
        widgets = {
            "quantity": forms.NumberInput(attrs={
                "min": "0.001",
                "step": "0.001",
            }),
        }

class FridgeSelectionForm(forms.Form):
    fridge = forms.ModelChoiceField(
        queryset=Fridge.objects.none(),
        empty_label="Select a refrigerator",
        label="Destination Refrigerator",
    )

    def __init__(self, *args, household=None, **kwargs):
        super().__init__(*args, **kwargs)
        if household is not None:
            self.fields["fridge"].queryset = Fridge.objects.filter(
                household=household
            )

class GroceryTransferForm(forms.ModelForm):
    purchased_id = forms.IntegerField(
        min_value=1,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = Ingredient
        fields = [
            "name",
            "quantity",
            "unit",
            "expiration_date",
            "photo",
        ]
        widgets = {
            "quantity": forms.NumberInput(attrs={
                "min": "0.001",
                "step": "0.001",
            }),
            "expiration_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
            "photo": forms.ClearableFileInput(attrs={
                "accept": "image/*",
            }),
        }

GroceryTransferFormSet = formset_factory(
    GroceryTransferForm,
    extra=0,
    min_num=1,
    max_num=50,
    validate_min=True,
    validate_max=True,
)