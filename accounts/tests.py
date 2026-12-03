from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Household, Profile


class AccountTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="test-user",
            email="test@example.com",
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

    def test_dashboard_links_to_discover(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'href="{reverse("discover")}"')

    def test_home_redirects_logged_out_users_to_login(self):
        response = self.client.get(reverse("my_fridges"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('my_fridges')}",
        )

    def test_logged_in_user_can_open_refrigerators(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("my_fridges"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Refrigerators")

    def test_login_with_username(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.user.username,
                "password": "test-password",
            },
        )
        self.assertRedirects(response, reverse("my_fridges"))

    def test_login_with_email(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.user.email,
                "password": "test-password",
            },
        )
        self.assertRedirects(response, reverse("my_fridges"))

    def test_invalid_password(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.user.username,
                "password": "incorrect-password",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_user_without_household_redirects_to_setup(self):
        user = get_user_model().objects.create_user(
            username="no-household",
            password="test-password",
        )
        self.client.force_login(user)
        response = self.client.get(reverse("my_fridges"))
        self.assertRedirects(response, reverse("household_setup"))

    def test_logout(self):
        self.client.force_login(self.user)
        self.client.post(reverse("logout"))
        self.assertNotIn("_auth_user_id", self.client.session)