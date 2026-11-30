"""Django admin integration. Web account manager uses stricter workflows."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import AuditLog, User
from .permissions import is_platform_admin
from .services import log_event


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username", "display_name", "role", "department_code", "student_number",
        "email", "is_active", "is_staff", "last_login",
    )
    list_display_links = ("username",)
    list_filter = ("role", "department_code", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "first_name", "last_name", "email", "student_number")
    ordering = ("username",)
    list_per_page = 50
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("PO Tracker kimliği", {"fields": ("role", "student_number", "department_code")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("PO Tracker kimliği", {
            "fields": ("first_name", "last_name", "email", "role", "student_number", "department_code"),
        }),
    )

    def has_add_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return is_platform_admin(request.user) and super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        # A staff user with Django change_user permission could otherwise
        # grant themselves superuser/group permissions through this form.
        return request.user.is_active and request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        # Preserve enrollments and protected grade/course references.
        return False

    def get_form(self, request, obj=None, **kwargs):
        base_form = super().get_form(request, obj, **kwargs)

        class ProtectedUserForm(base_form):
            def clean(self):
                cleaned = super().clean()
                if self.instance.pk == request.user.pk:
                    if any(cleaned.get(field) is False for field in
                           ("is_active", "is_staff", "is_superuser")):
                        raise ValidationError("Kendi yönetici erişiminizi kaldıramazsınız.")
                return cleaned

        return ProtectedUserForm

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change or form.changed_data:
            log_event(
                actor=request.user, target=obj,
                action=AuditLog.Action.USER_UPDATED if change else AuditLog.Action.USER_CREATED,
                metadata={"source": "django_admin", "fields": sorted(
                    field for field in form.changed_data if "password" not in field
                )},
            )

    @transaction.atomic
    def user_change_password(self, request, id, form_url=""):
        before = self.get_object(request, id)
        old_password = before.password if before else None
        response = super().user_change_password(request, id, form_url)
        if request.method == "POST" and response.status_code == 302 and before:
            before.refresh_from_db()
            if before.password != old_password:
                log_event(actor=request.user, target=before,
                          action=AuditLog.Action.PASSWORD_CHANGED,
                          metadata={"source": "django_admin"})
        return response


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor", "target")
    list_filter = ("action", "created_at")
    search_fields = ("actor__username", "target__username")
    readonly_fields = ("created_at", "actor", "target", "action", "metadata")
    date_hierarchy = "created_at"
    list_select_related = ("actor", "target")
    list_per_page = 50

    def has_view_permission(self, request, obj=None):
        return is_platform_admin(request.user) and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
