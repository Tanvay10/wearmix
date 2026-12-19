"""Verification email template: subject, escaping, link, expiry, fallback."""

from app.models.user import User
from app.services.email_verification import build_verification_email, verification_link


def _user(display_name: str = "Asha", email: str = "asha@example.com") -> User:
    return User(display_name=display_name, email=email)


def test_subject_and_recipient():
    message = build_verification_email(_user(), "tok-123")
    assert message.to == "asha@example.com"
    assert "Verify your email address" in message.subject
    assert "Wearmix" in message.subject


def test_html_contains_link_expiry_and_fallback():
    message = build_verification_email(_user(), "tok-123")
    link = verification_link("tok-123")
    html = message.html_body
    assert link in html
    # CTA plus the visible fallback link (same URL twice).
    assert html.count(link) >= 2
    assert "Verify email address" in html
    assert "24 hours" in html
    assert "expires on" in html
    assert "Wearmix" in html


def test_text_body_has_link_and_expiry():
    message = build_verification_email(_user(), "tok-123")
    text = message.text_body
    assert verification_link("tok-123") in text
    assert "24 hours" in text
    assert "ignore" in text.lower()


def test_display_name_and_email_are_html_escaped():
    message = build_verification_email(
        _user(display_name='<script>alert("x")</script>', email="a&b@example.com"),
        "tok-123",
    )
    html = message.html_body
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "a&amp;b@example.com" in html
