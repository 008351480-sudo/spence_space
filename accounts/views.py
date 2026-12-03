
from django.contrib import messages
from django.db import transaction
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.http import HttpResponseForbidden
from .forms import SignUpForm, HouseholdSetupForm
from .models import Household, Profile

class FridgeLoginView(LoginView):
    template_name = "accounts/login.html"

class FridgeLogoutView(LogoutView):
    next_page = "login"

@transaction.atomic
def signup_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            action = form.cleaned_data["household_action"]
            if action == "create":
                household = Household.objects.create(
                    name=form.cleaned_data["household_name"],
                    owner=user,
                )
                Profile.objects.create(user=user, household=household, role="owner")
            else:
                household = Household.objects.get(
                    invite_code=form.cleaned_data["invite_code"]
                )
                Profile.objects.create(user=user, household=household, role="member")
            login(request, user)
            return redirect("dashboard")
    else:
        form = SignUpForm()
    return render(request, "accounts/signup.html", {"form": form})

@login_required
def dashboard_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if not profile.household_id:
        return redirect("household_setup")
    household = profile.household
    members = household.members.select_related("user")
    return render(request, "accounts/dashboard.html", {
        "household": household,
        "members": members,
        "is_owner": profile.role == "owner" and household.owner_id == request.user.id,
    })

@login_required
@transaction.atomic
def household_setup_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile = Profile.objects.select_for_update().get(pk=profile.pk)
    if profile.household_id:
        return redirect("dashboard")
    if request.method == "POST":
        form = HouseholdSetupForm(request.POST)
        if form.is_valid():
            action = form.cleaned_data["household_action"]
            if action == "create":
                household = Household.objects.create(
                    name=form.cleaned_data["household_name"],
                    owner=request.user,
                )
                profile.role = "owner"
            else:
                household = Household.objects.filter(
                    invite_code=form.cleaned_data["invite_code"]
                ).first()
                if household is None:
                    form.add_error("invite_code", "This invite code is no longer valid.")
                    return render(request, "accounts/household-setup.html", {"form": form})
                profile.role = "member"
            profile.household = household
            profile.save(update_fields=["household", "role"])
            messages.success(request, f"You are now part of {household.name}.")
            return redirect("dashboard")
    else:
        form = HouseholdSetupForm()
    return render(request, "accounts/household-setup.html", {"form": form})

@login_required
@require_POST
@transaction.atomic
def leave_household_view(request):
    profile = get_object_or_404(
        Profile.objects.select_for_update(),
        user=request.user,
    )
    if not profile.household_id:
        return redirect("household_setup")
    if profile.role != "member" or profile.household.owner_id == request.user.id:
        return HttpResponseForbidden("Household owners cannot leave their household.")
    household_name = profile.household.name
    profile.household = None
    profile.role = "member"
    profile.save(update_fields=["household", "role"])
    messages.success(request, f"You have left {household_name}.")
    return redirect("household_setup")

@login_required
@require_POST
@transaction.atomic
def remove_member_view(request, member_id):
    profile = get_object_or_404(
        Profile.objects.select_for_update(),
        user=request.user,
    )
    if not profile.household_id:
        return redirect("household_setup")
    household = profile.household
    if profile.role != "owner" or household.owner_id != request.user.id:
        return HttpResponseForbidden("Only household owners can remove members.")
    member = get_object_or_404(
        Profile.objects.select_for_update(),
        id=member_id,
        household=household,
        role="member",
    )
    if member.user_id == request.user.id or member.user_id == household.owner_id:
        return HttpResponseForbidden("The household owner cannot be removed.")
    username = member.user.username
    member.household = None
    member.role = "member"
    member.save(update_fields=["household", "role"])
    household.invite_code = Household._generate_unique_invite_code()
    household.save(update_fields=["invite_code"])
    messages.success(request, f"{username} has been removed. Your invite code has been updated.")
    return redirect("dashboard")

def home_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")
