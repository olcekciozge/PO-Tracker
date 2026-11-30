from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from grades.models import Grade

from .csv_files import read_csv_rows
from .models import Assessment, Course, Enrollment

User = get_user_model()


class CourseSetupTests(TestCase):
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
        self.midterm = Assessment.objects.create(course=self.course, name="Midterm", weight=40)
        self.url = reverse("courses:setup", args=[self.course.id])

    def assessment_data(self, **extra):
        data = {
            "assessments-TOTAL_FORMS": "2",
            "assessments-INITIAL_FORMS": "1",
            "assessments-MIN_NUM_FORMS": "0",
            "assessments-MAX_NUM_FORMS": "1000",
            "assessments-0-id": str(self.midterm.id),
            "assessments-0-name": "Midterm",
            "assessments-0-weight": "40",
            "save_assessments": "1",
        }
        data.update(extra)
        return data

    def test_other_instructor_gets_404(self):
        other = User.objects.create_user(
            username="baska", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_student_gets_403(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_instructor_adds_assessment(self):
        self.client.force_login(self.teacher)
        data = self.assessment_data(**{"assessments-1-name": "Final", "assessments-1-weight": "60"})
        response = self.client.post(self.url, data)
        self.assertRedirects(response, self.url)
        self.assertEqual(self.course.assessments.count(), 2)

    def test_assessment_with_grades_is_not_deleted(self):
        Grade.objects.create(student=self.student, assessment=self.midterm, score=90)
        self.client.force_login(self.teacher)
        response = self.client.post(self.url, self.assessment_data(**{"assessments-0-DELETE": "on"}))
        self.assertContains(response, "Notu girilmiş bir değerlendirme silinemez.")
        self.assertTrue(Assessment.objects.filter(id=self.midterm.id).exists())

    def test_class_list_upload_enrolls_known_students(self):
        self.client.force_login(self.teacher)
        file = SimpleUploadedFile("list.csv", "student_number\n2101\n9999\n".encode("utf-8"))
        response = self.client.post(self.url, {"upload_class_list": "1", "file": file}, follow=True)
        self.assertTrue(Enrollment.objects.filter(course=self.course, student=self.student).exists())
        self.assertContains(response, "9999")

    def test_csv_reader_handles_excel_turkish_files(self):
        file = SimpleUploadedFile("list.csv", "Öğrenci No;Ad\n2101;Elif\n".encode("cp1254"))
        self.assertEqual(read_csv_rows(file), [["Öğrenci No", "Ad"], ["2101", "Elif"]])