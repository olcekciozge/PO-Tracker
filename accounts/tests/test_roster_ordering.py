"""Ordering is stable, allowlisted and shared by the list and CSV export."""
import csv
import io
from datetime import datetime, timezone

from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class RosterOrderingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('root')
        cls.head = User.objects.create_user('head', role='head', department_code='CSE')
        cls.older = User.objects.create_user('zeynep', first_name='Ada', department_code='CSE',
                                             date_joined=datetime(2026, 1, 1, tzinfo=timezone.utc))
        cls.newer = User.objects.create_user('ali', first_name='Zeynep', department_code='CSE',
                                             date_joined=datetime(2026, 2, 1, tzinfo=timezone.utc))
        User.objects.create_user('other', department_code='BME')

    def setUp(self):
        self.client.force_login(self.head)

    def test_supported_orderings_match_list_and_export(self):
        for ordering, expected in (
            ('username', ['ali', 'zeynep']), ('name', ['zeynep', 'ali']),
            ('newest', ['ali', 'zeynep']), ('oldest', ['zeynep', 'ali']),
        ):
            with self.subTest(ordering=ordering):
                response = self.client.get(reverse('accounts:user_list'), {'sort': ordering})
                self.assertEqual([u.username for u in response.context['page_obj']], expected)
                exported = self.client.get(reverse('accounts:user_export'), {'sort': ordering})
                rows = csv.DictReader(io.StringIO(exported.content.decode('utf-8-sig')))
                self.assertEqual([row['username'] for row in rows], expected)

    def test_sorting_never_expands_department_scope(self):
        response = self.client.get(reverse('accounts:user_list'), {'sort': 'newest', 'department': 'BME'})
        self.assertEqual(response.context['total_users'], 0)

    def test_arbitrary_database_fields_are_not_sort_parameters(self):
        for value in ('password', '-is_superuser', 'groups__name'):
            response = self.client.get(reverse('accounts:user_list'), {'sort': value})
            self.assertIn('sort', response.context['search_form'].errors)
            self.assertEqual(response.context['total_users'], 0)
            self.assertEqual(self.client.get(reverse('accounts:user_export'), {'sort': value}).status_code, 400)

    def test_equal_creation_times_have_stable_pagination(self):
        stamp = datetime(2026, 3, 1, tzinfo=timezone.utc)
        students = [User.objects.create_user(f'page{i:02}', department_code='CSE', date_joined=stamp)
                    for i in range(25)]
        filters = {'sort': 'newest', 'q': 'page', 'department': 'CSE'}
        first = self.client.get(reverse('accounts:user_list'), filters)
        second = self.client.get(reverse('accounts:user_list'), {**filters, 'page': 2})
        actual = [u.pk for u in first.context['page_obj']] + [u.pk for u in second.context['page_obj']]
        self.assertEqual(actual, [u.pk for u in reversed(students)])
        self.assertContains(first, 'sort=newest')
        self.assertContains(first, 'page=2')
