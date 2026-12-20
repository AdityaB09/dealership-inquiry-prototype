import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]


class Dealer(BaseHTTPRequestHandler):
    submissions = 0
    def log_message(self, *args):
        pass
    def do_GET(self):
        vehicle_form = (
            '<form method="post">'
            '<input name="name" placeholder="Full Name" required>'
            '<input name="email" type="email" required>'
            '<button>Send Inquiry</button></form>'
        )

        pages = {
            '/': '<a href="/used">Used Vehicles</a><a href="/new-inventory">Shop New Vehicles</a>',
            '/new-inventory': '<a href="/new/car-123">View Details</a>',
            '/new/car-123': '<h1>New Car</h1> VIN ABC123 MSRP $30000 <form method="post"><label>First Name<input name="first_name" required></label><label>Last Name<input name="last_name" required></label><label>Email<input type="email" name="email" required></label><button>Send Inquiry</button></form>',
            '/silent': '<a href="/new-silent">New Inventory</a>',
            '/new-silent': '<a href="/new/silent-car">View Details</a>',
            '/new/silent-car': '<h1>New Car</h1> VIN ABC123 ' + vehicle_form,
            '/menu': (
                '<script>function openMenu(button){'
                'button.setAttribute("aria-expanded","true");'
                'const link=document.createElement("a");'
                'link.href="/stock?condition=new";'
                'link.innerText="Browse";'
                'document.body.appendChild(link);'
                '}</script>'
                '<button aria-expanded="false" '
                'onclick="openMenu(this)">New</button>'
            ),
            '/stock?condition=new': '<a href="/new/car-123">View Details</a>',
            '/fallback': (
                '<a href="/new-empty">New Inventory</a>'
                '<a href="/stock?condition=new">New Vehicles</a>'
            ),
            '/new-empty': '<h1>No vehicles available</h1>',
            '/opaque': '<a href="/new-opaque">New Inventory</a>',
            '/new-opaque': '<a href="/unit/sedan">View Vehicle</a>',
            '/unit/sedan': '<h1>2026 New Sedan</h1><p>Stock # AB123</p><a href="/unit/sedan/contact">Request Information</a>',
            '/unit/sedan/contact': vehicle_form,
            '/selection': '<a href="/new-choice">New Inventory</a>',
            '/new-choice': (
                '<a href="/vehicle/a">View Details</a>'
                '<a href="/new/car-123">View Details</a>'
            ),
            '/vehicle/a': '<h1>Used Sedan</h1><p>VIN ABC123</p>' + vehicle_form,
            '/ambiguous': '<a href="/new-ambiguous">New Inventory</a>',
            '/new-ambiguous': '<a href="/vehicle/list">View Details</a>',
            '/vehicle/list': (
                '<h1>Available Vehicles</h1>'
                '<p>VIN 1HGCM82633A004352</p>'
                '<p>VIN 1HGCM82633A004353</p>'
                + vehicle_form
            ),
            '/modal': '<a href="/new-modal">New Inventory</a>',
            '/new-modal': '<a href="/new/modal-car">View Details</a>',
            '/new/modal-car': (
                '<h1>New Sedan</h1> VIN ABC123 '
                '<button onclick="document.querySelector(\'dialog\').showModal()">Contact Dealer</button>'
                '<dialog><form method="post">'
                '<span id="n">Full Name</span><input name="a" aria-labelledby="n" required>'
                '<span id="e">Email</span><input name="b" aria-labelledby="e" required>'
                '<button aria-label="Send Inquiry">Go</button></form></dialog>'
            ),
            '/iframe': '<a href="/new-iframe">New Inventory</a>',
            '/new-iframe': '<a href="/new/frame-car">View Details</a>',
            '/new/frame-car': '<h1>New Sedan</h1> VIN ABC123 <iframe src="/lead-form"></iframe>',
            '/lead-form': vehicle_form,
            '/required': '<a href="/new-required">New Inventory</a>',
            '/new-required': '<a href="/new/required-car">View Details</a>',
            '/new/required-car': '<h1>New Sedan</h1> VIN ABC123 ' + vehicle_form.replace(
                '<button>', '<input type="checkbox" required><button>'),
            '/invalid': '<a href="/new-invalid">New Inventory</a>',
            '/new-invalid': '<a href="/new/invalid-car">View Details</a>',
            '/new/invalid-car': '<h1>New Car</h1> VIN ABC123 ' + vehicle_form.replace('type="email"', 'type="email" pattern="never-match"'),
            '/stale': '<a href="/new-stale">New Inventory</a>',
            '/new-stale': '<a href="/new/stale-car">View Details</a>',
            '/new/stale-car': '<h1>New Car</h1> VIN ABC123 <p>Thank you for your inquiry</p>' + vehicle_form,
            '/accessible': '<a href="/new-inventory" aria-label="New Inventory">Browse</a>',
            '/phone': '<a href="/new-phone">New Inventory</a>',
            '/new-phone': '<a href="/new/phone-car">View Details</a>',
            '/new/phone-car': '<h1>New Sedan</h1> VIN ABC123 ' + vehicle_form.replace('name="email" type="email"', 'name="phone" type="tel"'),
            '/input-submit': '<a href="/new-input">New Inventory</a>',
            '/new-input': '<a href="/new/input-car">View Details</a>',
            '/new/input-car': '<h1>New Sedan</h1> VIN ABC123 ' + vehicle_form.replace('<button>Send Inquiry</button>', '<input type="submit" value="Send Inquiry">'),
            '/unknown': '<a href="/new-unknown">New Inventory</a>',
            '/new-unknown': '<a href="/new/unknown-car">View Details</a>',
            '/new/unknown-car': '<h1>New Sedan</h1> VIN ABC123 ' + vehicle_form.replace('<button>', '<input name="unmapped" required><button>'),
            '/blocked': 'Verify you are human',
        }
        self.respond(pages.get(self.path, 'Not found'))

    def do_POST(self):
        data = self.rfile.read(int(self.headers['Content-Length'])).decode()
        type(self).submissions += 1
        if 'Test' not in data or 'Lead' not in data:
            self.respond('Invalid name')
        else:
            self.respond('Thank you for your inquiry' if not any(x in self.path for x in ('silent', 'stale')) else 'Done')

    def respond(self, html):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(html.encode())


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Dealer)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def invoke(self, path='/', submit=False, passive=False):
        cmd = [sys.executable, str(ROOT / 'main.py'), '--url', f'http://127.0.0.1:{self.server.server_port}{path}']
        if submit:
            cmd.append('--submit')
        if passive:
            cmd.append('--passive')
        if os.environ.get('CHROMIUM_PATH'):
            cmd += ['--chromium-path', os.environ['CHROMIUM_PATH']]
        process = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        try:
            return process.returncode, json.loads(process.stdout)
        except json.JSONDecodeError as exc:
            raise AssertionError(
                f"CLI exit={process.returncode}; stderr={process.stderr!r}; stdout={process.stdout!r}"
            ) from exc

    def test_dry_run(self):
        for path in ('/', '/accessible', '/phone', '/input-submit'):
            with self.subTest(path=path):
                before = Dealer.submissions
                code, result = self.invoke(path)
                self.assertEqual((code, result['status']), (0, 'DRY_RUN_READY'))
                self.assertEqual(Dealer.submissions, before)

    def test_confirmed(self):
        before = Dealer.submissions
        code, result = self.invoke(submit=True)
        self.assertEqual((code, result['status']), (0, 'CONFIRMED'))
        self.assertEqual(Dealer.submissions, before + 1)

    def test_unverified_no_retry(self):
        before = Dealer.submissions
        code, result = self.invoke('/silent', True)
        self.assertEqual((code, result['status']), (1, 'UNVERIFIED'))
        self.assertEqual(Dealer.submissions, before + 1)

    def test_dynamic_inventory_menu(self):
        before = Dealer.submissions
        code, result = self.invoke('/menu')
        self.assertEqual((code, result['status']), (0, 'DRY_RUN_READY'))
        self.assertIn('condition=new', result['inventory'])
        self.assertEqual(Dealer.submissions, before)

    def test_inventory_candidate_fallback(self):
        before = Dealer.submissions
        code, result = self.invoke('/fallback')
        self.assertEqual((code, result['status']), (0, 'DRY_RUN_READY'))
        self.assertIn('condition=new', result['inventory'])
        self.assertEqual(Dealer.submissions, before)

    def test_opaque_vehicle_url(self):
        before = Dealer.submissions
        code, result = self.invoke('/opaque', passive=True)
        self.assertEqual((code, result['status']), (0, 'DRY_RUN_READY'))
        self.assertTrue(result['vehicle'].endswith('/unit/sedan'))
        self.assertEqual(result['form_url'], result['vehicle'] + '/contact')
        self.assertEqual(
            result['vehicle_evidence']['stock'], 'AB123'
        )
        self.assertEqual(Dealer.submissions, before)

    def test_reject_used_vehicle(self):
        before = Dealer.submissions
        code, result = self.invoke('/selection')
        self.assertEqual((code, result['status']), (0, 'DRY_RUN_READY'))
        self.assertTrue(
            result['vehicle'].endswith('/new/car-123')
        )
        self.assertEqual(Dealer.submissions, before)

    def test_reject_ambiguous_listing(self):
        before = Dealer.submissions
        code, result = self.invoke('/ambiguous', True)
        self.assertEqual((code, result['status']), (1, 'FAILED_DISCOVERY'))
        self.assertEqual(Dealer.submissions, before)

    def test_modal_accessible_labels(self):
        before = Dealer.submissions
        code, result = self.invoke('/modal')
        self.assertEqual((code, result['status']), (0, 'DRY_RUN_READY'))
        self.assertTrue(any('Full Name' in f for f in result['fields']))
        self.assertTrue(any('Email' in f for f in result['fields']))
        self.assertEqual(Dealer.submissions, before)

    def test_iframe_submission(self):
        before = Dealer.submissions
        code, result = self.invoke('/iframe', True)
        self.assertEqual((code, result['status']), (0, 'CONFIRMED'))
        self.assertEqual(Dealer.submissions, before + 1)

    def test_unsupported_required_controls(self):
        for path in ('/required', '/unknown'):
            with self.subTest(path=path):
                before = Dealer.submissions
                code, result = self.invoke(path, True)
                self.assertEqual((code, result['status']), (1, 'FAILED_DISCOVERY'))
                self.assertEqual(result['failure_stage'], 'form_discovery')
                attempt = result['trace'][0]['vehicles'][0]
                reason = (
                    'unsupported_required_control'
                    if path == '/required'
                    else 'unmapped_required_field'
                )
                self.assertGreater(attempt['form_diagnostics'][reason], 0)
                self.assertEqual(Dealer.submissions, before)

    def test_invalid_native_form(self):
        before = Dealer.submissions
        code, result = self.invoke('/invalid', True)
        self.assertEqual((code, result['status']), (1, 'FAILED_VALIDATION'))
        self.assertEqual(Dealer.submissions, before)

    def test_stale_confirmation(self):
        before = Dealer.submissions
        code, result = self.invoke('/stale', True)
        self.assertEqual((code, result['status']), (1, 'UNVERIFIED'))
        self.assertEqual(Dealer.submissions, before + 1)

    def test_passive_modal_diagnostics(self):
        before = Dealer.submissions
        code, result = self.invoke('/modal', passive=True)
        self.assertEqual((code, result['status']), (1, 'FAILED_DISCOVERY'))
        self.assertEqual(result['failure_stage'], 'form_discovery')

        attempt = result['trace'][0]['vehicles'][0]
        self.assertEqual(attempt['status'], 'FORM_NOT_FOUND')
        self.assertTrue(attempt['evidence']['vin'])
        self.assertGreater(
            attempt['form_diagnostics']['passive_inquiry_buttons'], 0
        )
        self.assertEqual(Dealer.submissions, before)

    def test_blocked(self):
        before = Dealer.submissions
        code, result = self.invoke('/blocked', True)
        self.assertEqual(code, 1)
        self.assertIn('challenge', result['error'])
        self.assertEqual(Dealer.submissions, before)


if __name__ == '__main__':
    unittest.main()
