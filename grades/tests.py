from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from courses.models import Assessment, Course, Enrollment

from .models import Grade

User = get_user_model()


class GradeEntryTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="hoca", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        self.student = User.objects.create_user(
            username="elif", password="test-pass-123", student_number="2101"
        )
        self.course = Course.objects.create(
            code="CSE 311", title="Software Development", term="Fall 2026", instructor=self.teacher
        )
        Enrollment.objects.create(student=self.student, course=self.course)
        self.midterm = Assessment.objects.create(course=self.course, name="Midterm", weight=40)
        self.final = Assessment.objects.create(course=self.course, name="Final", weight=60)
        self.url = reverse("grades:entry", args=[self.course.id])
        self.client.force_login(self.teacher)

    def upload(self, text):
        file = SimpleUploadedFile("notlar.csv", text.encode("utf-8"))
        return self.client.post(self.url, {"upload_grades": "1", "file": file}, follow=True)

    def test_other_instructor_gets_404(self):
        other = User.objects.create_user(
            username="baska", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_table_saves_and_clears_grades(self):
        Grade.objects.create(student=self.student, assessment=self.midterm, score=90)
        response = self.client.post(self.url, {
            f"grades-cell_{self.student.id}_{self.midterm.id}": "",
            f"grades-cell_{self.student.id}_{self.final.id}": "75.5",
            "save_grades": "1",
        })
        self.assertRedirects(response, self.url)
        self.assertFalse(Grade.objects.filter(assessment=self.midterm).exists())
        self.assertEqual(Grade.objects.get(assessment=self.final).score, Decimal("75.50"))

    def test_template_has_students_and_current_grades(self):
        Grade.objects.create(student=self.student, assessment=self.midterm, score=Decimal("85.5"))
        response = self.client.get(reverse("grades:template", args=[self.course.id]))
        lines = response.content.decode("utf-8-sig").splitlines()
        self.assertEqual(lines[0], "student_number;name;Final;Midterm")
        self.assertEqual(lines[1], "2101;elif;;85,5")

    def test_upload_saves_grades(self):
        self.upload("student_number;name;Midterm\n2101;Elif;88,5\n")
        self.assertEqual(Grade.objects.get(assessment=self.midterm).score, Decimal("88.50"))

    def test_upload_with_one_bad_cell_saves_nothing(self):
        response = self.upload("student_number;Midterm;Final\n2101;70;150\n")
        self.assertContains(response, "Hiçbir not kaydedilmedi.")
        self.assertFalse(Grade.objects.exists())