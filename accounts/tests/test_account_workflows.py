"""Account workflows preserve course data and surface save-time conflicts."""
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import AuditLog, User
from courses.models import Assessment, Course, Enrollment
from grades.models import Grade


class AccountWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.root = User.objects.create_superuser('root')
        cls.instructor = User.objects.create_user('teacher', role='instructor')
        cls.student = User.objects.create_user('student', password='Initial-password-826!',
                                              department_code='CSE')
        cls.course = Course.objects.create(code='CSE321', title='Data Systems', term='Fall 2026',
                                           instructor=cls.instructor)
        cls.assessment = Assessment.objects.create(course=cls.course, name='Midterm', weight=100)
        cls.enrollment = Enrollment.objects.create(student=cls.student, course=cls.course)
        cls.grade = Grade.objects.create(student=cls.student, assessment=cls.assessment, score=85)

    def setUp(self):
        self.client.force_login(self.root)

    def test_deactivation_blocks_existing_session_and_preserves_academic_data(self):
        student_client = Client()
        student_client.force_login(self.student)
        status_url = reverse('accounts:user_status', args=[self.student.pk])
        self.assertEqual(self.client.post(status_url, {'active': '0'}).status_code, 302)
        self.assertEqual(student_client.get(reverse('dashboard:student_profile')).status_code, 302)
        self.assertTrue(Enrollment.objects.filter(pk=self.enrollment.pk).exists())
        self.assertEqual(Grade.objects.get(pk=self.grade.pk).score, 85)
        self.assertEqual(self.client.post(status_url, {'active': '1'}).status_code, 302)
        login = student_client.post(reverse('accounts:login'), {
            'username': 'student', 'password': 'Initial-password-826!',
        })
        self.assertEqual(login.status_code, 302)
        self.assertEqual(student_client.get(reverse('dashboard:student_profile')).status_code, 200)
        self.assertEqual(AuditLog.objects.filter(target=self.student, action__in=[
            'user_activated', 'user_deactivated']).count(), 2)

    def test_edit_save_time_validation_error_is_shown_on_the_form(self):
        with patch('accounts.views.update_account', side_effect=ValidationError({'email': ['E-posta artık kullanımda.']})):
            response = self.client.post(reverse('accounts:user_edit', args=[self.student.pk]), {
                'first_name': 'Edited', 'last_name': '', 'email': 'new@example.edu',
                'role': 'student', 'student_number': '', 'department_code': 'CSE',
            })
        self.assertContains(response, 'E-posta artık kullanımda.')
        self.assertEqual(response.context['form']['first_name'].value(), 'Edited')
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, '')

    def test_creation_conflict_is_recoverable_and_does_not_expose_database_error(self):
        with patch('accounts.views.create_account', side_effect=IntegrityError('private_database_constraint')):
            response = self.client.post(reverse('accounts:user_create'), {
                'username': 'newuser', 'first_name': 'New', 'last_name': '', 'email': '',
                'role': 'student', 'student_number': '', 'department_code': 'CSE',
                'password1': 'Strong-initial-password-826!', 'password2': 'Strong-initial-password-826!',
            })
        self.assertContains(response, 'başka bir kayıtla çakıştı')
        self.assertNotContains(response, 'private_database_constraint')
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_profile_save_conflict_is_reported(self):
        self.client.force_login(self.student)
        with patch('accounts.views.update_own_profile', side_effect=ValidationError({'email': ['E-posta artık kullanımda.']})):
            response = self.client.post(reverse('accounts:profile'), {
                'first_name': 'New', 'last_name': '', 'email': 'new@example.edu',
            })
        self.assertContains(response, 'E-posta artık kullanımda.')

    def test_student_detail_links_back_to_accessible_profile(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('accounts:user_detail', args=[self.student.pk]))
        self.assertContains(response, 'href="' + reverse('accounts:profile') + '"')
        self.assertNotContains(response, '← Kullanıcılar')
