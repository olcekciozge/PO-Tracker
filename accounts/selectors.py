"""Query-only helpers: keep all department scoping in one audited location."""

from django.contrib.auth import get_user_model
from django.db.models import Count, Q

from .models import AuditLog, User
from .permissions import can_view_roster, is_platform_admin


USER_SORT_OPTIONS = {
    "username": ("Kullanıcı adı", ("username", "pk")),
    "name": ("Ad soyad", ("first_name", "last_name", "username", "pk")),
    "newest": ("En yeni hesaplar", ("-date_joined", "-pk")),
    "oldest": ("En eski hesaplar", ("date_joined", "pk")),
}


def visible_users_for(actor):
    """Return the only users this actor may list; never return all by default."""
    user_model = get_user_model()
    queryset = user_model.objects.all().order_by("username", "pk")
    if is_platform_admin(actor):
        return queryset
    if can_view_roster(actor):
        return queryset.filter(
            department_code=actor.department_code,
            role__in=(User.Role.STUDENT, User.Role.INSTRUCTOR),
            is_superuser=False,
        )
    return queryset.none()


def search_users(queryset, term="", role="", status="", department="", sort=""):
    term = (term or "").strip()[:100]
    if term:
        queryset = queryset.filter(
            Q(username__icontains=term)
            | Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(email__icontains=term)
            | Q(student_number__icontains=term)
        )
    if role in User.Role.values:
        queryset = queryset.filter(role=role)
    if status == "active":
        queryset = queryset.filter(is_active=True)
    if status == "inactive":
        queryset = queryset.filter(is_active=False)
    if department:
        queryset = queryset.filter(department_code=department.strip().upper())
    ordering = USER_SORT_OPTIONS.get(sort, USER_SORT_OPTIONS["username"])[1]
    return queryset.order_by(*ordering)


def role_totals_for(actor):
    queryset = visible_users_for(actor)
    counts = dict(queryset.order_by().values("role").annotate(total=Count("pk"))
                  .values_list("role", "total"))
    return {role: counts.get(role, 0) for role in User.Role.values}


def audit_entries_for(actor, filters):
    """Read-only audit search. Dates use the project's current time zone."""
    entries = AuditLog.objects.select_related("actor", "target")
    if not is_platform_admin(actor):
        return entries.none()
    if filters.get("target_id"):
        entries = entries.filter(target_id=filters["target_id"])
    if filters.get("action"):
        entries = entries.filter(action=filters["action"])
    if filters.get("actor"):
        entries = entries.filter(actor__username__icontains=filters["actor"])
    if filters.get("target"):
        entries = entries.filter(target__username__icontains=filters["target"])
    if filters.get("start_date"):
        entries = entries.filter(created_at__date__gte=filters["start_date"])
    if filters.get("end_date"):
        entries = entries.filter(created_at__date__lte=filters["end_date"])
    return entries
