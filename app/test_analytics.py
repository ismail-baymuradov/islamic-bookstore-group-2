"""Non-destructive integration checks against the configured bookstore database."""
import unittest
from datetime import datetime
from flask import template_rendered
from db import connect
from wsgi import app
from analytics import period_bounds, STORE_ZONE


class AnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with connect() as conn:
            cls.admin = conn.execute("SELECT user_id FROM user_account WHERE role='administrator' AND is_active ORDER BY user_id LIMIT 1").fetchone()
            cls.employee = conn.execute("SELECT user_id FROM user_account WHERE role='sales_employee' AND is_active ORDER BY user_id LIMIT 1").fetchone()
        if not cls.admin or not cls.employee:
            raise RuntimeError('An active account for each role is required')
        app.config.update(TESTING=True, SESSION_COOKIE_SECURE=False)

    def client_for(self, account=None, lang='en'):
        client = app.test_client()
        if account:
            with client.session_transaction() as session:
                session['user_id'] = account['user_id']
                session['lang'] = lang
        return client

    def get_context(self, client, path):
        captured = []
        def record(sender, template, context, **extra):
            captured.append(context)
        with template_rendered.connected_to(record, app):
            result = client.get(path)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(captured)
        return result, captured[-1]

    def test_access_control(self):
        self.assertEqual(self.client_for().get('/analytics').status_code, 302)
        self.assertEqual(self.client_for(self.employee).get('/analytics').status_code, 403)
        self.assertEqual(self.client_for(self.admin).get('/analytics').status_code, 200)

    def test_totals_and_inventory(self):
        result, context = self.get_context(self.client_for(self.admin), '/analytics')
        with connect() as conn:
            expected = conn.execute('SELECT count(*) AS sales, COALESCE(sum(total_amount),0) AS revenue, COALESCE(sum(units_sold),0) AS units FROM v_sale_totals').fetchone()
            copies = conn.execute('SELECT COALESCE(sum(stock_quantity),0) AS copies FROM volume').fetchone()['copies']
        self.assertEqual(context['summary'], expected)
        self.assertEqual(context['counts']['copies'], copies)
        self.assertEqual(sum(r['revenue'] for r in context['languages']), expected['revenue'])
        self.assertEqual(sum(r['revenue'] for r in context['works']), expected['revenue'])
        self.assertEqual(sum(r['revenue'] for r in context['editions']), expected['revenue'])
        self.assertIn(b'Bahr', result.data)

    def test_date_filter(self):
        lower, upper = period_bounds('2026-11-25','2026-11-25')
        self.assertEqual(lower, datetime(2026,11,25,tzinfo=STORE_ZONE))
        self.assertEqual(upper, datetime(2026,11,26,tzinfo=STORE_ZONE))
        _, context = self.get_context(self.client_for(self.admin), '/analytics?start=2026-11-25&end=2026-11-25')
        with connect() as conn:
            expected = conn.execute('SELECT count(*) AS sales, COALESCE(sum(total_amount),0) AS revenue, COALESCE(sum(units_sold),0) AS units FROM v_sale_totals WHERE sale_datetime >= %s AND sale_datetime < %s', (lower,upper)).fetchone()
        self.assertEqual(context['summary'], expected)
        for key in ('languages','works','editions'):
            self.assertEqual(sum(r['revenue'] for r in context[key]), expected['revenue'])
        self.assertEqual(self.client_for(self.admin).get('/analytics?start=2026-11-26&end=2026-11-25').status_code, 400)
        self.assertEqual(self.client_for(self.admin).get('/analytics?start=invalid').status_code, 400)

    def test_arabic(self):
        result, _ = self.get_context(self.client_for(self.admin,'ar'), '/analytics')
        self.assertIn(b'dir="rtl"', result.data)
        self.assertIn('ٱلتَّحْلِيلَاتُ'.encode(), result.data)


if __name__ == '__main__':
    unittest.main(verbosity=2)
