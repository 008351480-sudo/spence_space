from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Household, Profile


class GroceryListTests(TestCase):
    def test_grocery_list_redirects_to_login_when_logged_out(self):
        response = self.client.get(reverse("grocery_list"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('grocery_list')}",
        )

    def test_logged_in_user_can_open_grocery_list(self):
        user = get_user_model().objects.create_user(
            username="grocery-user",
            password="test-password",
        )
        household = Household.objects.create(name="Test household", owner=user)
        Profile.objects.create(user=user, household=household, role="owner")
        self.client.force_login(user)

        response = self.client.get(reverse("grocery_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grocery List")
        self.assertContains(response, "My Fridges")
        self.assertContains(response, "Discover")
        self.assertContains(response, "My Recipes")
        self.assertContains(response, f'href="{reverse("fridge")}"')
        self.assertContains(response, f'href="{reverse("discover")}"')
        self.assertContains(response, 'href="/recipes.html"')
