from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Household, Profile
from grocery.models import GroceryItem


class GroceryListTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="grocery-user",
            password="test-password",
        )
        self.household = Household.objects.create(
            name="Test Household",
            owner=self.user,
        )
        Profile.objects.update_or_create(
            user=self.user,
            defaults={
                "household": self.household,
                "role": "owner",
            },
        )

    def test_grocery_list_redirects_to_login_when_logged_out(self):
        response = self.client.get(reverse("grocery_list"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('grocery_list')}",
        )

    def test_logged_in_user_can_open_grocery_list(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("grocery_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grocery List")
        self.assertContains(response, "My Fridges")
        self.assertContains(response, "Discover")
        self.assertContains(response, "My Recipes")
        self.assertContains(response, f'href="{reverse("my_fridges")}"')
        self.assertContains(response, f'href="{reverse("discover")}"')
        self.assertContains(response, f'href="{reverse("my_recipes")}"')

    def test_household_grocery_items_are_visible(self):
        GroceryItem.objects.create(
            household=self.household,
            name="Test Apples",
            quantity=2,
            unit="pieces",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("grocery_list"))
        self.assertContains(response, "Test Apples")

    def test_other_household_grocery_items_are_hidden(self):
        other_user = get_user_model().objects.create_user(
            username="other-user",
            password="test-password",
        )
        other_household = Household.objects.create(
            name="Other Household",
            owner=other_user,
        )
        GroceryItem.objects.create(
            household=other_household,
            name="Private Grocery Item",
            quantity=1,
            unit="pieces",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("grocery_list"))
        self.assertNotContains(response, "Private Grocery Item")