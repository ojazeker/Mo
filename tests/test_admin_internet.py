import unittest
from unittest import mock

import requests

from app.app import app
from app.routes import admin


class InternetStatusTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def authenticate(self):
        with self.client.session_transaction() as session:
            session['admin'] = True

    def test_requires_login_without_probing(self):
        with mock.patch.object(admin.requests, 'head') as head:
            self.assertEqual(self.client.get('/api/admin/internet').status_code, 401)
            head.assert_not_called()

    def test_probes_upstream_without_downloading_library(self):
        self.authenticate()
        with mock.patch.object(admin.requests, 'head') as head:
            response = self.client.get('/api/admin/internet')
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json['online'])
            head.assert_called_once_with(
                'https://mtgjson.com/api/v5/SetList.json',
                headers=admin.mtgjson.HEADERS, timeout=5,
            )
            head.return_value.__enter__.return_value.raise_for_status.assert_called_once()

    def test_network_and_upstream_failures_are_reported(self):
        self.authenticate()
        for error in (requests.ConnectionError(), requests.Timeout(), requests.HTTPError()):
            with self.subTest(error=type(error).__name__), \
                 mock.patch.object(admin.requests, 'head') as head:
                head.return_value.__enter__.return_value.raise_for_status.side_effect = error
                response = self.client.get('/api/admin/internet')
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.json['online'])
                self.assertIn('Cannot reach MTGJSON', response.json['message'])
