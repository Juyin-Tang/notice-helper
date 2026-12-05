"""Talk to a large language model (LLM)."""

import os
import json
import requests

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-flash-lite-latest"

SYSTEM_PROMPT = """You help students at Metropolia University of Applied Sciences \
in Helsinki understand messages from school (e-mails, Moodle announcements, letters). \
The message can be in Finnish or in English.

Answer ONLY with a JSON object, no other text, with exactly these keys:

"action_items": a list of things the student must do, the most urgent first. \
Each item is an object {{"task": "...", "deadline": "..."}}. Write the task in {language}. \
Copy the deadline exactly as written in the message (for example "13.12.2026 klo 23.59"). \
Use null if there is no deadline.
"summary": 2-3 short sentences in {language} that explain what the message is about.
"key_terms": only if the message is in Finnish: up to 6 Finnish words from the message \
that are worth learning. Each item is {{"finnish": "word as it appears", \
"base_form": "dictionary form", "meaning": "meaning in {language}"}}. \
If the message is in English, use an empty list.
"reply_draft": if the message expects an answer, an object {{"text": "a short polite \
reply in the same language as the message", "translation": "the same reply in {language}"}}. \
Otherwise null.
"warnings": a list of short strings in {language} about anything unclear. \
Empty list if nothing is unclear.

Rules: never invent dates, places or facts that are not in the message. \
Do not add general advice. \
Keep placeholders such as [EMAIL_1] or [PHONE_1] exactly as they are."""


class LLMError(Exception):
    """Something went wrong while talking to the AI service."""


def call_llm(messages):
    """Send the messages to the chat API and return the model's text."""
    base_url = os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)
    api_key = os.getenv("LLM_API_KEY")
    try:
        response = requests.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": messages, "temperature": 0.2},
            timeout=60,
        )
    except requests.RequestException as error:
        raise LLMError("Could not reach the AI service. Check your internet connection.") from error
    if response.status_code in (401, 403):
        raise LLMError("The AI service rejected the API key. Check LLM_API_KEY in your .env file.")
    if response.status_code == 429:
        raise LLMError("Too many requests to the AI service. Wait a minute and try again.")
    if response.status_code == 503:
        raise LLMError("The AI service is busy right now. Please try again in a minute.")
    if not response.ok:
        raise LLMError(f"The AI service returned an error ({response.status_code}).")
    try:
        return response.json()["choices"][0]["message"]["content"]
    
    except (ValueError,KeyError, TypeError, IndexError) as error:
        raise LLMError("The AI service sent an answer in an unexpected format.") from error

def parse_json(raw_answer):
    """Turn the model's text into a dict.

    Models sometimes wrap JSON in ```json ... ``` or add a sentence before it,
    so we cut out the part between the first "{" and the last "}".
    """
    start = raw_answer.find("{")
    end = raw_answer.rfind("}")
    if start == -1 or end == -1:
        raise LLMError("The AI answer did not contain JSON. Please try again.")
    try:
        data = json.loads(raw_answer[start : end + 1])
    except json.JSONDecodeError as error:
        raise LLMError("The AI answer was not valid JSON. Please try again.") from error
    if not isinstance(data, dict):
        raise LLMError("The AI answer had the wrong shape. Please try again.")
    return data

def normalise(data):
    """Make sure every field exists and has the right type.

    The model does not always follow instructions, so the web page must
    never trust its answer blindly.
    """
    action_items = []
    for item in data.get("action_items") or []:
        if isinstance(item, dict) and item.get("task"):
            deadline = item.get("deadline")
            action_items.append(
                {"task": str(item["task"]), "deadline": str(deadline) if deadline is not None else None}
            )

    key_terms = []
    for item in data.get("key_terms") or []:
        if isinstance(item, dict) and item.get("finnish"):
            key_terms.append(
                {
                    "finnish": str(item["finnish"]),
                    "base_form": str(item.get("base_form") or item["finnish"]),
                    "meaning": str(item.get("meaning") or ""),
                }
            )
    reply = data.get("reply_draft")

    if isinstance(reply, dict) and reply.get("text"):
        reply = {
            "text": str(reply["text"]),
            "translation": str(reply.get("translation") or ""),
            }
    else:
        reply = None
    warnings = [str(w) for w in data.get("warnings") or [] if w]

    return {
        "summary": str(data.get("summary") or ""),
        "action_items": action_items,
        "key_terms": key_terms[:6],
        "reply_draft": reply,
        "warnings": warnings,
    }

def is_demo_mode():
    """Demo mode is on when there is no API key."""
    return not os.getenv("LLM_API_KEY")

def demo_answer():
    """Return a fixed example answer, so the app works without an API key."""
    return {
        "summary": (
            "Registration for spring 2027 courses closes on Sunday 13.12.2026 at 23.59. "
            "You must also register as attending for the spring term by 31.12.2026, "
            "or your right to study may end."
        ),
        "action_items": [
            {"task": "Register for your spring 2027 courses in OMA", "deadline": "13.12.2026 klo 23.59"},
            {"task": "Register as attending for the spring term", "deadline": "31.12.2026"},
        ],
        "key_terms": [
            {"finnish": "ilmoittautuminen", "base_form": "ilmoittautuminen", "meaning": "registration"},
            {"finnish": "opintojaksoille", "base_form": "opintojakso", "meaning": "course"},
            {"finnish": "päättyy", "base_form": "päättyä", "meaning": "to end"},
            {"finnish": "viimeistään", "base_form": "viimeistään", "meaning": "at the latest"},
            {"finnish": "läsnäoloilmoittautuminen", "base_form": "läsnäoloilmoittautuminen", "meaning": "registration as attending"},
            {"finnish": "opiskeluoikeutesi", "base_form": "opiskeluoikeus", "meaning": "right to study"},
        ],
        "reply_draft": None,
        "warnings": [
            "Demo mode: this is a fixed example answer for the 'Course registration' sample. "
            "Add LLM_API_KEY to your .env file to explain your own messages."
        ],
    }

def explain_notice(text, language):
    """Ask the LLM to explain one school message and return a clean dict."""
    if is_demo_mode():
        return demo_answer()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(language=language)},
        {"role": "user", "content": text},
    ]
    raw_answer = call_llm(messages)
    data=parse_json(raw_answer)
    return normalise(data)
    