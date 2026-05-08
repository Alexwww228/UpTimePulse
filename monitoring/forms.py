from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import DashboardGroup, InfrastructureAsset, Profile


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(
        choices=((Profile.Role.VIEWER, "Viewer"), (Profile.Role.DEVOPS, "DevOps")),
        initial=Profile.Role.VIEWER,
    )
    avatar = forms.ImageField(required=False)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2", "role", "avatar")


class ProfileForm(forms.ModelForm):
    avatar = forms.ImageField(required=False, widget=forms.FileInput())
    default_period = forms.ChoiceField(
        choices=(
            ("1h", "1 час"),
            ("6h", "6 часов"),
            ("24h", "24 часа"),
            ("7d", "7 дней"),
            ("30d", "30 дней"),
            ("all", "Всё время"),
        ),
        initial="24h",
    )

    class Meta:
        model = Profile
        fields = ("avatar", "display_name", "default_period")


class DashboardGroupForm(forms.ModelForm):
    members = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )

    class Meta:
        model = DashboardGroup
        fields = ("name", "members")

    def __init__(self, *args, **kwargs):
        current_user = kwargs.pop("current_user")
        super().__init__(*args, **kwargs)
        self.fields["members"].queryset = User.objects.exclude(id=current_user.id).order_by("username")


class InfrastructureAssetForm(forms.ModelForm):
    class Meta:
        model = InfrastructureAsset
        fields = ("name", "url", "check_interval_seconds")
