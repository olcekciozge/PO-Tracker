from django import forms
from django.core.exceptions import ValidationError
from accounts.forms import LoginForm
from accounts.models import User
from courses.models import Course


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



def teacher_choices():
    """Derse atanabilecek aktif öğretim üyeleri ve bölüm başkanları."""
    return User.objects.filter(
        role__in=(User.Role.INSTRUCTOR, User.Role.HEAD), is_active=True,
    ).order_by("first_name", "last_name", "username")


class TeacherChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, user):
        role = " · Bölüm Başkanı" if user.role == User.Role.HEAD else ""
        return f"{user.display_name} (@{user.username}){role}"


class CourseForm(forms.ModelForm):
    """Yönetici: yeni ders açar ve dersi verecek kişiyi atar."""

    instructor = TeacherChoiceField(queryset=User.objects.none(), label="Dersi veren", empty_label="Seçin")

    class Meta:
        model = Course
        fields = ("code", "title", "term", "instructor")
        labels = {"code": "Ders kodu", "title": "Ders adı", "term": "Dönem"}
        widgets = {
            "code": forms.TextInput(attrs={"placeholder": "CSE 321"}),
            "title": forms.TextInput(attrs={"placeholder": "Data Systems"}),
            "term": forms.TextInput(attrs={"placeholder": "Güz 2026"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["instructor"].queryset = teacher_choices()


class AssignTeacherForm(forms.ModelForm):
    """Yönetici: var olan dersin hocasını değiştirir."""

    instructor = TeacherChoiceField(queryset=User.objects.none(), label="Dersi veren")

    class Meta:
        model = Course
        fields = ("instructor",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["instructor"].queryset = teacher_choices()