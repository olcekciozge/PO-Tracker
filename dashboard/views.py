import io
import tempfile
from pathlib import Path
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import NON_FIELD_ERRORS, PermissionDenied
from django.core.management import CommandError, call_command
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from accounts.permissions import is_platform_admin
from accounts.selectors import audit_entries_for, role_totals_for
from accounts.views import AccountLoginView
from courses.models import Course
from grades.reports import department_po_report
from outcomes.models import ProgramOutcome

from .forms import AccountImportForm, AssignTeacherForm, CourseForm, RoleLoginForm
from .selectors import instructor_courses, instructor_po_coverage, student_grades, student_po_profile

User = get_user_model()

# Adres parçası: (bu sayfadan girebilen roller, sayfa başlığı, hata mesajındaki ad)
# Akademisyen girişi ortak; giriş sonrası herkes kendi rolünün sayfasına gider.
LOGIN_ROLES = {
    "ogrenci": ((User.Role.STUDENT,), "Öğrenci girişi", "öğrenciler"),
    "akademisyen": (
        (User.Role.INSTRUCTOR, User.Role.HEAD, User.Role.ADMIN),
        "Akademisyen girişi",
        "akademisyenler ve yöneticiler",
    ),
}

class RoleLoginView(AccountLoginView):
    """Her rolün kendi giriş adresi var (/giris/ogrenci/ ...). Kullanıcı yalnızca kendi rolünün sayfasından girer."""

    next_page = "dashboard:landing"

    def dispatch(self, request, *args, **kwargs):
        if kwargs.get("role") not in LOGIN_ROLES:
            raise Http404
        self.roles, self.title, self.plural = LOGIN_ROLES[kwargs["role"]]
        return super().dispatch(request, *args, **kwargs)

    def get_form_class(self):
        return type("RoleLoginForm", (RoleLoginForm,), {"allowed_roles": self.roles, "role_label": self.plural})

    def form_invalid(self, form):
        if form.has_error(NON_FIELD_ERRORS, "wrong_role"):
            # Parola doğru ama rol yanlış: "parola hatalı" demeden doğru sekmeye yönlendir.
            messages.error(self.request, form.non_field_errors()[0])
            return LoginView.form_invalid(self, form)
        return super().form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["login_role"] = self.kwargs["role"]
        context["login_title"] = self.title
        return context


def landing(request):
    """Herkese açık ana sayfa. Giriş yapmış kullanıcı kendi sayfasına gider."""
    if request.user.is_authenticated:
        if request.user.is_student:
            return redirect("dashboard:student_home")
        if request.user.is_department_head:
            return redirect("dashboard:head_home")
        if request.user.is_instructor:
            return redirect("dashboard:instructor_home")
        if is_platform_admin(request.user):
            return redirect("dashboard:admin_home")
        return redirect("accounts:home")
    return render(request, "dashboard/landing.html")


# ---------------------------------------------------------------
# Herkese açık tanıtım sayfaları
# ---------------------------------------------------------------
def how_it_works(request):
    return render(request, "public/how_it_works.html")


def roles(request):
    return render(request, "public/roles.html")


def program_outcomes(request):
    # Count ile gruplanan sorguda modelin sıralaması uygulanmaz, o yüzden açıkça sıralıyoruz.
    outcomes = ProgramOutcome.objects.annotate(
        course_count=Count("lo_links__lo__course", distinct=True)
    ).order_by(*ProgramOutcome._meta.ordering)
    return render(request, "public/program_outcomes.html", {"outcomes": outcomes})


def about(request):
    return render(request, "public/about.html")


# ---------------------------------------------------------------
# Öğrenci
# ---------------------------------------------------------------
@login_required
def student_home(request):
    """Öğrencinin giriş sonrası karşılama sayfası: sayfalarına giden üç büyük kart."""
    if not request.user.is_student:
        raise PermissionDenied

    profile = student_po_profile(request.user)
    return render(request, "student/home.html", {
        "po_total": len(profile["pos"]),
        "with_data_count": sum(1 for item in profile["pos"] if item["score"] is not None),
        "course_count": len(profile["courses"]),
        "graded": sum(row["graded"] for row in profile["courses"]),
        "terms": profile["terms"],
    })

@login_required
def student_profile(request):
    if not request.user.is_student:
        raise PermissionDenied

    term = request.GET.get("term") or None
    profile = student_po_profile(request.user, term=term)
    pos = profile["pos"]
    with_data = [item for item in pos if item["score"] is not None]
    best = max(with_data, key=lambda item: item["score"]) if with_data else None

    # Seçili PO: adresteki ?po=, yoksa en yüksek skorlu PO
    selected = next((item for item in pos if item["po"].code == request.GET.get("po")), None)
    if selected is None:
        selected = best or (pos[0] if pos else None)

    for item in pos:
        item["selected"] = item is selected
        item["height"] = round(item["score"]) if item["score"] is not None else 0

    formula = ""
    if selected:
        rows = [row for row in selected["breakdown"] if row["score"] is not None]
        if rows:
            parts = " + ".join(f"{row['score']:.1f}".replace(".", ",") + f"×{row['weight']}" for row in rows)
            formula = f"({parts}) ÷ {sum(row['weight'] for row in rows)}"

    return render(request, "student/profile.html", {
        **profile,
        "term": term,
        "best": best,
        "selected": selected,
        "formula": formula,
        "with_data_count": len(with_data),
    })
@login_required
def student_grades_page(request):
    """Öğrencinin ders ders notları, derse katkıları ve LO skorları."""
    if not request.user.is_student:
        raise PermissionDenied
    return render(request, "student/grades.html", {"courses": student_grades(request.user)})

# ---------------------------------------------------------------
# Öğretim üyesi
# ---------------------------------------------------------------
@login_required
def instructor_home(request):
    """Öğretim üyesinin giriş sonrası karşılama sayfası: sayfalarına giden üç büyük kart."""
    if not request.user.is_instructor:
        raise PermissionDenied

    cards = instructor_courses(request.user)
    covered_pos = (
        ProgramOutcome.objects.filter(lo_links__lo__course__instructor=request.user).distinct().count()
    )
    return render(request, "instructor/home.html", {
        "course_count": len(cards),
        "student_total": sum(card["course"].student_count for card in cards),
        "setup_missing": sum(1 for card in cards if not card["setup_ok"]),
        "covered_pos": covered_pos,
        "po_total": ProgramOutcome.objects.count(),
    })

@login_required
def instructor_course_list(request):
    if not request.user.is_instructor:
        raise PermissionDenied

    cards = instructor_courses(request.user)
    return render(request, "instructor/course_list.html", {
        "cards": cards,
        "student_total": sum(card["course"].student_count for card in cards),
        "incomplete_count": sum(1 for card in cards if not card["setup_ok"]),
    })

@login_required
def instructor_outcomes(request):
    """Öğretim üyesi: derslerinin hangi program çıktılarına hangi LO'larla katkı verdiği."""
    if not request.user.is_instructor:
        raise PermissionDenied

    rows = instructor_po_coverage(request.user)
    covered = sum(1 for row in rows if row["links"])
    return render(request, "instructor/outcomes.html", {
        "rows": rows,
        "covered": covered,
        "uncovered": len(rows) - covered,
        "link_total": sum(len(row["links"]) for row in rows),
    })

# ---------------------------------------------------------------
# Bölüm başkanı
# ---------------------------------------------------------------
@login_required
def head_home(request):
    """Bölüm başkanının giriş sonrası karşılama sayfası: sayfalarına giden beş büyük kart."""
    if not request.user.is_department_head:
        raise PermissionDenied

    report = department_po_report()
    with_data = [item for item in report["po_averages"] if item["average"] is not None]
    totals = role_totals_for(request.user)
    return render(request, "head/home.html", {
        "po_count": len(report["pos"]),
        "course_count": len(report["courses"]),
        "student_count": len(report["students"]),
        "department_average": sum(item["average"] for item in with_data) / len(with_data) if with_data else None,
        "weakest": min(with_data, key=lambda item: item["average"]) if with_data else None,
        "roster_students": totals.get(User.Role.STUDENT, 0),
        "roster_instructors": totals.get(User.Role.INSTRUCTOR, 0),
        "my_course_count": len(instructor_courses(request.user)),
    })



def heat_band(score):
    """Isı tablosundaki hücre rengi: 0 veri yok, 1 (<50) … 4 (≥85)."""
    if score is None:
        return 0
    if score < 50:
        return 1
    if score < 70:
        return 2
    if score < 85:
        return 3
    return 4


@login_required
def head_report(request):
    """Bölüm raporu: PO ortalamaları, ders × PO ve öğrenci × PO tabloları, dönem filtresi."""
    if not request.user.is_department_head:
        raise PermissionDenied

    term = request.GET.get("term") or None
    report = department_po_report(term=term)

    pos = []
    for item in report["po_averages"]:
        score = item["average"]
        pos.append({"po": item["po"], "score": score, "height": round(score) if score is not None else 0})
    with_data = [item for item in pos if item["score"] is not None]

    def heat_row(scores):
        return [{"value": score, "band": heat_band(score)} for score in scores]

    return render(request, "head/report.html", {
        "term": term,
        "terms": report["terms"],
        "pos": pos,
        "course_rows": [{"course": row["course"], "cells": heat_row(row["scores"])} for row in report["courses"]],
        "student_rows": [{"student": row["student"], "cells": heat_row(row["scores"])} for row in report["students"]],
        "department_average": sum(item["score"] for item in with_data) / len(with_data) if with_data else None,
        "with_data_count": len(with_data),
        "weakest": min(with_data, key=lambda item: item["score"]) if with_data else None,
    })


# ---------------------------------------------------------------
# Yönetici
# ---------------------------------------------------------------
@login_required
def admin_home(request):
    """Yöneticinin giriş sonrası karşılama sayfası: sayfalarına giden altı büyük kart."""
    if not is_platform_admin(request.user):
        raise PermissionDenied

    totals = role_totals_for(request.user)
    return render(request, "admin_panel/home.html", {
        "user_total": sum(totals.values()),
        "student_total": totals.get(User.Role.STUDENT, 0),
        "academic_total": totals.get(User.Role.INSTRUCTOR, 0) + totals.get(User.Role.HEAD, 0),
        "audit_total": audit_entries_for(request.user, {}).count(),
        "course_total": Course.objects.count(),
    })



def read_uploaded_csv(upload):
    """Excel'den gelen CSV'yi UTF-8 metne ve ayıraca çevirir (Türkçe Excel ; ve Windows-1254 kullanabilir)."""
    raw = upload.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1254")
    first_line = text.splitlines()[0] if text else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    return text, delimiter


@login_required
def admin_import(request):
    """Yönetici: import_accounts komutunu web'den çalıştırır (önce kontrol, sonra ekleme)."""
    if not is_platform_admin(request.user):
        raise PermissionDenied

    form = AccountImportForm(request.POST or None, request.FILES or None)
    errors = []
    if request.method == "POST" and form.is_valid():
        text, delimiter = read_uploaded_csv(form.cleaned_data["file"])
        check_only = request.POST.get("mode") != "import"
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "hesaplar.csv"
            path.write_text(text, encoding="utf-8")
            try:
                call_command(
                    "import_accounts", str(path), delimiter=delimiter, dry_run=check_only,
                    update_existing=form.cleaned_data["update_existing"], stdout=out, stderr=err,
                )
            except CommandError as exc:
                errors = [line for line in err.getvalue().splitlines() if line.strip()]
                messages.error(request, str(exc))
            else:
                if check_only:
                    messages.info(request, "Kontrol tamam: " + out.getvalue().strip().removeprefix("DRY RUN: "))
                else:
                    messages.success(request, out.getvalue().strip())
                    return redirect("accounts:user_list")

    return render(request, "admin_panel/import.html", {"form": form, "errors": errors})


@login_required
def admin_courses(request):
    """Yönetici: ders açar, derse öğretim üyesi ya da bölüm başkanı atar."""
    if not is_platform_admin(request.user):
        raise PermissionDenied

    form = CourseForm(request.POST if "create_course" in request.POST else None)
    if form.is_bound and form.is_valid():
        course = form.save()
        messages.success(request, f"{course.code} ({course.term}) açıldı, {course.instructor.display_name} atandı.")
        return redirect("dashboard:admin_courses")

    if "assign_teacher" in request.POST:
        course = get_object_or_404(Course, pk=request.POST.get("course"))
        assign = AssignTeacherForm(request.POST, instance=course, prefix=f"c{course.pk}")
        if assign.is_valid():
            assign.save()
            messages.success(request, f"{course.code} dersine {course.instructor.display_name} atandı.")
        else:
            messages.error(request, "Dersi veren kişi değiştirilemedi.")
        return redirect("dashboard:admin_courses")

    courses = (
        Course.objects.select_related("instructor")
        .annotate(student_count=Count("enrollments", distinct=True))
        .order_by("-term", "code")
    )
    rows = [{"course": course, "form": AssignTeacherForm(instance=course, prefix=f"c{course.pk}")} for course in courses]
    return render(request, "admin_panel/courses.html", {"form": form, "rows": rows})