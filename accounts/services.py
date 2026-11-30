"""Transactional account management: the only place business mutations occur."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import AuditLog, User
from .permissions import can_assign_role, can_manage_target


MANAGED_FIELDS = (
    "first_name", "last_name", "email", "role", "student_number", "department_code"
)


def log_event(*, actor, target, action, metadata=None):
    """Avoid free-form request data in audit metadata to prevent secret leaks."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        target=target if getattr(target, "pk", None) else None,
        action=action,
        metadata=metadata or {},
    )


def _require_manager(actor, target=None):
    if not can_manage_target(actor, target):
        raise PermissionDenied("Bu hesap üzerinde işlem yapamazsınız.")


def _lock_manager_and_target(actor, target=None):
    """Authorize database identities, not objects mutated by ModelForm.clean.

    Always acquire account locks in primary-key order. This also serializes
    simultaneous attempts by two administrators to disable one another.
    Call only inside an atomic transaction.
    """
    _require_manager(actor)
    ids = {actor.pk}
    if target is not None:
        ids.add(target.pk)
    users = {
        user.pk: user for user in User.objects.select_for_update()
        .filter(pk__in=ids).order_by("pk")
    }
    current_actor = users.get(actor.pk)
    current_target = users.get(target.pk) if target is not None else None
    if current_actor is None or (target is not None and current_target is None):
        raise PermissionDenied("Hesap artık mevcut değil.")
    _require_manager(current_actor, current_target)
    return current_actor, current_target


@transaction.atomic
def create_account(*, actor, form):
    """Create an account from a prevalidated form and audit its assigned role."""
    actor, _ = _lock_manager_and_target(actor)
    if not form.is_valid():
        raise ValidationError("Hesap formu geçerli değil.")
    new_user = form.save(commit=False)
    if not can_assign_role(actor, new_user.role):
        raise PermissionDenied("Seçilen rolü atama yetkiniz yok.")
    new_user.is_staff = bool(new_user.role == User.Role.ADMIN and actor.is_superuser)
    new_user.is_superuser = False
    new_user.full_clean()
    new_user.save()
    log_event(
        actor=actor, target=new_user, action=AuditLog.Action.USER_CREATED,
        metadata={"role": new_user.role},
    )
    return new_user


@transaction.atomic
def update_account(*, actor, target, form):
    """Update allowlisted fields, not password / is_staff / is_superuser."""
    actor, user = _lock_manager_and_target(actor, target)
    if form.instance.pk != user.pk:
        raise PermissionDenied("Form ile hedef hesap eşleşmiyor.")
    if not form.is_valid():
        raise ValidationError("Hesap formu geçerli değil.")
    previous = {key: getattr(user, key) for key in MANAGED_FIELDS}
    role = form.cleaned_data["role"]
    if not can_assign_role(actor, role):
        raise PermissionDenied("Seçilen rolü atama yetkiniz yok.")
    if user.is_superuser and role != User.Role.ADMIN:
        raise PermissionDenied("Süper kullanıcı rolü değiştirilemez.")
    # Staff is deliberately not a public form field. Only a superuser may
    # promote an account to platform administrator through this service.
    for key in MANAGED_FIELDS:
        setattr(user, key, form.cleaned_data[key])
    if previous["role"] != role:
        user.is_staff = bool(role == User.Role.ADMIN and actor.is_superuser)
    user.full_clean()
    changed = sorted(
        key for key in MANAGED_FIELDS if previous[key] != getattr(user, key)
    )
    if changed:
        user.save(update_fields=[*MANAGED_FIELDS, "is_staff"])
        log_event(
            actor=actor, target=user, action=AuditLog.Action.USER_UPDATED,
            metadata={"fields": changed, "role": user.role},
        )
    return user


@transaction.atomic
def set_account_active(*, actor, target, active):
    """Disable login without deleting grades or violating self-protection."""
    actor, user = _lock_manager_and_target(actor, target)
    if not isinstance(active, bool):
        raise ValidationError("Hesap durumu boolean olmalı.")
    if user.is_superuser and not active:
        remaining = User.objects.filter(is_superuser=True, is_active=True).exclude(pk=user.pk)
        if not remaining.exists():
            raise PermissionDenied("Son aktif süper kullanıcı pasifleştirilemez.")
    if user.is_active == active:
        return user
    user.is_active = active
    user.save(update_fields=["is_active"])
    log_event(
        actor=actor, target=user,
        action=AuditLog.Action.USER_ACTIVATED if active else AuditLog.Action.USER_DEACTIVATED,
    )
    return user


@transaction.atomic
def update_own_profile(*, actor, form):
    if not getattr(actor, "is_authenticated", False) or not actor.is_active:
        raise PermissionDenied("Giriş yapmanız gerekiyor.")
    if form.instance.pk != actor.pk:
        raise PermissionDenied("Başka kullanıcının profili değiştirilemez.")
    if not form.is_valid():
        raise ValidationError("Profil formu geçerli değil.")
    user = User.objects.select_for_update().get(pk=actor.pk)
    if not user.is_active:
        raise PermissionDenied("Hesabınız artık aktif değil.")
    fields = ("first_name", "last_name", "email")
    previous = {key: getattr(user, key) for key in fields}
    for key in fields:
        setattr(user, key, form.cleaned_data[key])
    user.full_clean()
    changed = sorted(key for key in fields if previous[key] != getattr(user, key))
    if changed:
        user.save(update_fields=fields)
        log_event(
            actor=actor, target=actor, action=AuditLog.Action.PROFILE_UPDATED,
            metadata={"fields": changed},
        )
    return user
