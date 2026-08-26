import pytest

from app.text import header_address, header_safe, mask_email, sanitize_message


def test_header_safe_folds_newlines_and_control_chars() -> None:
    assert header_safe("Awaria\r\nBcc: x@y.z") == "Awaria Bcc: x@y.z"
    assert header_safe("a\x00b\x7fc") == "abc"
    assert header_safe("  spacje   w   środku  ") == "spacje w środku"


def test_header_address_accepts_exactly_one_address() -> None:
    assert header_address(" jan.nowak@example.com ") == "jan.nowak@example.com"

    for smuggled in ("a@b.com\nBcc: c@d.com", "a@b.com, c@d.com", "<a@b.com>", "a@b"):
        with pytest.raises(ValueError, match="single e-mail address"):
            header_address(smuggled)


def test_sanitize_message_keeps_text_but_drops_control_characters() -> None:
    assert sanitize_message("Linia\r\n\r\n\r\n\r\nDruga\x07") == "Linia\n\nDruga"


def test_sanitize_message_leaves_nothing_when_there_is_no_readable_text() -> None:
    assert sanitize_message(" \x01\x02\n\t ") == ""


def test_mask_email_keeps_only_the_domain_readable() -> None:
    assert mask_email("jan.nowak@example.com") == "j********@example.com"
    assert mask_email("a@example.com") == "a*@example.com"
    assert mask_email("garbage") == "***"
