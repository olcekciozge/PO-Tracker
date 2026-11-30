from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from courses.models import Assessment, Course
from outcomes.models import LOPO, AssessmentLO, LearningOutcome, ProgramOutcome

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

class CourseOutcomesPageTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="hoca", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        self.course = Course.objects.create(
            code="CSE 311", title="Software Development", term="Fall 2026", instructor=self.teacher
        )
        self.midterm = Assessment.objects.create(course=self.course, name="Midterm", weight=40)
        self.final = Assessment.objects.create(course=self.course, name="Final", weight=60)
        self.lo = LearningOutcome.objects.create(course=self.course, code="LO1", description="Design")
        self.po = ProgramOutcome.objects.create(code="PO1", description="Engineering knowledge")
        self.url = reverse("outcomes:setup", args=[self.course.id])
        self.client.force_login(self.teacher)

    def test_other_instructor_gets_404(self):
        other = User.objects.create_user(
            username="baska", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        self.client.force_login(other)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_instructor_adds_learning_outcome(self):
        response = self.client.post(self.url, {
            "learning_outcomes-TOTAL_FORMS": "2",
            "learning_outcomes-INITIAL_FORMS": "1",
            "learning_outcomes-0-id": str(self.lo.id),
            "learning_outcomes-0-code": "LO1",
            "learning_outcomes-0-description": "Design",
            "learning_outcomes-1-code": "LO2",
            "learning_outcomes-1-description": "Testing",
            "save_los": "1",
        })
        self.assertRedirects(response, self.url)
        self.assertEqual(self.course.learning_outcomes.count(), 2)

    def test_assessment_lo_table_creates_and_deletes_links(self):
        AssessmentLO.objects.create(assessment=self.midterm, lo=self.lo, weight=50)
        response = self.client.post(self.url, {
            f"alo-cell_{self.midterm.id}_{self.lo.id}": "",
            f"alo-cell_{self.final.id}_{self.lo.id}": "40",
            "save_assessment_lo": "1",
        })
        self.assertRedirects(response, self.url)
        links = AssessmentLO.objects.filter(lo=self.lo)
        self.assertEqual([(link.assessment_id, link.weight) for link in links], [(self.final.id, 40)])

    def test_lo_po_table_updates_weight_and_rejects_out_of_range(self):
        LOPO.objects.create(lo=self.lo, po=self.po, weight=1)
        cell = f"lopo-cell_{self.lo.id}_{self.po.id}"

        response = self.client.post(self.url, {cell: "6", "save_lo_po": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(LOPO.objects.get(lo=self.lo).weight, 1)

        self.client.post(self.url, {cell: "2", "save_lo_po": "1"})
        self.assertEqual(LOPO.objects.get(lo=self.lo).weight, 2)


class ProgramOutcomeListTests(TestCase):
    def setUp(self):
        self.head = User.objects.create_user(
            username="baskan", password="test-pass-123", role=User.Role.HEAD, department_code="CSE"
        )
        self.po = ProgramOutcome.objects.create(code="PO1", description="Engineering knowledge")
        self.url = reverse("outcomes:po_list")

    def formset_data(self, **extra):
        data = {
            "form-TOTAL_FORMS": "2",
            "form-INITIAL_FORMS": "1",
            "form-0-id": str(self.po.id),
            "form-0-code": "PO1",
            "form-0-description": "Engineering knowledge",
        }
        data.update(extra)
        return data

    def test_instructor_gets_403(self):
        teacher = User.objects.create_user(
            username="hoca", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        self.client.force_login(teacher)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_head_adds_program_outcome(self):
        self.client.force_login(self.head)
        data = self.formset_data(**{"form-1-code": "PO2", "form-1-description": "Teamwork"})
        response = self.client.post(self.url, data)
        self.assertRedirects(response, self.url)
        self.assertEqual(ProgramOutcome.objects.count(), 2)

    def test_program_outcome_used_by_a_course_is_not_deleted(self):
        teacher = User.objects.create_user(
            username="hoca", password="test-pass-123", role=User.Role.INSTRUCTOR
        )
        course = Course.objects.create(code="CSE 311", title="Software", term="Fall 2026", instructor=teacher)
        lo = LearningOutcome.objects.create(course=course, code="LO1", description="Design")
        LOPO.objects.create(lo=lo, po=self.po, weight=2)
        self.client.force_login(self.head)
        response = self.client.post(self.url, self.formset_data(**{"form-0-DELETE": "on"}))
        self.assertContains(response, "Bir derste kullanılan program çıktısı silinemez.")
        self.assertTrue(ProgramOutcome.objects.filter(id=self.po.id).exists())