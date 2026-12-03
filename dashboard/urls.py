from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.landing, name="landing"),

    # Rol sekmeli giriş: her rolün ayrı adresi var
    path("giris/", views.RoleLoginView.as_view(), {"role": "ogrenci"}, name="login"),
    path("giris/<slug:role>/", views.RoleLoginView.as_view(), name="login_role"),

    # Herkese açık tanıtım sayfaları
    path("nasil-calisir/", views.how_it_works, name="how_it_works"),
    path("roller/", views.roles, name="roles"),
    path("program-ciktilari/", views.program_outcomes, name="program_outcomes"),
    path("hakkinda/", views.about, name="about"),

    # Giriş gerektiren sayfalar
    path("ogrenci/", views.student_home, name="student_home"),
    path("ogrenci/profil/", views.student_profile, name="student_profile"),
    path("ogrenci/notlarim/", views.student_grades_page, name="student_grades"),
    path("ogretim/", views.instructor_home, name="instructor_home"),
    path("ogretim/derslerim/", views.instructor_course_list, name="instructor_courses"),
    path("ogretim/program-ciktilari/", views.instructor_outcomes, name="instructor_outcomes"),

    path("bolum/", views.head_home, name="head_home"),
    path("bolum/rapor/", views.head_report, name="head_report"),
    path("yonetim/", views.admin_home, name="admin_home"),
    path("yonetim/hesap-ice-aktar/", views.admin_import, name="admin_import"),
    path("yonetim/dersler/", views.admin_courses, name="admin_courses"),
]