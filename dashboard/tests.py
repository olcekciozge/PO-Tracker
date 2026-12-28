from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from courses.models import Course

from .selectors import instructor_courses, student_po_profile

User = get_user_model()


class LandingPageTests(TestCase):
    def test_landing_page_is_public(self):
        response = self.client.get(reverse("dashboard:landing"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/landing.html")
        self.assertContains(response, "PO Tracker")
        self.assertContains(response, reverse("dashboard:login"))

    def test_signed_in_student_is_sent_to_profile(self):
        user = User.objects.create_user(username="ogrenci", password="test-pass-123")
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:student_home"), fetch_redirect_response=False)

    def test_signed_in_instructor_is_sent_to_courses(self):
        user = User.objects.create_user(username="hoca", password="test-pass-123", role=User.Role.INSTRUCTOR)
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:instructor_home"), fetch_redirect_response=False)

    def test_signed_in_head_is_sent_to_home(self):
        user = User.objects.create_user(
            username="baskan", password="test-pass-123", role=User.Role.HEAD, department_code="CSE"
        )
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:head_home"), fetch_redirect_response=False)


class StudentProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_scores_match_the_worked_example(self):
        profile = student_po_profile(User.objects.get(username="elif"))
        scores = {item["po"].code: item["score"] for item in profile["pos"]}
        self.assertAlmostEqual(scores["PO1"], 85.0, places=1)
        self.assertAlmostEqual(scores["PO2"], 82.9, places=1)
        self.assertIsNone(scores["PO3"])

    def test_student_sees_their_profile(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:student_profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "85,0")
        self.assertContains(response, "82,9")

    def test_other_roles_cannot_open_student_profile(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:student_profile"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_sent_to_login(self):
        response = self.client.get(reverse("dashboard:student_profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_chart_shows_po_descriptions(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:student_profile"))
        self.assertContains(response, "data-po-chart")
        self.assertContains(response, "data-po-desc=")


class InstructorCoursesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_course_card_counts_and_checklist(self):
        cards = instructor_courses(User.objects.get(username="demo.hoca"))
        self.assertEqual(len(cards), 1)
        card = cards[0]
        self.assertEqual(card["course"].student_count, 2)
        self.assertEqual(card["course"].assessment_count, 4)
        self.assertEqual(card["course"].lo_count, 4)
        self.assertEqual((card["graded"], card["expected"]), (4, 8))
        # Demo dersinde ağırlıklar %100 ve LO'lar tanımlı, ama bağlantılar eksik
        self.assertEqual([check["ok"] for check in card["checks"]], [True, True, False, False])
        self.assertFalse(card["setup_ok"])

    def test_instructor_sees_their_courses(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:instructor_courses"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CSE 311")
        self.assertContains(response, "Kurulum eksik")

    def test_course_card_links_to_setup_page(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:instructor_courses"))
        course = Course.objects.get(code="CSE 311")
        self.assertContains(response, reverse("courses:setup", args=[course.id]))

    def test_students_cannot_open_instructor_courses(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:instructor_courses"))
        self.assertEqual(response.status_code, 403)

class PublicPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_public_pages_open_without_login(self):
        for name in ["how_it_works", "roles", "program_outcomes", "about"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(f"dashboard:{name}"))
                self.assertEqual(response.status_code, 200)

    def test_program_outcomes_page_lists_outcomes_from_database(self):
        response = self.client.get(reverse("dashboard:program_outcomes"))
        self.assertContains(response, "PO1")
        self.assertContains(response, "Matematik, fen ve mühendislik bilgisi")

    def test_how_it_works_shows_the_worked_example(self):
        response = self.client.get(reverse("dashboard:how_it_works"))
        self.assertContains(response, "85,0")



class RoleLoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def login(self, role, username):
        return self.client.post(
            reverse("dashboard:login_role", args=[role]),
            {"username": username, "password": "demo-pass-2026"},
        )

    def test_every_role_has_its_own_login_page(self):
        for role in ["ogrenci", "akademisyen"]:
            response = self.client.get(reverse("dashboard:login_role", args=[role]))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'class="po-role-tab is-active"')

    def test_login_button_opens_student_tab(self):
        response = self.client.get(reverse("dashboard:login"))
        self.assertContains(response, "Öğrenci girişi")

    def test_unknown_role_is_404(self):
        response = self.client.get("/giris/misafir/")
        self.assertEqual(response.status_code, 404)

    def test_student_logs_in_from_student_tab(self):
        response = self.login("ogrenci", "elif")
        self.assertRedirects(response, reverse("dashboard:landing"), target_status_code=302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_instructor_cannot_log_in_from_student_tab(self):
        response = self.login("ogrenci", "demo.hoca")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "öğrenciler içindir")

    def test_instructor_logs_in_from_instructor_tab(self):
        response = self.login("akademisyen", "demo.hoca")
        self.assertRedirects(response, reverse("dashboard:landing"), target_status_code=302)


class AcademicLoginTests(TestCase):
    """Akademisyen sekmesi öğretim üyesi, bölüm başkanı ve yöneticiye ortak; öğrenciye kapalı."""

    def login(self, role, username):
        return self.client.post(
            reverse("dashboard:login_role", args=[role]),
            {"username": username, "password": "test-pass-123"},
        )

    def test_head_and_admin_log_in_from_academic_tab(self):
        User.objects.create_user(
            username="baskan", password="test-pass-123", role=User.Role.HEAD, department_code="CSE"
        )
        User.objects.create_user(username="yonetici", password="test-pass-123", role=User.Role.ADMIN)
        for username in ["baskan", "yonetici"]:
            self.client.logout()
            response = self.login("akademisyen", username)
            self.assertRedirects(response, reverse("dashboard:landing"), fetch_redirect_response=False)
            self.assertIn("_auth_user_id", self.client.session)

    def test_student_cannot_log_in_from_academic_tab(self):
        User.objects.create_user(username="ogrenci", password="test-pass-123")
        response = self.login("akademisyen", "ogrenci")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "akademisyenler ve yöneticiler içindir")

    def test_old_role_addresses_are_gone(self):
        for role in ["ogretim", "bolum", "yonetici"]:
            response = self.client.get(f"/giris/{role}/")
            self.assertEqual(response.status_code, 404)

class ProgramOutcomeOrderTests(TestCase):
    def test_po_codes_are_in_number_order(self):
        from outcomes.models import ProgramOutcome

        for code in ["PO10", "PO2", "PO1", "PO11"]:
            ProgramOutcome.objects.create(code=code, description=code)
        codes = list(ProgramOutcome.objects.values_list("code", flat=True))
        self.assertEqual(codes, ["PO1", "PO2", "PO10", "PO11"])

        response = self.client.get(reverse("dashboard:program_outcomes"))
        page_codes = [outcome.code for outcome in response.context["outcomes"]]
        self.assertEqual(page_codes, ["PO1", "PO2", "PO10", "PO11"])



class StudentHomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_student_sees_welcome_cards(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:student_home"))
        self.assertContains(response, "Merhaba, Elif")
        self.assertContains(response, reverse("dashboard:student_profile"))
        self.assertContains(response, reverse("accounts:profile"))
        self.assertEqual(response.context["with_data_count"], 2)

    def test_logo_leads_student_to_welcome_page(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:student_home"))

    def test_instructor_cannot_open_student_welcome(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:student_home"))
        self.assertEqual(response.status_code, 403)



class StudentGradesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_student_sees_grades_and_lo_scores(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:student_grades"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ara Sınav I")
        course = response.context["courses"][0]
        scores = {item["assessment"].name: item["score"] for item in course["assessments"]}
        self.assertEqual(scores["Ara Sınav I"], 90.0)
        self.assertIsNone(scores["Ara Sınav II"])
        self.assertAlmostEqual(course["average"], 83.8, places=1)
        lo_scores = {item["lo"].code: item["score"] for item in course["los"]}
        self.assertAlmostEqual(lo_scores["LO1"], 86.0, places=1)
        self.assertIsNone(lo_scores["LO3"])

    def test_menu_links_to_grades(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:student_profile"))
        self.assertContains(response, reverse("dashboard:student_grades"))

    def test_instructor_cannot_open_student_grades(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:student_grades"))
        self.assertEqual(response.status_code, 403)


class FallbackLoginTests(TestCase):
    """Giriş gerektiren bir sayfadan /accounts/login/'e düşen öğrenci de yeni karşılama sayfasına gider."""

    def test_old_login_page_posts_to_student_tab(self):
        response = self.client.get(reverse("accounts:login") + "?next=/ogrenci/")
        self.assertContains(response, f'action="{reverse("dashboard:login")}?next=/ogrenci/"')

    def test_student_from_old_login_page_lands_on_welcome(self):
        User.objects.create_user(username="ogrenci", password="test-pass-123")
        response = self.client.post(reverse("dashboard:login"), {"username": "ogrenci", "password": "test-pass-123"}, follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse("dashboard:student_home"))

class InstructorHomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_instructor_sees_welcome_cards(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:instructor_home"))
        self.assertContains(response, "Merhaba,")
        self.assertContains(response, reverse("dashboard:instructor_courses"))
        self.assertContains(response, reverse("accounts:profile"))
        self.assertEqual(response.context["course_count"], 1)
        self.assertEqual(response.context["covered_pos"], 2)

    def test_logo_leads_instructor_to_welcome_page(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:instructor_home"))

    def test_student_cannot_open_instructor_welcome(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:instructor_home"))
        self.assertEqual(response.status_code, 403)



class InstructorOutcomesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_instructor_sees_po_coverage(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:instructor_outcomes"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["covered"], 2)
        rows = {row["po"].code: row for row in response.context["rows"]}
        self.assertEqual([link.lo.code for link in rows["PO1"]["links"]], ["LO1", "LO2"])
        self.assertEqual(rows["PO3"]["links"], [])
        self.assertIsNone(rows["PO3"]["average"])
        self.assertIsNotNone(rows["PO1"]["average"])

    def test_menu_links_to_outcomes(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:instructor_courses"))
        self.assertContains(response, reverse("dashboard:instructor_outcomes"))

    def test_student_cannot_open_instructor_outcomes(self):
        self.client.force_login(User.objects.get(username="elif"))
        response = self.client.get(reverse("dashboard:instructor_outcomes"))
        self.assertEqual(response.status_code, 403)



class HeadHomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_head_sees_welcome_cards(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        response = self.client.get(reverse("dashboard:head_home"))
        self.assertContains(response, "Merhaba, Demo")
        self.assertContains(response, reverse("outcomes:po_list"))
        self.assertContains(response, reverse("accounts:user_list"))
        self.assertEqual(response.context["student_count"], 2)
        self.assertEqual(response.context["roster_students"], 2)

    def test_logo_leads_head_to_welcome_page(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:head_home"))

    def test_instructor_cannot_open_head_welcome(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:head_home"))
        self.assertEqual(response.status_code, 403)

    def test_demo_admin_is_platform_admin(self):
        admin = User.objects.get(username="demo.yonetici")
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_staff)



class HeadReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_head_sees_department_report(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        response = self.client.get(reverse("dashboard:head_report"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["student_rows"]), 2)
        self.assertEqual(len(response.context["course_rows"]), 1)
        first_course = response.context["course_rows"][0]
        self.assertEqual(len(first_course["cells"]), 11)
        self.assertEqual(response.context["with_data_count"], 2)
        self.assertContains(response, "2023001")

    def test_term_filter_with_no_courses_is_empty(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        response = self.client.get(reverse("dashboard:head_report"), {"term": "Bahar 2030"})
        self.assertEqual(response.context["course_rows"], [])
        self.assertIsNone(response.context["department_average"])

    def test_heat_bands(self):
        from dashboard.views import heat_band

        self.assertEqual([heat_band(x) for x in [None, 40, 60, 80, 90]], [0, 1, 2, 3, 4])

    def test_instructor_cannot_open_report(self):
        self.client.force_login(User.objects.get(username="demo.hoca"))
        response = self.client.get(reverse("dashboard:head_report"))
        self.assertEqual(response.status_code, 403)



class AdminHomeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_admin_sees_welcome_cards(self):
        self.client.force_login(User.objects.get(username="demo.yonetici"))
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertContains(response, "Merhaba, Demo")
        self.assertContains(response, reverse("accounts:user_create"))
        self.assertContains(response, reverse("accounts:audit_list"))
        self.assertEqual(response.context["student_total"], 2)

    def test_logo_leads_admin_to_welcome_page(self):
        self.client.force_login(User.objects.get(username="demo.yonetici"))
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:admin_home"))

    def test_head_cannot_open_admin_welcome(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 403)



class AdminImportTests(TestCase):
    """Yönetici sayfasından CSV ile toplu hesap ekleme."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def upload(self, content, mode="import", encoding="utf-8"):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_login(User.objects.get(username="demo.yonetici"))
        file = SimpleUploadedFile("hesaplar.csv", content.encode(encoding), content_type="text/csv")
        return self.client.post(reverse("dashboard:admin_import"), {"file": file, "mode": mode})

    def test_valid_file_creates_accounts(self):
        response = self.upload("username,role,first_name,department_code\nyeni1,student,Ayşe,CSE\nyeni2,instructor,Ali,CSE\n")
        self.assertRedirects(response, reverse("accounts:user_list"))
        self.assertEqual(User.objects.get(username="yeni1").role, User.Role.STUDENT)
        self.assertFalse(User.objects.get(username="yeni2").has_usable_password())

    def test_check_mode_writes_nothing(self):
        response = self.upload("username,role\nyeni3,student\n", mode="check")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="yeni3").exists())

    def test_one_bad_row_adds_no_accounts(self):
        response = self.upload("username,role\nyeni4,student\nyeni5,admin\n")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username__in=["yeni4", "yeni5"]).exists())
        self.assertTrue(response.context["errors"])

    def test_turkish_excel_csv_with_semicolons(self):
        self.upload("username;role;first_name\nyeni6;student;Şule\n", encoding="cp1254")
        self.assertEqual(User.objects.get(username="yeni6").first_name, "Şule")

    def test_head_cannot_import(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        response = self.client.get(reverse("dashboard:admin_import"))
        self.assertEqual(response.status_code, 403)


class HeadTeachesTests(TestCase):
    """Bölüm başkanı da ders verebilir: kendi dersini öğretim üyesi gibi yönetir."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.head = User.objects.get(username="demo.bolum")
        cls.course = Course.objects.create(code="CSE 499", title="Bitirme Projesi", term="Güz 2026", instructor=cls.head)

    def setUp(self):
        self.client.force_login(self.head)

    def test_head_still_lands_on_head_home(self):
        response = self.client.get(reverse("dashboard:landing"))
        self.assertRedirects(response, reverse("dashboard:head_home"))

    def test_head_home_links_to_my_courses(self):
        response = self.client.get(reverse("dashboard:head_home"))
        self.assertContains(response, reverse("dashboard:instructor_courses"))
        self.assertEqual(response.context["my_course_count"], 1)

    def test_head_sees_and_sets_up_own_course(self):
        self.assertContains(self.client.get(reverse("dashboard:instructor_courses")), "CSE 499")
        self.assertEqual(self.client.get(reverse("courses:setup", args=[self.course.id])).status_code, 200)

    def test_head_cannot_open_someone_elses_course(self):
        other = Course.objects.exclude(pk=self.course.pk).first()
        self.assertEqual(self.client.get(reverse("courses:setup", args=[other.id])).status_code, 404)


class AdminCoursesTests(TestCase):
    """Yönetici: ders açma ve dersi verecek kişiyi atama."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.second = User.objects.create_user(username="hoca2", password="x-pass-123", role=User.Role.INSTRUCTOR)

    def setUp(self):
        self.client.force_login(User.objects.get(username="demo.yonetici"))

    def test_admin_home_links_to_courses(self):
        self.assertContains(self.client.get(reverse("dashboard:admin_home")), reverse("dashboard:admin_courses"))

    def test_admin_opens_course(self):
        response = self.client.post(reverse("dashboard:admin_courses"), {
            "create_course": "", "code": "CSE 321", "title": "Data Systems", "term": "Güz 2026",
            "instructor": self.second.pk,
        })
        self.assertRedirects(response, reverse("dashboard:admin_courses"))
        self.assertEqual(Course.objects.get(code="CSE 321").instructor, self.second)

    def test_head_can_be_assigned(self):
        head = User.objects.get(username="demo.bolum")
        self.client.post(reverse("dashboard:admin_courses"), {
            "create_course": "", "code": "CSE 499", "title": "Bitirme", "term": "Güz 2026", "instructor": head.pk,
        })
        self.assertEqual(Course.objects.get(code="CSE 499").instructor, head)

    def test_same_code_and_term_is_rejected(self):
        existing = Course.objects.first()
        response = self.client.post(reverse("dashboard:admin_courses"), {
            "create_course": "", "code": existing.code, "title": "Tekrar", "term": existing.term,
            "instructor": self.second.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Course.objects.filter(code=existing.code, term=existing.term).count(), 1)

    def test_admin_reassigns_teacher(self):
        course = Course.objects.first()
        self.client.post(reverse("dashboard:admin_courses"), {
            "assign_teacher": "", "course": course.pk, f"c{course.pk}-instructor": self.second.pk,
        })
        course.refresh_from_db()
        self.assertEqual(course.instructor, self.second)

    def test_student_cannot_be_assigned(self):
        student = User.objects.get(username="elif")
        response = self.client.post(reverse("dashboard:admin_courses"), {
            "create_course": "", "code": "CSE 999", "title": "X", "term": "Güz 2026", "instructor": student.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Course.objects.filter(code="CSE 999").exists())

    def test_head_cannot_open_courses_page(self):
        self.client.force_login(User.objects.get(username="demo.bolum"))
        self.assertEqual(self.client.get(reverse("dashboard:admin_courses")).status_code, 403)



class SeedShowcaseTests(TestCase):
    """Sunum verisi: dolu bölüm, Elif örneği bozulmadan, tekrar çalıştırmak güvenli."""

    def test_showcase_fills_department_and_is_repeatable(self):
        from grades.models import Grade

        call_command("seed_showcase", verbosity=0)
        counts = (User.objects.count(), Course.objects.count(), Grade.objects.count())
        call_command("seed_showcase", verbosity=0)
        self.assertEqual((User.objects.count(), Course.objects.count(), Grade.objects.count()), counts)
        self.assertEqual(Course.objects.count(), 5)
        self.assertEqual(User.objects.filter(role=User.Role.STUDENT).count(), 20)
        self.assertEqual(Course.objects.get(code="CSE 499").instructor.username, "demo.bolum")

    def test_elif_example_is_unchanged(self):
        from grades.models import Grade

        call_command("seed_showcase", verbosity=0)
        elif_ = User.objects.get(username="elif")
        self.assertEqual(
            sorted((g.assessment.name, int(g.score)) for g in Grade.objects.filter(student=elif_)),
            [("Ara Sınav I", 90), ("Proje", 80)],
        )
        self.assertEqual(elif_.enrollments.count(), 1)