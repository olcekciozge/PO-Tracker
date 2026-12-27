from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from courses.matrix import save_cells
from courses.models import Assessment, Course, Enrollment

from .models import Grade
from .services import import_grades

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

    def test_upload_updates_an_existing_grade(self):
        Grade.objects.create(student=self.student, assessment=self.midterm, score=50)
        self.upload("student_number;Midterm\n2101;95\n")
        self.assertEqual(Grade.objects.count(), 1)
        self.assertEqual(Grade.objects.get(assessment=self.midterm).score, Decimal("95.00"))

    def test_upload_with_the_same_student_twice_keeps_the_last_row(self):
        self.upload("student_number;Midterm\n2101;60\n2101;70\n")
        self.assertEqual(Grade.objects.get(assessment=self.midterm).score, Decimal("70.00"))

    def test_upload_query_count_does_not_grow_with_the_file(self):
        def queries_for(students):
            rows = [["student_number", "Midterm", "Final"]]
            rows += [[student.student_number, "70", "80"] for student in students]
            with CaptureQueriesContext(connection) as queries:
                saved, errors, ignored = import_grades(self.course, rows)
            self.assertEqual(errors, [])
            self.assertEqual(saved, 2 * len(students))
            return len(queries)

        more = []
        for number in range(40):
            student = User.objects.create_user(username=f"ogrenci{number}", student_number=f"3{number:03d}")
            Enrollment.objects.create(student=student, course=self.course)
            more.append(student)

        self.assertEqual(queries_for([self.student]), queries_for([self.student] + more))


    def test_table_updates_a_changed_grade(self):
        Grade.objects.create(student=self.student, assessment=self.midterm, score=90)
        self.client.post(self.url, {
            f"grades-cell_{self.student.id}_{self.midterm.id}": "95",
            f"grades-cell_{self.student.id}_{self.final.id}": "",
            "save_grades": "1",
        })
        self.assertEqual(Grade.objects.count(), 1)
        self.assertEqual(Grade.objects.get(assessment=self.midterm).score, Decimal("95.00"))


    def test_saving_the_table_keeps_grades_the_page_did_not_show(self):
        newcomer = User.objects.create_user(username="yeni", student_number="2102")
        Enrollment.objects.create(student=newcomer, course=self.course)
        Grade.objects.create(student=newcomer, assessment=self.midterm, score=88)
        self.client.post(self.url, {
            f"grades-cell_{self.student.id}_{self.midterm.id}": "70",
            f"grades-cell_{self.student.id}_{self.final.id}": "",
            "save_grades": "1",
        })
        self.assertTrue(Grade.objects.filter(student=newcomer, score=88).exists())
        self.assertEqual(Grade.objects.get(student=self.student).score, Decimal("70.00"))

    def test_upload_of_an_excel_file_is_rejected_with_a_hint(self):
        file = SimpleUploadedFile("notlar.xlsx", b"PK\x03\x04 not really a zip")
        response = self.client.post(self.url, {"upload_grades": "1", "file": file})
        self.assertContains(response, "Bu bir Excel dosyası")
        self.assertFalse(Grade.objects.exists())

    def test_table_query_count_does_not_grow_with_the_table(self):
        def queries_for(students, score):
            grades = Grade.objects.filter(assessment__course=self.course)
            values = {
                (student.id, assessment.id): Decimal(score)
                for student in students
                for assessment in (self.midterm, self.final)
            }
            with CaptureQueriesContext(connection) as queries:
                save_cells(grades, "student", "assessment", "score", values)
            return len(queries)

        more = []
        for number in range(40):
            student = User.objects.create_user(username=f"ogrenci{number}", student_number=f"3{number:03d}")
            Enrollment.objects.create(student=student, course=self.course)
            more.append(student)

        creating_few = queries_for([self.student], "70")
        creating_many = queries_for([self.student] + more, "70")
        updating_many = queries_for([self.student] + more, "80")
        self.assertEqual(creating_few, creating_many)
        self.assertEqual(creating_few, updating_many)
        self.assertEqual(Grade.objects.filter(score=Decimal("80")).count(), 82)