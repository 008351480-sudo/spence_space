
from decimal import Decimal
from django import forms
from .models import Fridge, Ingredient
from django.forms import formset_factory

class FridgeForm(forms.ModelForm):
    class Meta:
        model = Fridge
        fields = ["name", "location"]

class IngredientForm(forms.ModelForm):
    unit = forms.ChoiceField(
        choices=Ingredient.UNIT_CHOICES,
        required=False,
        initial="pieces",
    )

    class Meta:
        model = Ingredient
        fields = [
            "name",
            "quantity",
            "unit",
            "expiration_date",
            "barcode",
            "photo",
            "image_url",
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
        }

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity < Decimal("0.001"):
            raise forms.ValidationError("Quantity must be greater than zero.")
        return quantity

    def clean_unit(self):
        return self.cleaned_data.get("unit") or "pieces"

class EditIngredientForm(IngredientForm):
    unit = forms.ChoiceField(choices=Ingredient.UNIT_CHOICES)

    class Meta(IngredientForm.Meta):
        fields = [
            "name",
            "quantity",
            "unit",
            "expiration_date",
            "photo",
        ]

class UseIngredientForm(forms.Form):
    quantity = forms.DecimalField(
        min_value=Decimal("0.001"),
        max_digits=10,
        decimal_places=3,
        widget=forms.NumberInput(attrs={
            "min": "0.001",
            "step": "0.001",
        }),
    )

    def __init__(self, *args, ingredient=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ingredient = ingredient
        if ingredient is not None:
            self.fields["quantity"].widget.attrs["max"] = ingredient.quantity

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if self.ingredient is not None and quantity > self.ingredient.quantity:
            raise forms.ValidationError("You cannot use more than the available quantity.")
        return quantity

class BarcodePhotoForm(forms.Form):
    barcode_photo = forms.ImageField()

    def clean_barcode_photo(self):
        photo = self.cleaned_data["barcode_photo"]

        if photo.size > 10 * 1024 * 1024:
            raise forms.ValidationError(
                "The barcode image must not exceed 10 MB."
            )

        if photo.image.width * photo.image.height > 20000000:
            raise forms.ValidationError(
                "The barcode image resolution is too large."
            )

        return photo

class ReceiptForm(forms.Form):
    receipt = forms.ImageField(
        widget=forms.ClearableFileInput(attrs={
            "accept": "image/*",
        })
    )

    def clean_receipt(self):
        receipt = self.cleaned_data["receipt"]

        if receipt.size > 10 * 1024 * 1024:
            raise forms.ValidationError(
                "The receipt image must not exceed 10 MB."
            )

        if receipt.image.width * receipt.image.height > 20000000:
            raise forms.ValidationError(
                "The receipt image resolution is too large."
            )

        return receipt

class ManualIngredientForm(IngredientForm):
    unit = forms.ChoiceField(
        choices=Ingredient.UNIT_CHOICES,
        initial="pieces",
    )

    class Meta(IngredientForm.Meta):
        fields = [
            "name",
            "quantity",
            "unit",
            "expiration_date",
            "photo",
        ]
        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "e.g. Eggs",
                "maxlength": "200",
            }),
            "quantity": forms.NumberInput(attrs={
                "min": "0.001",
                "step": "0.001",
                "placeholder": "e.g. 1.5",
            }),
            "expiration_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
            "photo": forms.ClearableFileInput(attrs={
                "accept": "image/*",
            }),
        }

ManualIngredientFormSet = formset_factory(
    ManualIngredientForm,
    extra=0,
    min_num=1,
    max_num=50,
    validate_min=True,
    validate_max=True,
    can_delete=True,
)