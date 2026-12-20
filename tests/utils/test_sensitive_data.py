from urllib.parse import parse_qsl, urlsplit

import pytest

from tests.utils.sensitive_data import redact_header_value, sanitize_body, sanitize_url


def test_sanitize_body_redacts_json_sensitive_fields() -> None:
    raw_body = '{"email":"user@example.com","password":"secret","card":{"cardNumber":"4242","securityCode":123}}'

    sanitized_body = sanitize_body(raw_body)

    assert "secret" not in sanitized_body
    assert "4242" not in sanitized_body
    assert "user@example.com" not in sanitized_body
    assert sanitized_body.count("<redacted>") >= 3


def test_sanitize_body_redacts_form_sensitive_fields() -> None:
    raw_body = "email=user@example.com&password=secret&movieId=42"

    sanitized_body = sanitize_body(raw_body)
    fields = dict(parse_qsl(sanitized_body, keep_blank_values=True))

    assert fields["email"] == "<redacted>"
    assert fields["password"] == "<redacted>"
    assert fields["movieId"] == "42"


def test_sanitize_url_redacts_sensitive_query_fields() -> None:
    raw_url = "https://example.test/login?email=user@example.com&password=secret&page=1"

    sanitized_url = sanitize_url(raw_url)
    query = dict(parse_qsl(urlsplit(sanitized_url).query, keep_blank_values=True))

    assert query["email"] == "<redacted>"
    assert query["password"] == "<redacted>"
    assert query["page"] == "1"


def test_sanitize_body_leaves_plain_text_unchanged() -> None:
    body = "upstream service is unavailable"

    assert sanitize_body(body) == body


def test_sanitize_url_redacts_token_query_parameter() -> None:
    sanitized_url = sanitize_url("https://example.test/confirm?token=raw-token&page=1")

    assert "raw-token" not in sanitized_url
    assert "page=1" in sanitized_url


@pytest.mark.parametrize("separator", ["@", "%40"])
def test_sanitize_url_redacts_email_path_segment(separator: str) -> None:
    url = f"https://example.test/user/alice{separator}example.com/profile?page=2"
    assert sanitize_url(url) == "https://example.test/user/<redacted>/profile?page=2"


@pytest.mark.parametrize(
    ("header", "value", "expected"),
    [
        ("Authorization", "Bearer raw-access-token", "Bearer <redacted>"),
        ("Cookie", "refresh_token=raw-refresh-token", "<redacted>"),
        ("Set-Cookie", "refresh_token=raw-refresh-token; HttpOnly", "<redacted>"),
        ("X-Api-Key", "raw-key", "<redacted>"),
        ("Content-Type", "application/json", "application/json"),
    ],
)
def test_redact_header_value_hides_credentials(header: str, value: str, expected: str) -> None:
    assert redact_header_value(header, value) == expected
