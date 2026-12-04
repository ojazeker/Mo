import unittest

from app.app import app


class FrontendRouteTests(unittest.TestCase):
    def test_main_and_admin_serve_the_vue_app(self):
        client = app.test_client()
        for path in ('/', '/admin', '/admin/'):
            with self.subTest(path=path):
                response = client.get(path)
                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b'<div id="app"></div>', response.data)
                    self.assertIn(b'/static/v2/assets/', response.data)
                finally:
                    response.close()

    def test_old_v2_bookmarks_redirect(self):
        client = app.test_client()
        for old, new in (('/v2', '/'), ('/v2/', '/'), ('/v2/admin', '/admin')):
            with self.subTest(path=old):
                response = client.get(old)
                self.assertEqual(response.status_code, 308)
                self.assertEqual(response.headers['Location'], new)

    def test_unknown_api_path_does_not_serve_the_app(self):
        self.assertEqual(app.test_client().get('/api/not-a-route').status_code, 404)
