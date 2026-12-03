from django import forms
from django.core.exceptions import ValidationError
from accounts.forms import LoginForm


class RoleLoginForm(LoginForm):
    """Giriş formu: kullanıcı yalnızca kendi rolünün giriş sayfasından girebilir."""

    allowed_roles = ()
    role_label = ""

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if self.allowed_roles and user.role not in self.allowed_roles:
            raise ValidationError(
                f"Bu giriş sayfası {self.role_label} içindir. Lütfen üstten kendi rolünüzü seçin.",
                code="wrong_role",
            )


class AccountImportForm(forms.Form):
    """Yöneticinin Excel'den kaydettiği CSV ile toplu hesap ekleme formu."""

    file = forms.FileField(label="Hesap listesi (CSV)")
    update_existing = forms.BooleanField(required=False, label="Var olan hesapları güncelle")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > 1024 * 1024:
            raise ValidationError("Dosya 1 MB'tan büyük olamaz.")
        return file