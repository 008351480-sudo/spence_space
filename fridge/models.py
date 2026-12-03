
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
from accounts.models import Household

class Fridge(models.Model):
    LOCATION_CHOICES = [
        ("Kitchen", "Kitchen"),
        ("Bedroom", "Bedroom"),
        ("Garage", "Garage"),
        ("Backyard", "Backyard"),
        ("Other", "Other"),
    ]

    household = models.ForeignKey(
        Household,
        on_delete=models.CASCADE,
        related_name="fridges",
    )
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=20, choices=LOCATION_CHOICES, default="Kitchen")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.name} ({self.location})"

class Ingredient(models.Model):
    UNIT_CHOICES = [
        ("pieces", "Pieces"),
        ("servings", "Servings"),
        ("packages", "Packages"),
        ("cans", "Cans"),
        ("bottles", "Bottles"),
        ("bags", "Bags"),
        ("boxes", "Boxes"),
        ("cups", "Cups"),
        ("tbsp", "Tablespoons"),
        ("tsp", "Teaspoons"),
        ("oz", "Ounces"),
        ("fl_oz", "Fluid Ounces"),
        ("lbs", "Pounds"),
        ("g", "Grams"),
        ("kg", "Kilograms"),
        ("ml", "Milliliters"),
        ("l", "Liters"),
        ("pints", "Pints"),
        ("quarts", "Quarts"),
        ("gallons", "Gallons"),
    ]

    fridge = models.ForeignKey(
        Fridge,
        on_delete=models.CASCADE,
        related_name="ingredients",
    )
    name = models.CharField(max_length=200)
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default="pieces",
    )
    expiration_date = models.DateField(null=True, blank=True)
    barcode = models.CharField(max_length=50, blank=True)
    photo = models.ImageField(upload_to="ingredient_photos/", blank=True)
    image_url = models.URLField(max_length=500, blank=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="ingredients_added",
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["expiration_date", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="ingredient_quantity_positive",
            ),
        ]

    def picture(self):
        if self.photo:
            return self.photo.url
        return self.image_url

    def is_expired(self):
        return self.expiration_date is not None and self.expiration_date < timezone.localdate()

    def days_until_expiration(self):
        if self.expiration_date is None:
            return None
        return (self.expiration_date - timezone.localdate()).days

    def is_expiring_soon(self):
        days = self.days_until_expiration()
        return days is not None and 0 <= days <= 3

    def expiration_status(self):
        if self.expiration_date is None:
            return "unknown"
        if self.is_expired():
            return "expired"
        if self.is_expiring_soon():
            return "expiring"
        return "fresh"

    def display_quantity(self):
        return format(self.quantity.normalize(), "f")

    def __str__(self):
        return f"{self.name} - {self.display_quantity()} {self.unit} ({self.fridge.name})"

class SavedRecipe(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_recipes",
    )
    recipe_id = models.CharField(max_length=50)
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "recipe_id"],
                name="unique_saved_recipe",
            ),
        ]

    def __str__(self):
        return f"{self.user.username} saved {self.recipe_id}"
