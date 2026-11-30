from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from courses.models import Assessment, Course
from outcomes.models import AssessmentLO, LearningOutcome

User = get_user_model()


class AssessmentLOSameCourseTests(TestCase):
    def setUp(self):
        teacher = User.objects.create_user(
            username="hoca", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        course_a = Course.objects.create(
            code="CSE 311", title="Software Development", term="Fall 2026", instructor=teacher
        )
        course_b = Course.objects.create(
            code="CSE 321", title="Data Systems", term="Fall 2026", instructor=teacher
        )
        self.midterm_a = Assessment.objects.create(course=course_a, name="Midterm", weight=40)
        self.lo_a = LearningOutcome.objects.create(course=course_a, code="LO1", description="Design")
        self.lo_b = LearningOutcome.objects.create(course=course_b, code="LO1", description="Queries")

    def test_link_within_same_course_is_valid(self):
        link = AssessmentLO(assessment=self.midterm_a, lo=self.lo_a, weight=60)
        link.full_clean()

    def test_link_across_courses_is_rejected(self):
        link = AssessmentLO(assessment=self.midterm_a, lo=self.lo_b, weight=60)
        with self.assertRaises(ValidationError):
            link.full_clean()