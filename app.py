from flask import Flask, render_template
from samples import SAMPLES

MAX_CHARS = 4000
LANGUAGES = ["English", "Chinese(simplified)", "Chinese(traditional)", "Ukrainian", "Russian", "Vietnamese", "Spanish", "French"]

app = Flask(__name__)




@app.get("/")
def index():
    return render_template(
        "index.html", 
        max_chars=MAX_CHARS, 
        samples=SAMPLES, 
        languages=LANGUAGES,
        demo=True,
        )