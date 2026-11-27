"""Consentimiento, copia fijada y salida inerte; ningún sitio real se consulta."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from immune_local import social_review as review
from immune_local.preview_renderer import render_preview
from lab_social_review import write_report

URL = 'https://school.example.invalid/'
HTML = b'<p>Texto ficticio</p><a href="https://other.example.invalid/">Ayuda</a>'


def fake_backend(raw=HTML):
    return {'observation_completed': True, 'trace': {'events': []},
            'untrusted_sample_stdout': json.dumps(render_preview(raw))}


class SocialReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.folder = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.path = self.folder / 'page.html'; self.path.write_bytes(HTML)
        self.digest = hashlib.sha256(HTML).hexdigest()

    def test_cancel_never_calls_sandbox(self):
        with patch.object(review, 'isolated_preview') as run:
            report = review.review_request(self.path, URL)
        run.assert_not_called(); self.assertEqual(report['status'], 'cancelled')

    def test_no_ack_never_calls_sandbox(self):
        with patch.object(review, 'isolated_preview') as run:
            report = review.review_request(self.path, URL, 'isolate', self.digest, False, True)
        run.assert_not_called(); self.assertEqual(report['status'], 'awaiting_consent')

    def test_no_authorization_never_calls_sandbox(self):
        with patch.object(review, 'isolated_preview') as run:
            report = review.review_request(self.path, URL, 'isolate', self.digest, True, False)
        run.assert_not_called(); self.assertFalse(report['sandbox_attempted'])

    def test_changed_html_rejected(self):
        with patch.object(review, 'isolated_preview') as run:
            with self.assertRaises(ValueError): review.review_request(self.path, URL, 'isolate', '0' * 64, True, True)
        run.assert_not_called()

    def test_missing_sha_rejected(self):
        with self.assertRaises(ValueError): review.review_request(self.path, URL, 'isolate', None, True, True)

    def test_choice_not_supported(self):
        with self.assertRaises(ValueError): review.review_request(self.path, URL, 'visit')

    def test_unknown_never_safe(self):
        report = review.assess_request(HTML, URL)
        self.assertEqual(report['assessment'], 'unknown'); self.assertIsNone(report['safe'])
        self.assertFalse(report['actual_web_navigation_available'])

    def test_phishing_fixture_existing_signals(self):
        path = Path(__file__).resolve().parents[1] / 'examples/social_suspicious_paso15.html'
        signals = review.assess_request(path.read_bytes(), URL)['signal_codes']
        self.assertTrue({'password_request', 'account_pressure', 'password_cross_origin', 'password_over_plaintext_or_non_http'} <= set(signals))

    def test_educational_quote_false_alarm_kept_explicit(self):
        report = review.assess_request('Ejemplo educativo: envíame tu contraseña'.encode(), URL)
        self.assertIn('password_request', report['signal_codes'])
        self.assertIsNone(report['safe'])

    def test_origin_not_authenticated_or_trusted(self):
        report = review.assess_request(HTML, URL)
        self.assertFalse(report['source_origin_authenticated']); self.assertFalse(report['trust_auto_added'])
        self.assertFalse(report['active_rules_changed'])

    def test_unsupported_url_rejected(self):
        with self.assertRaises(ValueError): review.assess_request(HTML, 'javascript:alert(1)')

    def test_source_read_intact(self):
        self.assertEqual(review.read_html(self.path), HTML)

    def test_symlink_rejected(self):
        link = self.folder / 'link'; link.symlink_to(self.path)
        with self.assertRaises(ValueError): review.read_html(link)

    def test_oversize_before_sandbox(self):
        self.path.write_bytes(b'x' * 16385)
        with self.assertRaises(ValueError): review.read_html(self.path)

    def test_invalid_utf8_rejected(self):
        self.path.write_bytes(b'\xff')
        with self.assertRaises(UnicodeError): review.read_html(self.path)

    def test_preview_ignores_scripts_and_styles(self):
        preview = render_preview(b'<p>Visible</p><script>DO_NOT_EXECUTE()</script><style>hidden{}</style>Fin')
        self.assertNotIn('DO_NOT_EXECUTE', preview['preview_text'])
        self.assertNotIn('hidden', preview['preview_text']); self.assertIn('Fin', preview['preview_text'])

    def test_self_closed_hidden_tag_not_stuck(self):
        self.assertIn('Visible', render_preview(b'<iframe/>Visible')['preview_text'])

    def test_preview_has_no_form_values_or_destinations(self):
        preview = render_preview(b'<form action="https://collector.example.invalid/"><input value="ficticio" type="password"></form>')
        self.assertEqual(preview['forms_count'], 1)
        self.assertNotIn('collector', preview['preview_text']); self.assertNotIn('ficticio', preview['preview_text'])
        self.assertFalse(preview['forms_submitted'])

    def test_text_truncated(self):
        preview = render_preview(b'x' * 1500)
        self.assertEqual(len(preview['preview_text']), 1000); self.assertTrue(preview['truncated'])

    def test_program_encodes_data_without_code_interpolation(self):
        raw = b"<p>'); __import__('os').system('echo NEVER'); #</p>"
        program = review.preview_program(raw)
        ast.parse(program)
        self.assertNotIn(raw, program)
        self.assertIn(base64.b64encode(raw), program)

    def test_max_html_fits_authorized_source_budget(self):
        self.assertLess(len(review.preview_program(b'x' * 16384)), 65536)

    def test_full_flow_with_backend_double(self):
        with patch.object(review, 'execute_traced', return_value=fake_backend()):
            result = review.review_request(self.path, URL, 'isolate', self.digest, True, True)
        self.assertEqual(result['status'], 'isolated_preview_completed')
        self.assertFalse(result['network_page_requested']); self.assertFalse(result['trust_auto_added'])

    def test_failed_observation_no_preview(self):
        with patch.object(review, 'execute_traced', return_value={'observation_completed': False, 'status': 'unavailable'}):
            result = review.isolated_preview(HTML)
        self.assertEqual(result['status'], 'isolated_preview_unavailable'); self.assertIsNone(result['preview'])

    def test_bad_output_no_preview(self):
        fake = fake_backend(); fake['untrusted_sample_stdout'] = 'not json'
        with patch.object(review, 'execute_traced', return_value=fake):
            self.assertIsNone(review.isolated_preview(HTML)['preview'])

    def test_unexpected_connect_rejects_preview(self):
        fake = fake_backend(); fake['trace']['events'] = [{'operation': 'network_connect_attempt'}]
        with patch.object(review, 'execute_traced', return_value=fake):
            value = review.isolated_preview(HTML)
        self.assertIsNone(value['preview']); self.assertTrue(value['unexpected_selected_activity'])

    def test_active_page_claim_rejected(self):
        value = render_preview(HTML); value['page_code_executed'] = True
        self.assertFalse(review.valid_preview(value))

    def test_preview_output_unknown_fields_rejected(self):
        value = render_preview(HTML); value['instructions'] = 'run something'
        self.assertFalse(review.valid_preview(value))

    def test_report_escapes_html(self):
        write_report(self.folder, {'text': '<script>alert(1)</script><form action="https://example.invalid">'})
        result = (self.folder / 'report.html').read_text()
        self.assertNotIn('<script>', result); self.assertNotIn('<form ', result)
        self.assertIn('&lt;script&gt;', result)
        self.assertIn('Content-Security-Policy', result)


if __name__ == '__main__': unittest.main()
