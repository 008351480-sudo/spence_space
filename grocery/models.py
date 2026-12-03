from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from accounts.models import Household
from fridge.models import Ingredient

class GroceryItem(models.Model):
    name = models.CharField(max_length=100)
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    unit = models.CharField(
        max_length=20,
        choices=Ingredient.UNIT_CHOICES,
        default="pieces",
    )
    household = models.ForeignKey(
        Household,
        on_delete=models.CASCADE,
        related_name="grocery_items",
    )

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="grocery_quantity_positive",
            ),
        ]

    def display_quantity(self):
        return format(Decimal(str(self.quantity)).normalize(), "f")

    def __str__(self):
        return f"{self.name} - {self.display_quantity()} {self.get_unit_display()}"

class PurchasedItem(models.Model):
    name = models.CharField(max_length=100)
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    unit = models.CharField(
        max_length=20,
        choices=Ingredient.UNIT_CHOICES,
        default="pieces",
    )
    household = models.ForeignKey(
        Household,
        on_delete=models.CASCADE,
        related_name="purchased_items",
    )

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="purchased_quantity_positive",
            ),
        ]

    def display_quantity(self):
        return format(Decimal(str(self.quantity)).normalize(), "f")

    def __str__(self):
        return f"{self.name} - {self.display_quantity()} {self.get_unit_display()}"