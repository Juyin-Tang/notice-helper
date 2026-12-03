from flask import Flask

app = Flask(__name__)


@app.get("/")
def index():
    return "Hei! Notice Helper is running."