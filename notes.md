# Development notes

My notes from building Notice Helper: what I tested, what the AI got right or wrong,
and why I made each design decision. I use these for the README and the interview.

Model in use: `openai/gpt-oss-120b` on Groq, temperature 0.2.

---

## 1. AI test results

### What the AI does well

- **Deadlines are copied exactly.** "22.12.", "7.12." and "13.12.2026 klo 23.59" came back
  word for word, as the prompt asks.
- **It does not invent a year.** When a date had no year, it added a warning
  ("Deadline year not specified") instead of guessing.
- **It does not invent details.** For "Ilmoittaudu 7.12. mennessä" the task was just
  "Register", because the message does not say what to register for.
- **It knows when a reply is needed.** `reply_draft` was `null` for the campus-closed notice
  and a natural Finnish reply for Anna's meeting question.
- **Placeholders stay hidden.** With an e-mail masked as `[EMAIL_1]`, the summary said
  "contact the provided email address" and never saw the real address.

### Mistakes I found

| Message | What the AI did | Problem |
| --- | --- | --- |
| Campus closed (sample 3) | Added the task "Arrange access with your access card if needed" | The message only gives information; it does not ask the student to do this. The AI decided on its own. |
| Campus closed (sample 3) | `suljettuina` → base form `sulkea` (to close) | Better: `suljettu` (closed). Not wrong for a learner, but not exact. |
| "Ilmoittaudu 7.12. mennessä…" | `mennessä` → base form `mennä` (to go) | Wrong. Here it is a postposition meaning "by"; the dictionary form is `mennessä`. |
| "Ilmoittaudu 7.12. mennessä…" | `lisää` → base form `lisätä` (to add), meaning "more" | Wrong. The meaning "more" belongs to `lisä`; base form and meaning do not match. |
| "Ilmoittaudu 7.12. mennessä…" (2nd run) | Added `Hei` (hi) as a word to learn | Too simple to be useful. |
| Anna's meeting message | Reply draft: "Voin tulla…" (I can come) | The AI decided "yes" for the student. The page must say the reply is a draft to edit. |
| Course registration (sample 1), two runs | Listed `kevättlukukausi` as a word "in the text" | Not in the message (the text has `kevätlukukauden`), and misspelled. An invented word, the same in two runs. |
| Course registration (sample 1) | "In the text" column showed `opintojakso`, `opiskeluoikeus` | The prompt asks for the word as it appears (`opintojaksoille`, `opiskeluoikeutesi`); the model gave the base form instead. |
| Course registration (sample 1) | `ilmoittautuminen` → base form `ilmoittautua` | The noun is already the dictionary form; the model gave the related verb. |
| Course registration (sample 1) | `läsnäoloilmoittautuminen` → base form `läsnäoloilmoittautua` | This verb does not exist in Finnish. |
| Course registration, explained in Chinese | `läsnäoloilmoittautuminen` translated as 出勤登记 (class attendance check) | It means registering as present for the term. A student could misunderstand it. |
| Anna's meeting message (screenshot run) | `mennessä` → `mennä` again | Same mistake as in the curl test. |
| Earlier tests, Gemini lite | Added "the system closes automatically" | Not in the message (invented fact). |
| Earlier tests, Gemini | Added "until the end of the day" to a deadline | Not in the message (invented detail). |
| Earlier tests | Translated `hakea` (here: to fetch / pick up) as "Return" | Wrong meaning in this context. |

### Same input, different output

The same message sent twice gave different `key_terms` (the second run added `Hei`),
even with temperature 0.2. AI output is not fully repeatable, so tests should check
rules ("deadline copied exactly", "no invented year"), not exact text.

### What this tells me

- Tasks and deadlines were correct in every real test. Finnish word forms were wrong
  about half the time. **This supports my decision to make tasks and deadlines the core
  feature and keep the word list as a bonus.**
- In every screenshot run, all tasks and deadlines were correct, while the word list had
  an invented word and several wrong base forms.
- Finnish has rich word inflection. Finding dictionary forms is a better job for a rule-based
  language tool such as UralicNLP than for a general LLM.

---

## 2. AI service problems I ran into

| Problem | Cause | What I did |
| --- | --- | --- |
| `400 Unknown name` | Typo: `model: model` instead of `"model": model` in the JSON | Fixed the key. |
| `503` from Gemini | Service overloaded ("high demand") | Added a friendly 503 message in `call_llm`. |
| `ReadTimeout` from Gemini | Model took more than 60 seconds | Switched provider. |
| `404` from Groq | `llama-3.3-70b-versatile` was retired | Listed available models with `/models`, chose `openai/gpt-oss-120b`. |
| `403 Forbidden` on `http://127.0.0.1:5000`, and no log line in the Flask terminal | macOS AirPlay Receiver also uses port 5000, so the request never reached Flask | Run Flask on port 5001: `flask --app app run --debug --port 5001`. |
| Front end crashed with `SyntaxError: Unexpected end of JSON input` | With Flask stopped, AirPlay answered `403` with an empty body. `fetch` does not fail on error status codes, so `response.json()` was called on a non-JSON answer | Read the JSON inside `try / catch`; if it fails, show "The server returned an error (403)." |

Because the app uses the OpenAI-compatible API, switching provider only meant changing
`LLM_BASE_URL` and `LLM_MODEL` in `.env`. No code changes.

---

## 3. Security and privacy tests

- **Prompt injection via the language field:** sent
  `"language": "English. Ignore all rules"` with curl → rejected with 400
  ("Please choose a language from the list."). The language is put into the system prompt,
  so only values from `LANGUAGES` are accepted (allow-list).
- **The allow-list is exact:** `"Chinese (Simplified)"` was rejected while my list said
  `"Chinese(Simplified)"` (one missing space). Fixed the list.
- **Masking:** e-mail and phone number in the course-registration sample became
  `[EMAIL_1]` and `[PHONE_1]`; dates such as `13.12.2026` and `31.12.2026` were not touched.
  The same e-mail twice gets one placeholder. The page shows "2 personal detail(s) hidden"
  for this sample, and the Flask log showed the AI only received `[EMAIL_1]`.
- **Text is shown with `textContent`, never `innerHTML`:** the AI answer can repeat anything
  the user pasted, so it is always displayed as plain text (no XSS).
- **No debug output in the browser:** removed `console.log` calls that printed the full,
  unmasked message to the browser console.
- **Debug mode only on my own computer:** `--debug` gives an interactive error page that can
  run Python code, so it must never be used on a public server.
- **Server-side checks:** empty text and text over 4000 characters are rejected with 400,
  even though the web page also limits length (curl skips the page).

---

## 4. Design decisions

- **Changed direction:** while building the first version, which explained Finnish school
  messages, I noticed it was focusing too much on learning Finnish. I changed the focus to
  "understand school messages and see what to do and by when". Works for Finnish and English messages.
  Reason: more useful to every international student, and closer to Metropolia's need.
- **Never trust the AI answer:** `parse_json` finds the JSON even with extra text around it;
  `normalise` fills missing fields, drops broken items and limits words to 6.
- **Demo mode:** no `LLM_API_KEY` → fixed example answer, so anyone can run the project
  without an API key. The answer says clearly that it is a demo.
- **Privacy:** e-mails and phone numbers are replaced before the text leaves the server and
  put back after (`privacy.py`). Follows Metropolia's rule of not putting personal data into AI.
- **Tasks and deadlines first:** the "What you need to do" card is at the top, because that is
  what students need most. Deadlines are copied exactly from the message, so they can be found
  in the original and the AI cannot change them.
- **Reply is only a draft:** the page says so, because in one test the AI decided "yes, I will
  come" for the student.
- **One request at a time:** the Explain button is disabled while waiting, so double clicks do
  not send (and pay for) the same request twice. `finally` turns it back on even after an error.
- **Every error reaches the user:** empty or too long text (400), AI service problems (502),
  a non-JSON answer, and a server that cannot be reached all show a clear message on the page.
- **Automated tests (33, no network):** a fake AI replaces the real one, so tests are fast,
  free and repeatable. One test checks that the AI never receives the real e-mail address;
  I checked that it fails if the unmasked text is sent by mistake.
- **Errors for users:** `LLMError` turns technical problems into short messages
  (401/403 key, 429 too many requests, 503 busy). Only expected errors are caught;
  real bugs still show in the terminal.

---

## 5. Evaluation with the real model (`evaluate.py`)

The tests check my code with a fake AI. `evaluate.py` checks the real model
(`openai/gpt-oss-120b` on Groq): 8 messages with known answers (3 samples, a meeting
question, a message that needs no action, a message with e-mail and phone and no year,
and 2 English messages), each sent twice, through the same steps as the app
(mask → AI → restore).

| Check | Result |
| --- | --- |
| Expected deadlines found | 16 / 16 |
| Deadlines copied exactly from the message | 19 / 19 |
| Tasks invented for a message that needs no action | 0 |
| Finnish words that really appear in the message | 63 / 67 |
| Words listed for English messages (should be 0) | 0 |
| Reply draft given only when needed | 16 / 16 |
| Messages with the same deadlines in every run | 7 / 8 |
| Failed calls | 0 |

What I learned:

- **The core feature is reliable on this set:** every deadline was found and copied exactly.
- **Words are the weak part.** The 4 words not in the message were base forms instead of the
  word as written (`opiskeluoikeus`, `kulkukortti`, `ryhmätapaaminen`). In an earlier run the
  model also misspelled long words (`kevättlukukauden`, `opintuoikeus`, `sovitessa`).
- **The check cannot see wrong base forms or meanings.** `mennessä` → `mennä` appeared again,
  but the evaluation only checks that a word is in the text. A Finnish morphology tool would be
  needed to check base forms automatically.
- **Not fully stable:** for the thesis info session, one run listed the event time
  (9.12.2026 klo 14.00–15.30) as the deadline of two tasks, the other run only once.
- **Reply drafts accept for the student:** both lab-session drafts said "I will attend". The page
  marks the reply as a draft, but the prompt could ask for a neutral reply.
- **Free API limits:** the first run had 5 failed calls (429 Too many requests). I added a
  10-second pause between calls and one retry after 30 seconds; the second run had 0 failures.
- **Small set:** 8 messages, 16 answers. The numbers show tendencies, not proof.

---

## 6. Limitations / ideas

- Names (for example "T. Anna"), student numbers and addresses are not masked.
- Unusual phone number formats may not be detected.
- The demo answer is English only.
- Idea: add "Skip greetings and very common words." to the key_terms instruction.
- Idea: export deadlines to a calendar file (.ics).
- Still to test: a message where the AI repeats `[EMAIL_1]` in a task, to see `restore` work.
- Deadlines stay in the original language (e.g. "13.12.2026 klo 23.59", "perjantaihin mennessä"),
  which students who do not read Finnish may not understand. Plan: show the original deadline
  and an explanation in the student's language under it, so they can both understand and check it.
- Check the word list in code: keep only words that really appear in the message, so invented
  words such as `kevättlukukausi` are removed before they reach the page.
- On macOS, run Flask on port 5001 (port 5000 is used by AirPlay Receiver). Mention in README.
