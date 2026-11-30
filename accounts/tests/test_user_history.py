"""Account history is scoped by immutable identity, never name prefixes."""
import csv
import io

from django.test import TestCase
from django.urls import reverse

from accounts.models import AuditLog, User


class UserHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('root')
        cls.head = User.objects.create_user('head', role='head', department_code='CSE')
        cls.student = User.objects.create_user('student', department_code='CSE')
        cls.similar = User.objects.create_user('student2', department_code='CSE')
        cls.events = [AuditLog.objects.create(actor=cls.admin, target=cls.student,
                                              action='user_updated') for _ in range(7)]
        AuditLog.objects.create(actor=cls.admin, target=cls.similar, action='user_created')

    def setUp(self):
        self.client.force_login(self.admin)

    def test_detail_shows_five_latest_events_and_exact_history_link(self):
        response = self.client.get(reverse('accounts:user_detail', args=[self.student.pk]))
        self.assertEqual(list(response.context['recent_entries']), list(reversed(self.events[-5:])))
        self.assertContains(response, f'?target_id={self.student.pk}')
        self.assertNotContains(response, 'student2')
        self.assertContains(response, 'Bu hesabın son işlemleri', count=1)
        self.assertContains(response, '<title>student · PO Tracker</title>', html=True)

    def test_list_and_export_match_exact_identity_after_rename(self):
        self.student.username = 'renamed'
        self.student.save(update_fields=['username'])
        filters = {'target_id': self.student.pk}
        response = self.client.get(reverse('accounts:audit_list'), filters)
        self.assertEqual(response.context['total_entries'], 7)
        self.assertEqual(response.context['scoped_target'], self.student)
        self.assertContains(response, 'renamed')
        exported = self.client.get(reverse('accounts:audit_export'), filters)
        rows = list(csv.DictReader(io.StringIO(exported.content.decode('utf-8-sig'))))
        self.assertEqual(len(rows), 7)
        self.assertEqual({row['target'] for row in rows}, {'renamed'})

    def test_non_admins_cannot_see_history_even_on_permitted_details(self):
        for user in (self.head, self.student):
            self.client.force_login(user)
            response = self.client.get(reverse('accounts:user_detail', args=[self.student.pk]))
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.context['can_view_history'])
            self.assertEqual(list(response.context['recent_entries']), [])
            self.assertNotContains(response, 'Bu hesabın son işlemleri')
            self.assertEqual(self.client.get(reverse('accounts:audit_list'), {
                'target_id': self.student.pk}).status_code, 403)

    def test_invalid_ids_do_not_fall_back_to_all_history(self):
        for value in ('bad', '0', '-1', '99999999999999999999999'):
            response = self.client.get(reverse('accounts:audit_list'), {'target_id': value})
            self.assertEqual(response.context['total_entries'], 0)
            self.assertIn('target_id', response.context['search_form'].errors)
            self.assertEqual(self.client.get(reverse('accounts:audit_export'), {'target_id': value}).status_code, 400)

    def test_unknown_account_returns_empty_results(self):
        response = self.client.get(reverse('accounts:audit_list'), {'target_id': 999999})
        self.assertEqual(response.context['total_entries'], 0)

    def test_identity_scope_is_preserved_with_other_filters_and_pages(self):
        AuditLog.objects.bulk_create([AuditLog(actor=self.admin, target=self.student,
                                              action='user_updated') for _ in range(30)])
        response = self.client.get(reverse('accounts:audit_list'), {
            'target_id': self.student.pk, 'action': 'user_updated',
        })
        self.assertContains(response, f'target_id={self.student.pk}')
        self.assertContains(response, 'page=2')
        self.assertEqual(response.context['total_entries'], 37)
