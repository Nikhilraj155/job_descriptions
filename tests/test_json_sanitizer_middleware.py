import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.utils.json_sanitizer import escape_control_chars, sanitize_if_needed

client = TestClient(app)


CRITICAL_CARE_TEXT = (
    "We operate in the hospital & acute-care healthcare sector, delivering 24/7 "
    "critical and emergency medical services across multidisciplinary settings. "
    "This on-site clinical role supports high-acuity patient care in ICU and "
    "Emergency Department environments and contributes to rapid, evidence-based "
    "decision-making and patient stabilization.\n\n"
    "Role & Responsibilities\n\n"
    "Provide direct clinical care to critically ill and emergency patients\u2014"
    "conduct assessment, resuscitation, and stabilization at triage and in ICU.\n"
    "Perform emergency procedures including endotracheal intubation, central venous "
    "and arterial line insertions, and safe ventilator initiation and adjustments."
)


class TestSanitizerUnit:
    def test_escape_newlines_in_strings(self):
        raw = '{\n  "text": "hello\nworld"\n}'
        result = escape_control_chars(raw)
        assert "\\n" in result
        assert json.loads(result)["text"] == "hello\nworld"

    def test_escape_tabs_in_strings(self):
        raw = '{\n  "text": "hello\tworld"\n}'
        result = escape_control_chars(raw)
        assert "\\t" in result
        assert json.loads(result)["text"] == "hello\tworld"

    def test_escape_carriage_returns_in_strings(self):
        raw = '{\n  "text": "hello\r\nworld"\n}'
        result = escape_control_chars(raw)
        assert "\\r\\n" in result
        assert json.loads(result)["text"] == "hello\r\nworld"

    def test_preserves_structural_newlines(self):
        raw = '{\n  "key": "value"\n}'
        result = escape_control_chars(raw)
        assert result == raw

    def test_handles_escaped_quotes(self):
        raw = '{\n  "text": "hello \\"world\\""\n}'
        result = escape_control_chars(raw)
        assert json.loads(result)["text"] == 'hello "world"'

    def test_handles_unicode(self):
        raw = '{\n  "text": "hello\u2014world\u201cfoo\u201d"\n}'
        result = escape_control_chars(raw)
        assert json.loads(result)["text"] == "hello\u2014world\u201cfoo\u201d"

    def test_already_valid_json_passthrough(self):
        body = b'{"text": "hello\\\\nworld"}'
        result = sanitize_if_needed(body)
        assert result == body

    def test_unicode_emoji(self):
        raw = '{\n  "text": "hello \U0001f44d world"\n}'
        result = escape_control_chars(raw)
        assert json.loads(result)["text"] == "hello \U0001f44d world"

    def test_multiline_jd(self):
        raw = '{\n  "job_description_text": "' + CRITICAL_CARE_TEXT + '"\n}'
        result = escape_control_chars(raw)
        parsed = json.loads(result)
        assert "stabilization." in parsed["job_description_text"]
        assert "\n\n" in parsed["job_description_text"]

    def test_ampersand(self):
        raw = '{"text": "hospital & acute-care"}'
        assert json.loads(escape_control_chars(raw))["text"] == "hospital & acute-care"


import json


class TestMiddlewareIntegration:
    def test_normal_json_still_works(self):
        resp = client.post("/ai/parse-job-description", json={
            "job_description_text": "Simple job description for a doctor."
        })
        assert resp.status_code == 200

    def test_multiline_jd_with_literal_newlines(self):
        body = (
            b'{\n  "job_description_text": "'
            b'We operate in the hospital & acute-care healthcare sector.\n\n'
            b'Role & Responsibilities\n\n'
            b'Provide direct clinical care to critically ill patients."\n}'
        )
        resp = client.post(
            "/ai/parse-job-description",
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_multiline_jd_with_tabs(self):
        body = (
            b'{\n  "job_description_text": "'
            b'Required skills:\tPOCUS\tECG\tVentilator management"\n}'
        )
        resp = client.post(
            "/ai/parse-job-description",
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_multiline_jd_with_carriage_returns(self):
        body = (
            b'{\r\n  "job_description_text": "'
            b'We operate in the hospital sector.\r\n'
            b'Role: Emergency Physician"\r\n}'
        )
        resp = client.post(
            "/ai/parse-job-description",
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_long_multiline_jd(self):
        body = b'{\n  "job_description_text": "' + CRITICAL_CARE_TEXT.encode() + b'"\n}'
        resp = client.post(
            "/ai/parse-job-description",
            content=body,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text[:200]}"

    def test_non_json_content_type(self):
        resp = client.post(
            "/ai/parse-job-description",
            content="simple text that is not json",
            headers={"Content-Type": "text/plain"},
        )
        assert resp.status_code == 422

    def test_empty_body_returns_422(self):
        resp = client.post(
            "/ai/parse-job-description",
            content=b"",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422
