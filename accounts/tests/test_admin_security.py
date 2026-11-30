"""The Django admin must not bypass the application account safeguards."""
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from accounts.models import AuditLog, User


class AdminSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.root = User.objects.create_superuser('root', password='Initial-password-826!')
        cls.manager = User.objects.create_user('manager', role='admin', is_staff=True)
        cls.student = User.objects.create_user('student')
        cls.manager.user_permissions.set(Permission.objects.filter(content_type__app_label='accounts'))

    def test_staff_cannot_bypass_manager_rules_through_django_admin(self):
        self.client.force_login(self.manager)
        urls = [reverse('admin:accounts_user_add'),
                reverse('admin:accounts_user_change', args=[self.manager.pk]),
                reverse('admin:auth_user_password_change', args=[self.root.pk])]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.post(url, {'is_superuser': 'on', 'role': 'admin'})
                self.assertEqual(response.status_code, 403)
        self.manager.refresh_from_db()
        self.assertFalse(self.manager.is_superuser)

    def test_delete_is_disabled_even_for_superusers(self):
        self.client.force_login(self.root)
        response = self.client.post(reverse('admin:accounts_user_delete', args=[self.student.pk]),
                                    {'post': 'yes'})
        self.assertEqual(response.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.student.pk).exists())

    def test_root_can_change_password_and_it_is_audited(self):
        self.client.force_login(self.root)
        response = self.client.post(reverse('admin:auth_user_password_change', args=[self.student.pk]), {
            'password1': 'Changed-password-826!', 'password2': 'Changed-password-826!',
            'usable_password': 'true',
        })
        self.assertEqual(response.status_code, 302)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password('Changed-password-826!'))
        event = AuditLog.objects.get(action='password_changed')
        self.assertEqual(event.actor, self.root)
        self.assertEqual(event.metadata, {'source': 'django_admin'})

    def test_admin_edit_is_audited_without_values(self):
        self.client.force_login(self.root)
        response = self.client.post(reverse('admin:accounts_user_change', args=[self.student.pk]), {
            'username': 'student', 'first_name': 'Edited', 'last_name': '', 'email': '',
            'role': 'student', 'department_code': 'CSE', 'student_number': '',
            'is_active': 'on', 'date_joined_0': '2026-11-30', 'date_joined_1': '12:00:00',
        })
        self.assertEqual(response.status_code, 302)
        event = AuditLog.objects.get(action='user_updated')
        self.assertEqual(event.metadata['source'], 'django_admin')
        self.assertIn('first_name', event.metadata['fields'])
        self.assertNotIn('Edited', str(event.metadata))

    def test_root_cannot_remove_own_staff_access(self):
        self.client.force_login(self.root)
        response = self.client.post(reverse('admin:accounts_user_change', args=[self.root.pk]), {
            'username': 'root', 'first_name': '', 'last_name': '', 'email': '',
            'role': 'admin', 'department_code': '', 'student_number': '',
            'is_active': 'on', 'is_superuser': 'on',
            'date_joined_0': '2026-11-30', 'date_joined_1': '12:00:00',
        })
        self.assertContains(response, 'Kendi yönetici erişiminizi kaldıramazsınız.')
        self.root.refresh_from_db()
        self.assertTrue(self.root.is_staff)

    def test_non_admin_role_cannot_read_users_or_audit_in_django_admin(self):
        self.manager.role = 'instructor'
        self.manager.save(update_fields=['role'])
        self.client.force_login(self.manager)
        for name in ('admin:accounts_user_changelist', 'admin:accounts_auditlog_changelist'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
