# Notice Helper

Paste a message from school. See what you need to do and by when, in your own language.

![Notice Helper explaining a Finnish course registration message](screenshots/02-finnish-notice.png)

## The problem

Students at Metropolia get many messages from school: e-mails, Moodle announcements, letters.
Many of them are in Finnish, and the important part is often one sentence in the middle:
*register by 13.12.2026 klo 23.59*, *empty your locker before 22.12.*
For international students who do not read Finnish well, it is easy to miss a deadline
or to spend a long time with a translator just to find out whether they need to do anything.

Notice Helper reads the message and answers the question a student really has:
**What do I need to do, and by when?**

## What it does

- **To-do list with deadlines.** Every task the student must do, with the deadline copied
  exactly from the message, so it can be found in the original.
- **Short summary** in the student's language (8 languages, for example English,
  Chinese, Ukrainian, Vietnamese).
- **Finnish and English messages.** For Finnish messages it also lists a few
  **Finnish words** from the message with their dictionary form and meaning.
- **Reply draft** when the message expects an answer, with a translation.
- **Checks:** the AI points out unclear things, for example a date without a year.
- **Privacy:** e-mail addresses and phone numbers are replaced with placeholders
  before the text is sent to the AI, and put back afterwards.
- **Demo mode:** works without an API key, using a fixed example answer.

| Reply draft | Explained in Chinese | Mobile |
| --- | --- | --- |
| ![Reply draft](screenshots/03-reply-draft.png) | ![Explained in Chinese](screenshots/06-explained-in-chinese.png) | ![Mobile view](screenshots/04-mobile.png) |

| Start page | Clear error messages |
| --- | --- |
| ![Start page](screenshots/01-homepage.png) | ![Error message](screenshots/05-error.png) |

## How it works

```
Browser (static/app.js)
  │  POST /api/explain  {"text": "...", "language": "English"}
  ▼
Flask (app.py)
  1. check the input (not empty, max 4000 characters, language from the list)
  2. privacy.py   mask()     e-mails and phone numbers → [EMAIL_1], [PHONE_1]
  3. llm.py       explain_notice()
                    → call_llm()    any OpenAI-compatible chat API
                    → parse_json()  find the JSON in the model's answer
                    → normalise()   fill missing fields, drop broken items
  4. privacy.py   restore()  put the real e-mails and phone numbers back
  ▼
JSON answer → the page shows the cards
```

The model is asked to answer only with JSON in a fixed shape.
The app never trusts that answer blindly: `normalise()` makes sure every field exists
and has the right type, so the page always gets data it can show.

## Run it

Requires Python 3.10 or newer.

```bash
git clone https://github.com/Juyin-Tang/notice-helper.git
cd notice-helper
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app app run --debug --port 5001
```

Open http://127.0.0.1:5001

**Without an API key** the app runs in demo mode and shows a fixed example answer.
To use a real model, put a key in `.env`. A free key from
[Groq](https://console.groq.com/keys) is enough.

The app works with any OpenAI-compatible chat API. Set these in `.env`:

| Variable | Example |
| --- | --- |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | `openai/gpt-oss-120b` |
| `LLM_API_KEY` | your key |

> **macOS:** port 5000 is used by AirPlay Receiver and answers with `403 Forbidden`.
> That is why the command above uses port 5001.

## Tests

```bash
python -m pytest
```

33 tests, no network, under a second. A fake AI replaces the real one, so the tests are
fast, free and give the same result every time. They cover the privacy masking,
the cleaning of AI answers, error messages, input checks and the whole `/api/explain` flow.
The most important one checks that **the AI never receives the real e-mail address**.

## Evaluation of the real model

The tests check my code. `evaluate.py` checks the real model (`openai/gpt-oss-120b` on Groq)
on 8 messages where I know the correct answer, each sent twice:
the 3 samples, a meeting question, a message that needs no action,
a message with an e-mail, a phone number and no year, and 2 English messages.

```bash
python evaluate.py
```

| Check | Result |
| --- | --- |
| Expected deadlines found | 16 / 16 |
| Deadlines copied exactly from the message | 19 / 19 |
| Tasks invented for a message that needs no action | 0 |
| Finnish words that really appear in the message | 63 / 67 |
| Words listed for English messages (should be 0) | 0 |
| Reply draft given only when needed | 16 / 16 |
| Messages with the same deadlines in every run | 7 / 8 |

What this shows:

- **Tasks and deadlines were reliable** on this set. That is why they are the main feature.
- **The Finnish word list is the weak part.** Some words were given in their dictionary form
  instead of as written, and in another run the model misspelled long words
  (`kevättlukukauden` instead of `kevätlukukauden`).
- **The evaluation has blind spots.** It checks that a word appears in the message, but not
  whether the dictionary form is right. For example `mennessä` ("by") was given the base form
  `mennä` ("to go"), and the check could not see it.
- 8 messages is a small set. The numbers show tendencies, not proof.

Full results: [evaluation/results.md](evaluation/results.md).
All my test findings and decisions: [notes.md](notes.md).

## Design decisions

- **Less Finnish learning, more "what do I need to do".** The first version explained Finnish
  school messages, but while building it I noticed it was focusing too much on learning Finnish.
  I changed the direction, because every student first needs to know what to do and by when,
  whether the message is in Finnish or English. The word list stayed as a small extra.
- **Deadlines are copied, not rewritten.** The AI must copy each deadline exactly from the
  message. Then the student can find it in the original, and the AI cannot quietly change a date
  or add a year. If the year is missing, the AI adds a warning instead of guessing.
- **The page never trusts the AI.** Text from the AI is always shown with `textContent`,
  never as HTML. Missing or broken fields are fixed in `normalise()`.
- **Every error reaches the user** as a clear message: empty or too long text,
  AI service problems (busy, rate limit, wrong key), and a server that cannot be reached.
- **Privacy by design.** Metropolia's AI guidelines say not to put personal data into AI
  services. E-mail addresses and phone numbers never leave the server.
- **The language is checked against a list.** The chosen language is put into the system prompt,
  so only the 8 listed values are accepted. This blocks prompt injection through that field.

## Limitations

- Names, student numbers and addresses are not masked. Unusual phone number formats may be missed.
- Deadlines stay in the original language, for example `perjantaihin mennessä`.
  This keeps them exact, but a student who does not read Finnish may not understand them.
- Reply drafts sometimes accept an invitation for the student. The page marks them as drafts.
- The demo answer is in English only.

## Next steps

- Show each deadline in the original **and** explained in the student's language.
- Keep only Finnish words that really appear in the message (a few lines of code).
- Check dictionary forms with a Finnish morphology tool such as UralicNLP instead of the LLM.
- Mask names, and add a calendar export (.ics) for deadlines.

## How I used AI

I wrote the application code myself and used an AI assistant (Claude) to review my code,
find bugs and explain fixes. Based on my ideas about what to test, it also helped generate
the automated tests and `evaluate.py`, which I ran and used to make decisions.

## Project structure

```
app.py            Flask app: the page and /api/explain
llm.py            prompt, API call, JSON parsing, cleaning, demo mode
privacy.py        mask and restore e-mails and phone numbers
samples.py        three example messages
templates/        index.html
static/           app.js (browser logic), style.css
tests/            automated tests (pytest)
evaluate.py       evaluation of the real model
evaluation/       evaluation results and raw answers
notes.md          development notes: test findings, problems, decisions
```
