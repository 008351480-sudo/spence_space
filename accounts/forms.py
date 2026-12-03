
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Household

HOUSEHOLD_CHOICES = [
    ("create", "Create a new household"),
    ("join", "Join an existing household with an invite code"),
]

def validate_household(form, cleaned_data):
    action = cleaned_data.get("household_action")
    if action == "create" and not cleaned_data.get("household_name"):
        form.add_error("household_name", "Please name your household.")
    if action == "join":
        code = (cleaned_data.get("invite_code") or "").strip().upper()
        if not code:
            form.add_error("invite_code", "Enter the invite code you were given.")
        elif not Household.objects.filter(invite_code=code).exists():
            form.add_error("invite_code", "That invite code doesn't match any household.")
        else:
            cleaned_data["invite_code"] = code
    return cleaned_data

class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)
    household_action = forms.ChoiceField(
        choices=HOUSEHOLD_CHOICES,
        widget=forms.RadioSelect,
        initial="create",
        label="Family / Household",
    )
    household_name = forms.CharField(
        max_length=100,
        required=False,
        help_text="Only needed if you're creating a new household.",
    )
    invite_code = forms.CharField(
        max_length=8,
        required=False,
        help_text="Only needed if you're joining an existing household.",
    )

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean(self):
        return validate_household(self, super().clean())

class HouseholdSetupForm(forms.Form):
    household_action = forms.ChoiceField(
        choices=HOUSEHOLD_CHOICES,
        widget=forms.RadioSelect,
        initial="create",
    )
    household_name = forms.CharField(max_length=100, required=False)
    invite_code = forms.CharField(max_length=8, required=False)

    def clean(self):
        return validate_household(self, super().clean())
