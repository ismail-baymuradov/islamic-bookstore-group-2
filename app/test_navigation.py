"""Read-only integration checks for the public and authenticated navigation."""
import unittest
from db import connect
from wsgi import app


class NavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)
        with connect() as conn:
            cls.accounts = {role: conn.execute('SELECT user_id FROM user_account WHERE role=%s AND is_active ORDER BY user_id LIMIT 1', (role,)).fetchone() for role in ('administrator','sales_employee')}
        if not all(cls.accounts.values()):
            raise RuntimeError('An active account for each role is required')

    def client_for(self, role=None, lang='en'):
        client = app.test_client()
        with client.session_transaction() as session:
            session['lang'] = lang
            if role:
                session['user_id'] = self.accounts[role]['user_id']
        return client

    def test_public_pages_and_protection(self):
        client = self.client_for()
        self.assertEqual(client.get('/').status_code, 200)
        page = client.get('/').data
        self.assertIn(b'An ocean of knowledge', page)
        self.assertLess(page.index(b'Al-Kahf'), page.index(b'An ocean of knowledge'))
        self.assertEqual(client.get('/login').status_code, 200)
        self.assertEqual(client.get('/static/ocean-hero.webp').status_code, 200)
        for path in ('/catalogue','/scholars','/analytics'):
            self.assertEqual(client.get(path).status_code, 302)

    def test_authenticated_navigation(self):
        for role in self.accounts:
            client = self.client_for(role)
            for path in ('/','/catalogue','/scholars'):
                self.assertEqual(client.get(path).status_code, 200)
            self.assertEqual(client.get('/analytics').status_code, 200 if role=='administrator' else 403)
            with connect() as conn:
                contributor = conn.execute('SELECT contributor_id FROM contributor ORDER BY contributor_id LIMIT 1').fetchone()
                category = conn.execute('SELECT category_id FROM category ORDER BY category_id LIMIT 1').fetchone()
            if contributor:
                self.assertEqual(client.get('/catalogue?contributor='+str(contributor['contributor_id'])).status_code, 200)
            if category:
                self.assertEqual(client.get('/catalogue?category='+str(category['category_id'])).status_code, 200)

    def test_language_and_logout(self):
        client = self.client_for('sales_employee')
        client.get('/')
        with client.session_transaction() as session:
            token = session['csrf']
        response = client.post('/language', data={'csrf':token,'lang':'ar','destination':'home'}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'dir="rtl"', response.data)
        response = client.post('/logout', data={'csrf':token}, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.request.path.endswith('/farewell'))
        self.assertIn(b'dir="rtl"', response.data)
        self.assertEqual(client.get('/catalogue').status_code, 302)
        self.assertEqual(client.get('/analytics').status_code, 302)

if __name__ == '__main__':
    unittest.main(verbosity=2)
