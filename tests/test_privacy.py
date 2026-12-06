"""Tests for privacy.py: hiding and restoring e-mails and phone numbers."""

from privacy import mask, restore
from samples import SAMPLES


def test_mask_hides_email_and_phone():
    masked, replacements = mask(SAMPLES[0]["text"])
    assert "opintotoimisto@esimerkki.fi" not in masked
    assert "040 123 4567" not in masked
    assert "[EMAIL_1]" in masked
    assert "[PHONE_1]" in masked
    assert replacements == {
        "[EMAIL_1]": "opintotoimisto@esimerkki.fi",
        "[PHONE_1]": "040 123 4567",
    }


def test_mask_keeps_dates_and_times():
    masked, _ = mask(SAMPLES[0]["text"])
    assert "13.12.2026 klo 23.59" in masked
    assert "31.12.2026" in masked


def test_same_email_twice_gets_one_placeholder():
    masked, replacements = mask("Mail a@b.fi. Again: a@b.fi.")
    assert masked == "Mail [EMAIL_1]. Again: [EMAIL_1]."
    assert replacements == {"[EMAIL_1]": "a@b.fi"}


def test_international_phone_number():
    masked, replacements = mask("Call +358 40 765 4321 today.")
    assert masked == "Call [PHONE_1] today."
    assert replacements["[PHONE_1]"] == "+358 40 765 4321"


def test_text_without_personal_data_is_unchanged():
    text = "No personal data here. Deadline 31.12.2026."
    assert mask(text) == (text, {})


def test_restore_works_inside_nested_answer():
    answer = {
        "summary": "Contact [EMAIL_1].",
        "action_items": [{"task": "Call [PHONE_1]", "deadline": None}],
        "reply_draft": None,
    }
    replacements = {"[EMAIL_1]": "a@b.fi", "[PHONE_1]": "040 123 4567"}
    assert restore(answer, replacements) == {
        "summary": "Contact a@b.fi.",
        "action_items": [{"task": "Call 040 123 4567", "deadline": None}],
        "reply_draft": None,
    }
