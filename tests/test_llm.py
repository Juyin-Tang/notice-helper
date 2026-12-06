"""Tests for llm.py, without calling the real AI service."""

import json

import pytest

import llm
from llm import LLMError, normalise, parse_json

GOOD_ANSWER = {
    "summary": "Register by 7.12.",
    "action_items": [{"task": "Register in Moodle", "deadline": "7.12."}],
    "key_terms": [{"finnish": "Ilmoittaudu", "base_form": "ilmoittautua", "meaning": "register"}],
    "reply_draft": None,
    "warnings": ["The year is not given."],
}


# ---- parse_json ----

def test_parse_json_finds_json_inside_extra_text():
    raw = 'Here is the answer:\n```json\n{"summary": "Hi"}\n```'
    assert parse_json(raw) == {"summary": "Hi"}


def test_parse_json_without_json_raises_llm_error():
    with pytest.raises(LLMError):
        parse_json("Sorry, I cannot help with that.")


def test_parse_json_with_broken_json_raises_llm_error():
    with pytest.raises(LLMError):
        parse_json('{"summary": "Hi",}')


# ---- normalise ----

def test_normalise_fills_missing_fields():
    assert normalise({}) == {
        "summary": "",
        "action_items": [],
        "key_terms": [],
        "reply_draft": None,
        "warnings": [],
    }


def test_normalise_drops_broken_action_items():
    data = {"action_items": ["do something", {"deadline": "7.12."}, {"task": "Register", "deadline": 7}]}
    assert normalise(data)["action_items"] == [{"task": "Register", "deadline": "7"}]


def test_normalise_keeps_at_most_six_words():
    data = {"key_terms": [{"finnish": f"sana{i}", "meaning": "word"} for i in range(8)]}
    terms = normalise(data)["key_terms"]
    assert len(terms) == 6
    assert terms[0]["base_form"] == "sana0"


def test_normalise_drops_reply_without_text():
    assert normalise({"reply_draft": {"translation": "Thanks"}})["reply_draft"] is None


def test_normalise_keeps_a_good_answer_unchanged():
    assert normalise(GOOD_ANSWER) == GOOD_ANSWER


# ---- demo mode ----

def test_demo_mode_without_api_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    answer = llm.explain_notice("Hei!", "English")
    assert answer["action_items"][0]["deadline"] == "13.12.2026 klo 23.59"
    assert "Demo mode" in answer["warnings"][0]


def test_demo_answer_is_a_new_dict_every_time():
    first = llm.demo_answer()
    first["warnings"].append("changed")
    assert len(llm.demo_answer()["warnings"]) == 1


# ---- explain_notice with a fake AI ----

def test_explain_notice_sends_prompt_and_cleans_answer(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    sent = {}

    def fake_call_llm(messages):
        sent["messages"] = messages
        return "Sure! " + json.dumps(GOOD_ANSWER)

    monkeypatch.setattr(llm, "call_llm", fake_call_llm)
    answer = llm.explain_notice("Ilmoittaudu 7.12. mennessä.", "Spanish")

    assert answer == GOOD_ANSWER
    assert "Spanish" in sent["messages"][0]["content"]
    assert sent["messages"][1] == {"role": "user", "content": "Ilmoittaudu 7.12. mennessä."}


# ---- call_llm error messages ----

class FakeResponse:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("not JSON")
        return self._body


@pytest.mark.parametrize(
    "status, expected",
    [
        (401, "rejected the API key"),
        (429, "Too many requests"),
        (503, "busy"),
        (500, "(500)"),
    ],
)
def test_call_llm_turns_status_codes_into_clear_errors(monkeypatch, status, expected):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(llm.requests, "post", lambda *args, **kwargs: FakeResponse(status))
    with pytest.raises(LLMError, match=expected):
        llm.call_llm([{"role": "user", "content": "Hei"}])


def test_call_llm_returns_the_model_text(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    body = {"choices": [{"message": {"content": "Hello"}}]}
    monkeypatch.setattr(llm.requests, "post", lambda *args, **kwargs: FakeResponse(200, body))
    assert llm.call_llm([{"role": "user", "content": "Hei"}]) == "Hello"
