"""Controlled forms: profile users cannot submit hidden role or staff fields."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import AuditLog, User
from .selectors import USER_SORT_OPTIONS
from .permissions import can_assign_role


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Kullanıcı adı",
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        label="Parola",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class IdentityValidationMixin:
    """Both the create and update forms require consistent identity fields."""

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if email:
            existing = User.objects.filter(email__iexact=email)
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise ValidationError("Bu e-posta adresi başka bir kullanıcı tarafından kullanılıyor.")
        return email

    def clean_student_number(self):
        return (self.cleaned_data.get("student_number") or "").strip() or None

    def clean_department_code(self):
        return (self.cleaned_data.get("department_code") or "").strip().upper()

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        number = cleaned.get("student_number")
        department = cleaned.get("department_code")
        if role and role != User.Role.STUDENT and number:
            self.add_error("student_number", "Yalnızca öğrencilerin öğrenci numarası olabilir.")
        if role == User.Role.HEAD and not department:
            self.add_error("department_code", "Bölüm başkanına bir bölüm kodu atayın.")
        return cleaned


class AccountCreateForm(IdentityValidationMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            "username", "first_name", "last_name", "email",
            "role", "student_number", "department_code",
        )
        labels = {
            "username": "Kullanıcı adı", "first_name": "Ad", "last_name": "Soyad",
            "email": "E-posta", "role": "Sistem rolü",
        }

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        if not getattr(actor, "is_superuser", False):
            self.fields["role"].choices = [
                item for item in User.Role.choices if item[0] != User.Role.ADMIN
            ]
        self.fields["username"].widget.attrs["autocomplete"] = "off"
        self.fields["email"].widget.attrs["autocomplete"] = "off"

    def clean_username(self):
        username = super().clean_username()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("Bu kullanıcı adı zaten kullanılıyor.")
        return username

    def clean_role(self):
        role = self.cleaned_data["role"]
        if not can_assign_role(self.actor, role):
            raise ValidationError("Bu rolü atamaya yetkiniz bulunmuyor.")
        return role


class AccountUpdateForm(IdentityValidationMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "first_name", "last_name", "email", "role",
            "student_number", "department_code",
        )
        labels = {"first_name": "Ad", "last_name": "Soyad", "email": "E-posta"}

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        if not getattr(actor, "is_superuser", False):
            self.fields["role"].choices = [
                item for item in User.Role.choices if item[0] != User.Role.ADMIN
            ]

    def clean_role(self):
        role = self.cleaned_data["role"]
        if not can_assign_role(self.actor, role):
            raise ValidationError("Bu rolü atamaya yetkiniz bulunmuyor.")
        if self.instance.is_superuser and role != User.Role.ADMIN:
            raise ValidationError("Süper kullanıcının rolü değiştirilemez.")
        return role


class ProfileForm(IdentityValidationMixin, forms.ModelForm):
    """Whitelist personal fields only. No role/department/student-number edits."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        labels = {"first_name": "Ad", "last_name": "Soyad", "email": "E-posta"}


class UserSearchForm(forms.Form):
    q = forms.CharField(required=False, max_length=100, label="Ara")
    role = forms.ChoiceField(
        required=False, choices=[("", "Tüm roller"), *User.Role.choices], label="Rol"
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", "Tüm durumlar"), ("active", "Aktif"), ("inactive", "Pasif")],
        label="Durum",
    )
    department = forms.CharField(required=False, max_length=30, label="Bölüm kodu")
    sort = forms.ChoiceField(
        required=False, label="Sıralama", initial="username",
        choices=[(value, label) for value, (label, _) in USER_SORT_OPTIONS.items()],
    )

    def clean_department(self):
        return self.cleaned_data["department"].strip().upper()


class AuditSearchForm(forms.Form):
    target_id = forms.IntegerField(
        required=False, min_value=1, max_value=9223372036854775807,
        widget=forms.HiddenInput, label="Seçili hesap",
    )
    action = forms.ChoiceField(
        required=False, choices=[("", "Tüm işlemler"), *AuditLog.Action.choices],
        label="İşlem türü",
    )
    actor = forms.CharField(required=False, max_length=150, label="İşlemi yapan kullanıcı")
    target = forms.CharField(required=False, max_length=150, label="İlgili kullanıcı")
    start_date = forms.DateField(
        required=False, label="Başlangıç tarihi", input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    end_date = forms.DateField(
        required=False, label="Bitiş tarihi", input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and start > end:
            raise ValidationError("Başlangıç tarihi bitiş tarihinden sonra olamaz.")
        return cleaned
