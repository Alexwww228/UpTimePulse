from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect

from .models import Profile


def role_required(*allowed_roles: str):
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def wrapped_view(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            role = request.user.profile.role
            if role not in allowed_roles:
                messages.error(request, "Недостаточно прав для выполнения действия.")
                return redirect("dashboard")
            return view_func(request, *args, **kwargs)

        return wrapped_view

    return decorator


def can_manage_assets() -> tuple[str, str]:
    return (Profile.Role.ADMIN, Profile.Role.DEVOPS)
