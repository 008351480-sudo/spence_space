
from django.shortcuts import redirect
from .models import Profile

class HouseholdRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated:
            return None

        allowed_views = {
            "household_setup",
            "logout",
            "login",
            "reset_password",
            "reset_password_sent",
            "new_password",
            "new_password_done",
        }

        match = request.resolver_match
        if match and match.url_name in allowed_views:
            return None

        if match and match.namespace == "admin" and request.user.is_staff:
            return None

        profile, _ = Profile.objects.get_or_create(user=request.user)

        if not profile.household_id:
            return redirect("household_setup")

        return None
