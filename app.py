"""Notice Helper: a small web app that explains school messages."""
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

from llm import LLMError, explain_notice, is_demo_mode
from privacy import mask, restore
from samples import SAMPLES

load_dotenv()

MAX_CHARS = 4000
LANGUAGES = ["English", 
             "Chinese (Simplified)", 
             "Chinese (Traditional)", 
             "Ukrainian", 
             "Russian", 
             "Vietnamese", 
             "Spanish", 
             "French"]

app = Flask(__name__)


@app.get("/")
def index():
    return render_template(
        "index.html",
        max_chars=MAX_CHARS,
        samples=SAMPLES,
        languages=LANGUAGES,
        demo=is_demo_mode(),
        )


@app.post("/api/explain")
def api_explain():
    data = request.get_json(silent=True) or {}
    text = str(data.get("text") or "").strip()
    language = data.get("language") or "English"

    if not text:
        return jsonify({"error": "Please paste a message first."}), 400
    if len(text) > MAX_CHARS:
        return jsonify({"error": f"Message is too long (max {MAX_CHARS} characters)."}), 400
    if language not in LANGUAGES:
        return jsonify({"error": "Please choose a language from the list."}), 400
    masked_text, replacements = mask(text)
    try:
        answer = explain_notice(masked_text, language)
    except LLMError as error:
        return jsonify({"error": str(error)}), 502

    answer=restore(answer, replacements)
    answer["masked_count"]= len(replacements)
    answer["demo"]=is_demo_mode()
    return jsonify(answer)