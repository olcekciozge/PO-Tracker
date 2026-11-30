from django.contrib.auth import get_user_model
from django.test import TestCase

from courses.models import Assessment, Course, Enrollment
from outcomes.models import LOPO, AssessmentLO, LearningOutcome, ProgramOutcome

from .models import Grade
from .reports import department_po_report

User = get_user_model()


class DepartmentPOReportTests(TestCase):
    """Uses the instructor's Elif example: LO1 = 86.0, LO2 = 82.9, PO1 = 85.0, PO2 = 82.9."""

    def setUp(self):
        teacher = User.objects.create_user(username="hoca", password="x", role=User.Role.INSTRUCTOR)
        self.elif_ = User.objects.create_user(username="elif", password="x", student_number="2101")
        self.can = User.objects.create_user(username="can", password="x", student_number="2102")
        course = Course.objects.create(code="CSE 311", title="Software", term="Fall 2026", instructor=teacher)
        for student in (self.elif_, self.can):
            Enrollment.objects.create(student=student, course=course)

        midterm = Assessment.objects.create(course=course, name="Midterm", weight=50)
        project = Assessment.objects.create(course=course, name="Project", weight=50)
        lo1 = LearningOutcome.objects.create(course=course, code="LO1", description="a")
        lo2 = LearningOutcome.objects.create(course=course, code="LO2", description="b")
        AssessmentLO.objects.create(assessment=midterm, lo=lo1, weight=60)
        AssessmentLO.objects.create(assessment=project, lo=lo1, weight=40)
        AssessmentLO.objects.create(assessment=midterm, lo=lo2, weight=40)
        AssessmentLO.objects.create(assessment=project, lo=lo2, weight=100)

        po1 = ProgramOutcome.objects.create(code="PO1", description="a")
        po2 = ProgramOutcome.objects.create(code="PO2", description="b")
        ProgramOutcome.objects.create(code="PO3", description="no links")
        LOPO.objects.create(lo=lo1, po=po1, weight=2)
        LOPO.objects.create(lo=lo2, po=po1, weight=1)
        LOPO.objects.create(lo=lo2, po=po2, weight=1)

        Grade.objects.create(student=self.elif_, assessment=midterm, score=90)
        Grade.objects.create(student=self.elif_, assessment=project, score=80)
        Grade.objects.create(student=self.can, assessment=midterm, score=70)

    def test_elif_profile_matches_hand_calculation(self):
        elif_row = department_po_report()["students"][0]
        self.assertEqual(elif_row["student"], self.elif_)
        po1, po2, po3 = elif_row["scores"]
        self.assertAlmostEqual(po1, 85.0, places=1)
        self.assertAlmostEqual(po2, 82.9, places=1)
        self.assertIsNone(po3)

    def test_department_average_uses_students_with_data(self):
        # Can has no project grade, so all his LOs come from the midterm: 70 everywhere.
        averages = [row["average"] for row in department_po_report()["po_averages"]]
        self.assertAlmostEqual(averages[0], (84.95 + 70) / 2, places=1)
        self.assertIsNone(averages[2])

    def test_term_filter_leaves_other_terms_out(self):
        teacher = User.objects.get(username="hoca")
        spring = Course.objects.create(code="CSE 321", title="Data", term="Spring 2027", instructor=teacher)
        other = User.objects.create_user(username="ali", password="x", student_number="2103")
        Enrollment.objects.create(student=other, course=spring)

        report = department_po_report(term="Fall 2026")
        self.assertEqual([row["course"].code for row in report["courses"]], ["CSE 311"])
        self.assertNotIn(other, [row["student"] for row in report["students"]])
        self.assertEqual(report["terms"], ["Fall 2026", "Spring 2027"])

    def test_query_count_does_not_grow_with_students(self):
        with self.assertNumQueries(7):
            department_po_report()