import unittest
from unittest import mock

from app.app import app
from app.routes import admin


class TextPrintTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def authenticate(self):
        with self.client.session_transaction() as session:
            session['admin'] = True

    def test_requires_login_without_printing(self):
        with mock.patch.object(admin, 'print_text') as printer:
            response = self.client.post('/api/admin/print-text', json={'text': 'Hello'})
            self.assertEqual(response.status_code, 401)
            printer.assert_not_called()

    def test_preserves_multiline_text_and_normalizes_line_endings(self):
        self.authenticate()
        with mock.patch.object(admin, 'print_text') as printer:
            response = self.client.post('/api/admin/print-text', json={
                'text': 'Example Recipient\r\n123 Example Road\rExample Town\nCOUNTRY',
            })
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json['success'])
            printer.assert_called_once_with(
                'Example Recipient\n123 Example Road\nExample Town\nCOUNTRY'
            )

    def test_rejects_invalid_text_without_printing(self):
        self.authenticate()
        for payload in (None, [], {}, {'text': 123}, {'text': ' \n'},
                        {'text': 'x' * 2001}, {'text': 'Hello\x1b@'}, {'text': 'Hi\x00'}):
            with self.subTest(payload=payload), mock.patch.object(admin, 'print_text') as printer:
                response = self.client.post('/api/admin/print-text', json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json)
                printer.assert_not_called()

    def test_prints_limit_length_and_expands_tabs(self):
        self.authenticate()
        with mock.patch.object(admin, 'print_text') as printer:
            self.assertEqual(self.client.post(
                '/api/admin/print-text', json={'text': 'x' * 2000}
            ).status_code, 200)
            printer.assert_called_with('x' * 2000)
            self.client.post('/api/admin/print-text', json={'text': 'A\tB'})
            printer.assert_called_with('A   B')

    def test_printer_failure_is_not_reported_as_success(self):
        self.authenticate()
        with mock.patch.object(admin, 'print_text', side_effect=FileNotFoundError()):
            response = self.client.post('/api/admin/print-text', json={'text': 'Hello'})
            self.assertEqual(response.status_code, 503)
            self.assertIn('Check the printer', response.json['error'])

    def test_landscape_option_uses_rotated_renderer(self):
        self.authenticate()
        with mock.patch.object(admin, 'print_text') as normal, \
             mock.patch.object(admin, 'print_landscape_text') as landscape:
            response = self.client.post('/api/admin/print-text', json={
                'text': 'Example Recipient\r\nExample Town', 'landscape': True,
            })
            self.assertEqual(response.status_code, 200)
            landscape.assert_called_once_with('Example Recipient\nExample Town')
            normal.assert_not_called()
            landscape.side_effect = ValueError('Too many lines')
            response = self.client.post('/api/admin/print-text', json={
                'text': 'Example', 'landscape': True,
            })
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json['error'], 'Too many lines')

    def test_rejects_non_boolean_landscape_option(self):
        self.authenticate()
        with mock.patch.object(admin, 'print_text') as normal, \
             mock.patch.object(admin, 'print_landscape_text') as landscape:
            response = self.client.post('/api/admin/print-text', json={
                'text': 'Example', 'landscape': 'false',
            })
            self.assertEqual(response.status_code, 400)
            normal.assert_not_called()
            landscape.assert_not_called()
