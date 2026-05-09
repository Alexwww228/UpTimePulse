from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Avg, Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import DashboardGroupForm, InfrastructureAssetForm, ProfileForm, RegistrationForm
from .models import DashboardGroup, InfrastructureAsset, MonitoringLog
from .permissions import can_manage_assets, role_required
from .services import check_asset, collect_asset_metrics


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegistrationForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        user: User = form.save(commit=False)
        user.email = form.cleaned_data["email"]
        user.save()

        profile = user.profile
        requested_role = form.cleaned_data["role"]
        if requested_role not in ("Viewer", "DevOps"):
            requested_role = "Viewer"
        profile.role = requested_role
        avatar = form.cleaned_data.get("avatar")
        if avatar:
            profile.avatar = avatar
        profile.save()

        login(request, user)
        return redirect("dashboard")

    return render(request, "registration/register.html", {"form": form})


def _my_dashboard_groups(user):
    """Команды, где пользователь участник или владелец (без чужих групп)."""
    return (
        DashboardGroup.objects.filter(Q(members=user) | Q(owner=user))
        .distinct()
        .prefetch_related("members")
        .order_by("name")
    )


@login_required
def profile_view(request):
    profile = request.user.profile
    action = request.POST.get("group_action") if request.method == "POST" else ""
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    group_form = DashboardGroupForm(request.POST or None, current_user=request.user)

    if request.method == "POST" and action != "create" and form.is_valid():
        updated_profile = form.save(commit=False)
        updated_profile.role = profile.role
        updated_profile.save()
        return redirect("profile")
    if request.method == "POST" and action == "create" and group_form.is_valid():
        dashboard_group = group_form.save(commit=False)
        dashboard_group.owner = request.user
        dashboard_group.save()
        group_form.save_m2m()
        dashboard_group.members.add(request.user)
        return redirect("profile")

    user_groups = _my_dashboard_groups(request.user)
    return render(
        request,
        "monitoring/profile.html",
        {
            "form": form,
            "group_form": group_form,
            "user_groups": user_groups,
            "members_field_id": f"id_{group_form['members'].html_name}",
        },
    )


@login_required
def dashboard_group_delete_view(request, pk: int):
    group = get_object_or_404(DashboardGroup, pk=pk, owner=request.user)
    if request.method == "POST":
        group.delete()
    return redirect("profile")


@login_required
def dashboard_group_update_view(request, pk: int):
    group = get_object_or_404(DashboardGroup, pk=pk, owner=request.user)
    group_form = DashboardGroupForm(request.POST or None, instance=group, current_user=request.user)
    if request.method == "POST" and group_form.is_valid():
        updated_group = group_form.save()
        updated_group.members.add(request.user)
        return redirect("profile")
    return render(
        request,
        "monitoring/dashboard_group_form.html",
        {"group_form": group_form, "group": group, "members_field_id": f"id_{group_form['members'].html_name}"},
    )


@login_required
def dashboard_view(request):
    view_mode = request.GET.get("view") or "personal"
    if view_mode not in ("personal", "team"):
        view_mode = "personal"

    selected_profile_id = request.GET.get("profile") or ""
    selected_group_id = request.GET.get("group") or ""
    profile_query = request.GET.get("profile_q", "").strip()
    can_view_team = request.user.profile.role in ("Admin", "DevOps")
    my_groups = _my_dashboard_groups(request.user) if can_view_team else DashboardGroup.objects.none()

    team_profiles = []
    selected_team_user = None

    if view_mode == "team" and can_view_team:
        selected_group = None
        if selected_group_id.isdigit():
            selected_group = my_groups.filter(id=int(selected_group_id)).first()
        if not selected_group and my_groups.exists():
            selected_group = my_groups.first()
            selected_group_id = str(selected_group.id)

        scope_ids = []
        if selected_group:
            scope_ids = list(selected_group.members.values_list("id", flat=True))

        team_profiles = (
            User.objects.select_related("profile")
            .filter(id__in=scope_ids, is_active=True)
            .order_by("username")
        )
        if profile_query:
            team_profiles = team_profiles.filter(
                Q(username__icontains=profile_query) | Q(profile__display_name__icontains=profile_query)
            )

        if selected_group and scope_ids:
            assets = InfrastructureAsset.objects.filter(owner_id__in=scope_ids)
            logs = MonitoringLog.objects.filter(asset__owner_id__in=scope_ids)
        else:
            assets = InfrastructureAsset.objects.none()
            logs = MonitoringLog.objects.none()

        if selected_profile_id.isdigit():
            uid = int(selected_profile_id)
            if uid in scope_ids:
                selected_team_user = User.objects.filter(id=uid).first()
        if selected_team_user:
            assets = assets.filter(owner=selected_team_user)
            logs = logs.filter(asset__owner=selected_team_user)
    else:
        assets = InfrastructureAsset.objects.filter(owner=request.user)
        logs = MonitoringLog.objects.filter(asset__owner=request.user)

    selected_asset_id = request.GET.get("asset") or ""
    period = request.GET.get("period") or request.user.profile.default_period or "24h"
    if selected_asset_id.isdigit():
        logs = logs.filter(asset_id=int(selected_asset_id))

    now = timezone.now()
    period_map = {
        "1h": 3600,
        "6h": 6 * 3600,
        "24h": 24 * 3600,
        "7d": 7 * 24 * 3600,
        "30d": 30 * 24 * 3600,
        "all": None,
    }
    seconds = period_map.get(period, 24 * 3600)
    if seconds is not None:
        logs = logs.filter(timestamp__gte=now - timezone.timedelta(seconds=seconds))

    total_checks = logs.count()
    up_checks = logs.filter(result=True).count()
    error_checks = logs.filter(result=False).count()
    uptime_percent = round((up_checks / total_checks) * 100, 2) if total_checks else 0.0
    error_rate_percent = round((error_checks / total_checks) * 100, 2) if total_checks else 0.0
    avg_response = logs.exclude(response_time_ms__isnull=True).aggregate(
        avg=Avg("response_time_ms")
    )["avg"] or 0.0

    asset_stats = []
    for asset in assets:
        metrics = collect_asset_metrics(asset)
        next_check_at = None
        if asset.last_checked_at:
            next_check_at = asset.last_checked_at + timezone.timedelta(
                seconds=asset.check_interval_seconds
            )
        asset_stats.append({"asset": asset, "next_check_at": next_check_at, **metrics})

    context = {
        "assets_count": assets.count(),
        "total_checks": total_checks,
        "uptime_percent": uptime_percent,
        "error_rate_percent": error_rate_percent,
        "avg_response_time_ms": round(avg_response, 2),
        "asset_stats": asset_stats,
        "recent_logs": logs.select_related("asset")[:25],
        "assets": assets,
        "selected_asset_id": selected_asset_id,
        "selected_period": period,
        "dashboard_view_mode": view_mode,
        "team_profiles": team_profiles,
        "selected_profile_id": selected_profile_id,
        "dashboard_groups": my_groups,
        "selected_group_id": selected_group_id,
        "selected_profile_query": profile_query,
        "is_team_dashboard_available": can_view_team,
        "has_team_groups": my_groups.exists() if can_view_team else False,
    }
    return render(request, "monitoring/dashboard.html", context)


@role_required(*can_manage_assets())
def run_scan_view(request):
    if request.method != "POST":
        return redirect("dashboard")

    assets = InfrastructureAsset.objects.filter(owner=request.user, is_active=True)
    for asset in assets:
        check_asset(asset)

    return redirect("dashboard")


@login_required
def export_logs_csv_view(request):
    view_mode = request.GET.get("view") or "personal"
    if view_mode not in ("personal", "team"):
        view_mode = "personal"

    selected_profile_id = request.GET.get("profile") or ""
    selected_group_id = request.GET.get("group") or ""
    can_view_team = request.user.profile.role in ("Admin", "DevOps")
    my_groups = _my_dashboard_groups(request.user) if can_view_team else DashboardGroup.objects.none()

    if view_mode == "team" and can_view_team:
        logs = MonitoringLog.objects.all().select_related("asset")
        selected_group = None
        member_ids = []
        if selected_group_id.isdigit():
            selected_group = my_groups.filter(id=int(selected_group_id)).first()
        if not selected_group and my_groups.exists():
            selected_group = my_groups.first()
        if selected_group:
            member_ids = list(selected_group.members.values_list("id", flat=True))
            logs = logs.filter(asset__owner_id__in=member_ids)
        else:
            logs = logs.none()
        if selected_profile_id.isdigit():
            uid = int(selected_profile_id)
            if selected_group and uid in member_ids:
                logs = logs.filter(asset__owner_id=uid)
    else:
        logs = MonitoringLog.objects.filter(asset__owner=request.user).select_related("asset")

    asset_id = request.GET.get("asset") or ""
    if asset_id.isdigit():
        logs = logs.filter(asset_id=int(asset_id))

    period = request.GET.get("period") or "all"
    now = timezone.now()
    period_map = {
        "1h": 3600,
        "6h": 6 * 3600,
        "24h": 24 * 3600,
        "7d": 7 * 24 * 3600,
        "30d": 30 * 24 * 3600,
        "all": None,
    }
    seconds = period_map.get(period, None)
    if seconds is not None:
        logs = logs.filter(timestamp__gte=now - timezone.timedelta(seconds=seconds))

    logs = logs.order_by("-timestamp")

    lines = ["timestamp,asset,url,result,response_code,response_time_ms"]
    for log in logs:
        ts = timezone.localtime(log.timestamp).isoformat()
        asset = log.asset
        lines.append(
            f"{ts},{asset.name},{asset.url},{'UP' if log.result else 'DOWN'},"
            f"{log.response_code or ''},{log.response_time_ms or ''}"
        )

    content = "\n".join(lines) + "\n"
    resp = HttpResponse(content, content_type="text/csv; charset=utf-8")
    filename = "uptimepulse_logs.csv"
    if asset_id.isdigit():
        filename = f"uptimepulse_logs_asset_{asset_id}.csv"
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@login_required
def asset_list_view(request):
    assets = InfrastructureAsset.objects.filter(owner=request.user).annotate(
        checks_count=Count("logs"),
        error_count=Count("logs", filter=Q(logs__result=False)),
    )
    return render(request, "monitoring/asset_list.html", {"assets": assets})


@role_required(*can_manage_assets())
def asset_create_view(request):
    form = InfrastructureAssetForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        asset = form.save(commit=False)
        asset.owner = request.user
        asset.save()
        return redirect("asset_list")
    return render(request, "monitoring/asset_form.html", {"form": form, "title": "Создать ресурс"})


@role_required(*can_manage_assets())
def asset_update_view(request, pk: int):
    asset = get_object_or_404(InfrastructureAsset, pk=pk, owner=request.user)
    form = InfrastructureAssetForm(request.POST or None, instance=asset)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("asset_list")
    return render(request, "monitoring/asset_form.html", {"form": form, "title": "Редактировать ресурс"})


@role_required(*can_manage_assets())
def asset_delete_view(request, pk: int):
    asset = get_object_or_404(InfrastructureAsset, pk=pk, owner=request.user)
    if request.method == "POST":
        asset.delete()
        return redirect("asset_list")
    return render(request, "monitoring/asset_confirm_delete.html", {"asset": asset})


@role_required(*can_manage_assets())
def asset_toggle_monitoring_view(request, pk: int):
    asset = get_object_or_404(InfrastructureAsset, pk=pk, owner=request.user)
    if request.method == "POST":
        asset.is_active = not asset.is_active
        asset.save(update_fields=["is_active"])
    return redirect("asset_list")


def healthcheck_view(request):
    return JsonResponse({"status": "ok", "service": "uptimepulse"})

@login_required
def dashboard_live_view(request):
    """JSON endpoint for real-time dashboard polling."""
    view_mode = request.GET.get("view") or "personal"
    if view_mode not in ("personal", "team"):
        view_mode = "personal"

    selected_profile_id = request.GET.get("profile") or ""
    selected_group_id = request.GET.get("group") or ""
    can_view_team = request.user.profile.role in ("Admin", "DevOps")
    my_groups = _my_dashboard_groups(request.user) if can_view_team else DashboardGroup.objects.none()

    if view_mode == "team" and can_view_team:
        selected_group = None
        if selected_group_id.isdigit():
            selected_group = my_groups.filter(id=int(selected_group_id)).first()
        if not selected_group and my_groups.exists():
            selected_group = my_groups.first()

        scope_ids = list(selected_group.members.values_list("id", flat=True)) if selected_group else []
        assets = InfrastructureAsset.objects.filter(owner_id__in=scope_ids)
        logs = MonitoringLog.objects.filter(asset__owner_id__in=scope_ids)

        if selected_profile_id.isdigit():
            uid = int(selected_profile_id)
            if uid in scope_ids:
                assets = assets.filter(owner_id=uid)
                logs = logs.filter(asset__owner_id=uid)
    else:
        assets = InfrastructureAsset.objects.filter(owner=request.user)
        logs = MonitoringLog.objects.filter(asset__owner=request.user)

    selected_asset_id = request.GET.get("asset") or ""
    period = request.GET.get("period") or request.user.profile.default_period or "24h"
    if selected_asset_id.isdigit():
        logs = logs.filter(asset_id=int(selected_asset_id))

    now = timezone.now()
    period_map = {"1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800, "30d": 2592000, "all": None}
    seconds = period_map.get(period, 86400)
    if seconds is not None:
        logs = logs.filter(timestamp__gte=now - timezone.timedelta(seconds=seconds))

    total = logs.count()
    up = logs.filter(result=True).count()
    err = total - up
    avg_r = logs.exclude(response_time_ms__isnull=True).aggregate(avg=Avg("response_time_ms"))["avg"] or 0.0

    asset_list = []
    for asset in assets:
        metrics = collect_asset_metrics(asset)
        next_check_at = None
        if asset.last_checked_at:
            next_check_at = asset.last_checked_at + timezone.timedelta(
                seconds=asset.check_interval_seconds
            )
        asset_list.append({
            "id": asset.id,
            "name": asset.name,
            "status": asset.status,
            "last_checked_at": asset.last_checked_at.strftime("%d.%m.%Y %H:%M") if asset.last_checked_at else None,
            "next_check_at": next_check_at.strftime("%d.%m.%Y %H:%M") if next_check_at else None,
            "uptime_percent": metrics["uptime_percent"],
            "error_rate_percent": metrics["error_rate_percent"],
            "avg_response_time_ms": metrics["avg_response_time_ms"],
        })

    recent = []
    for log in logs.select_related("asset")[:25]:
        recent.append({
            "asset": log.asset.name,
            "result": log.result,
            "response_code": log.response_code,
            "response_time_ms": log.response_time_ms,
            "timestamp": log.timestamp.strftime("%d.%m.%Y %H:%M:%S"),
        })

    return JsonResponse({
        "assets_count": assets.count(),
        "total_checks": total,
        "uptime_percent": round((up / total) * 100, 2) if total else 0.0,
        "error_rate_percent": round((err / total) * 100, 2) if total else 0.0,
        "avg_response_time_ms": round(avg_r, 2),
        "assets": asset_list,
        "recent_logs": recent,
    })
