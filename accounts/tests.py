from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Household, Profile


class FridgePageTests(TestCase):
    def test_dashboard_links_to_discover(self):
        user = get_user_model().objects.create_user(
            username="dashboard-user",
            password="test-password",
        )
        household = Household.objects.create(name="Test Household", owner=user)
        Profile.objects.create(user=user, household=household, role="owner")
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, f'href="{reverse("discover")}"')
        self.assertContains(response, "Discover Recipes")

    def test_home_redirects_to_login(self):
        response = self.client.get("/")

        self.assertRedirects(response, reverse("login"))

    def test_home_redirects_logged_in_users_to_login(self):
        user = get_user_model().objects.create_user(
            username="home-user",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.get("/")

        self.assertRedirects(response, reverse("login"))

    def test_fridge_page_redirects_to_login_when_logged_out(self):
        response = self.client.get(reverse("fridge"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('fridge')}",
        )

    def test_logged_in_user_can_open_fridge_page(self):
        user = get_user_model().objects.create_user(
            username="fridge-user",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("fridge"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Refrigerators")

    def test_login_returns_to_fridge_page_when_requested(self):
        user = get_user_model().objects.create_user(
            username="fridge-user",
            password="test-password",
        )

        response = self.client.post(
            reverse("login"),
            {
                "username": user.username,
                "password": "test-password",
                "next": reverse("fridge"),
            },
        )

        self.assertRedirects(response, reverse("fridge"))
        self.assertEqual(self.client.get(reverse("fridge")).status_code, 200)
