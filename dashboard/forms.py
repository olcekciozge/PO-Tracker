from django.core.exceptions import ValidationError

from accounts.forms import LoginForm


class RoleLoginForm(LoginForm):
    """Giriş formu: kullanıcı yalnızca kendi rolünün giriş sayfasından girebilir."""

    expected_role = None
    role_label = ""

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if self.expected_role and user.role != self.expected_role:
            raise ValidationError(
                f"Bu giriş sayfası {self.role_label} içindir. Lütfen üstten kendi rolünüzü seçin.",
                code="wrong_role",
            )