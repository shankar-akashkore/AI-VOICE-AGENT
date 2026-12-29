# Voice agents for students: talk to people from history

Students choose a person on the home page, ask a question out loud, and hear the answer in the first person ("I was born in…"), in a clear, natural voice. The face's lips move in time with the voice and stop when it stops. The answer is also shown as large captions.

| Portrait | Person | Address | Saved questions |
|---|---|---|---|
| Voice agent 01 | Swami Vivekananda | <http://localhost:8000/vivekananda> | 54 |
| Voice agent 02 | Albert Einstein | <http://localhost:8000/einstein> | 60 |
| Voice agent 03 | Dr. APJ Abdul Kalam | <http://localhost:8000/kalam> | 51 |
| Voice agent 04 | Kuvempu, who speaks **Kannada** | <http://localhost:8000/kuvempu> | 58 |
| | Kuvempu in English | <http://localhost:8000/kuvempu?lang=en> | 58 |

All of them work the same way; only the person's details are different. Every page says this is an AI recreation made for learning, not a real recording.

```
Student speaks ──► Chrome turns speech into text
                      │
                      ▼
      How close is it to a saved question?   (matched by meaning, not exact words)
        │ very close        │ fairly close                      │ not close
        │                   ▼                                   │
        │        a fast model double-checks                     │
        │        the top 3 saved answers ──── none fits ───────►│
        ▼                   │ one fits                          ▼
  Saved answer + pre-recorded voice clip            Gemini writes a short answer
  (about 1 second)                                  using the saved facts as background;
        │                                           its voice is streamed, so speech
        │                                           starts while it is still being made
        │                                           (about 8–10 seconds)
        └──────────────► spoken loudly + shown as captions ◄──────────┘
```

- **Saved answers** are in each person's own folder, for example [data/einstein/faq.json](data/einstein/faq.json): frequently asked questions, each with several alternative wordings.
- **Matching by meaning:** "When was he born?", "DOB of Swamiji" and "What is his birthday?" all find the same saved answer. This uses Gemini embeddings. Because every question is about the same person, unrelated questions can still look similar, so a fast model double-checks the uncertain cases. On the test sets in `scripts/test_matcher.py`, about 229 of 232 questions are routed correctly (it varies slightly from run to run). A question that misses its saved answer is still answered, by Gemini.
- **Talking to the person directly works:** on Einstein's page, "Where were you born?" is matched like "Where was Albert Einstein born?".
- **Gemini fallback:** questions that aren't saved go to Gemini, which answers in character, in 2–4 simple spoken sentences. It describes anything after the person's death as "after my time", says so honestly when something isn't recorded, and politely steers unrelated questions back to the person's life and work. The answer text appears as soon as it's written, and the voice streams in a few seconds later.
- **Never silent:** if the Gemini voice is unavailable, the browser's built-in voice reads the answer (on a Mac, the Kannada one is a woman's voice called Soumya; if the computer has no Kannada voice, the page asks the student to read the answer). This also happens when the daily voice limit is used up: every live answer ("Answered by AI") uses one of the 100, while recorded answers use none.
- **Every question is logged** to `logs/questions.jsonl` with the person it was asked to, so you can see which questions to add to the saved list next.

> **Teachers:** the saved answers were drafted with AI help and are written in each person's voice. Please read through the five `faq.json` files and check the facts before using them in class. Kuvempu's answers were checked against his pages on Wikipedia and Wikiquote and newspaper articles. Sources differ on a few dates (for example the Padma Vibhushan: 1988 or 1989), so check the dates first. His Kannada answers say the same things as the English ones and were proofread by an AI model, so please ask a Kannada teacher to read [data/kuvempu-kn/faq.json](data/kuvempu-kn/faq.json) as well.

## Kuvempu speaks Kannada

Kuvempu wrote in Kannada, so his page opens in Kannada: students ask in Kannada, he answers in Kannada, and the buttons and captions are in Kannada too. The link **Talk in English** at the top of his page opens his English version, and **ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡಿ** goes back.

**To make his page open in English,** change `"first_language": "kn"` to `"first_language": "en"` in his entry in [data/profiles.json](data/profiles.json) and restart the server.

| | Kannada | English |
|---|---|---|
| Saved questions and voice clips | [data/kuvempu-kn/](data/kuvempu-kn/) | [data/kuvempu/](data/kuvempu/) |
| Record new or changed answers | `python scripts/build_faq.py kuvempu-kn` | `python scripts/build_faq.py kuvempu` |

- The details that differ in Kannada (his name, greeting, suggested questions, speaking style) are under `languages` in his entry. Everything else is shared, also the face and the voice.
- The words on the page and the server's short replies are in [app/texts.py](app/texts.py), in both languages.
- In the Kannada `faq.json`, questions are written the way students say them to him ("ನೀವು ಎಲ್ಲಿ ಹುಟ್ಟಿದಿರಿ?"), with some about him ("ಕುವೆಂಪು ಅವರು ಎಲ್ಲಿ ಜನಿಸಿದರು?") and one in English.
- To give another person a second language, add `languages` to their entry in the same way and make the folder `data/<slug>-kn/`.

## Changing one of the four people

The portraits come from [data/profiles.json](data/profiles.json), in order. All four places are filled. An entry that is only `null` shows an empty picture frame. To put someone else in a place:

1. In `data/profiles.json`, replace that entry with a copy of the Einstein entry and change the details. `slug` is the short name used in the address and the folder, for example `"cv-raman"`. `names_heard` lists other ways students may say the name, and `try_asking` is the list of short questions the page suggests (six are picked at random; use questions that have a saved answer).
2. Make the folder `data/<slug>/` and put a `faq.json` in it, in the same format as the others.
3. Add a drawing, `static/faces/<slug>.svg`. The comment at the top of [static/face-drawing.js](static/face-drawing.js) lists the parts it needs so the mouth and eyes can move.
4. Run `python scripts/build_faq.py <slug>` to record the voice, then restart the server.

For a woman, also change "he", "him" and "his" in the `_YOU_TO_HIM` list in [app/matcher.py](app/matcher.py). It turns "Where were you born?" into a question about the person before matching.

## Choosing Swami Vivekananda's face: photo or drawing

Einstein, Dr. Kalam and Kuvempu have a drawn face. Swami Vivekananda has two, and both talk with the same lip-sync:

| `FACE_STYLE` | What students see |
|---|---|
| `photo` (default) | His real photograph from Chicago, September 1893, made to talk |
| `drawing` | The first version: an illustrated Swami Vivekananda in a saffron turban and robe (kept as a backup) |

To switch, open `.env`, change the line to `FACE_STYLE=photo` or `FACE_STYLE=drawing`, and restart the server.

For a quick look without changing anything, add `?face=` to the address:

- <http://localhost:8000/vivekananda?face=photo>
- <http://localhost:8000/vivekananda?face=drawing>

## How the talking face works

Swami Vivekananda's main face is his real photograph, taken in Chicago in September 1893 ([static/img/vivekananda-1893.jpg](static/img/vivekananda-1893.jpg), public domain, from [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Swami_Vivekananda-1893-09-signed.jpg)). [static/avatar.js](static/avatar.js) makes it talk. No video is used, and nothing is sent to another company.

1. **Listening to the voice.** Every sound the page plays passes through a Web Audio *analyser* before it reaches the speakers. About 60 times a second it measures the sound that is playing right now:
   - **how loud** it is: loud opens the mouth, and quiet or a pause closes it
   - **which pitches are strongest**: more high pitch makes the lips wider ("ee"), more low pitch makes them rounder ("oo"), and hissing shows the teeth ("s", "f")
2. **Moving the photo** ([static/face-photo.js](static/face-photo.js)). A small WebGL program redraws the photo every frame on the graphics chip. It moves the jaw and lower lip down and the upper lip up a little. In the gap that opens between the lips, it paints the inside of the mouth with a hint of teeth, lit like that side of his face. It also blinks the eyelids every few seconds and moves the head very slightly, as if breathing.

Because it measures the actual sound, the lips stay in time with the voice and close as soon as the voice stops (or when **Stop** is pressed). The line painted across the page moves with the same measurement (see [How the pages look](#how-the-pages-look)).

The drawn faces are in [static/faces/](static/faces/). [static/face-drawing.js](static/face-drawing.js) uses the same numbers to redraw the mouth, lifts the moustache (Einstein and Kuvempu) with the upper lip, blinks by squashing the eyes, and makes the eyes look up while thinking.

If the Gemini voice is unavailable and the browser's own voice is used, its sound can't be measured, so the lips follow a natural-looking pattern instead. If the computer can't run WebGL, the still photo is shown.

### Using a different photo

Pick a photo where the face is sharp and the mouth is closed. Save it in `static/img/`, then change the `FACE` settings at the top of [static/face-photo.js](static/face-photo.js): the file name and size, the mouth corners and the middle of the line between the lips, the chin, and the eyelids (in pixels on that photo). Two checking modes help:

- `http://localhost:8000/vivekananda?face-debug` draws the points on the photo, so you can see whether they are in the right places.
- `http://localhost:8000/vivekananda?pose=0.8,0,0,0` (or any other person) holds the mouth open (the numbers are: open, wide, round, teeth, blink, each from 0 to 1).

Colorized photos of him found online often belong to the person who colorized them, so check that you are allowed to use one.

## How the pages look

The pages are drawn as a classroom wall, because that is where they are projected: pale green paint above, dark green below, and a marigold line where the two meet. The portraits hang above the line.

**The line is the voice.** It lies still while nobody talks. When he speaks, ripples run out from under his portrait, as high as his voice is loud. While the microphone is listening, the line turns white and the ripples run in towards the microphone. While he is thinking, it gives a small pulse about once a second.

- **Everything fits on one screen** on a laptop or projector, so nobody has to scroll during an answer. A long answer is shown in smaller letters until it fits. On a phone the same parts are stacked.
- **Colours and sizes** are the settings at the top of [static/style.css](static/style.css). Marigold is only used for a voice or for something you can press.
- **The letters** are [Mukta](https://github.com/EkType/Mukta), made by Ek Type in Mumbai. It is free to use, also in schools and on websites (SIL Open Font License, see [static/fonts/OFL.txt](static/fonts/OFL.txt)). The files are in the project, so the page looks the same on every computer. Mukta has no Kannada letters. Those come from the computer: Noto Sans Kannada on a Mac, Android or Chromebook, Nirmala UI on Windows.
- **Less movement:** if "reduce motion" is switched on in the computer's settings, the line doesn't ripple. It gets thicker while he speaks.

The design from before 26 December 2026 is kept in [backup/](backup/). [backup/HOW-TO-SWITCH.md](backup/HOW-TO-SWITCH.md) shows how to change between the two, and how to go back to the version from before Kuvempu spoke Kannada.

## Setup (one time)

You need Python 3.10+ and Google Chrome (or Microsoft Edge) for the microphone.

```bash
cd AI-VOICE-AGENT
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Open `.env` and paste your Gemini API key after `GEMINI_API_KEY=`. You can get a free key at <https://aistudio.google.com/apikey>. Keep this key private and never put it in the web page.

Then run these three commands in order:

```bash
python scripts/check_setup.py      # tests the key and the 4 models, saves logs/setup_test.wav
python scripts/build_faq.py        # builds the matching data and records a voice clip for every answer, for everyone
python scripts/test_matcher.py     # shows how well 232 test questions are matched
```

Google limits how many voice clips you can make per day (100 a day on the Tier 1 plan). When the limit is reached, `build_faq.py` stops with a message that says when to try again. Run it again then and it continues where it stopped. Saved answers without a clip are voiced live, like new answers.

## Run it

```bash
source .venv/bin/activate
uvicorn app.main:app --reload
```

Open <http://localhost:8000> in Chrome, choose a person and click **Start talking**. Then either:

- tap the big microphone and ask your question. Short pauses are fine: the question is sent after about 2.5 seconds of quiet, or straight away if you tap the microphone again
- or **hold the Space bar** while you speak, and let go when you have finished (it keeps listening through any pause while the key is held)
- click one of the suggested questions
- or type a question in the box

The first time, Chrome asks for permission to use the microphone. Click **Allow**.

## Adding or changing questions

1. Edit that person's file, for example [data/einstein/faq.json](data/einstein/faq.json). Each entry looks like this:
   ```json
   {
     "id": "birth_date",
     "question": "When was Swami Vivekananda born?",
     "variants": ["What is his DOB?", "When is his birthday?"],
     "answer": "I was born on 12 January 1863."
   }
   ```
   The `id` must be unique. Add 3–5 `variants`, the different ways students might ask. In questions, write the person's full name the way it appears in `data/profiles.json`. Write the `answer` in the first person ("I…", "My father…"), the way it should sound when spoken: short sentences, no bullet points.
2. Run `python scripts/build_faq.py`, or only one person with `python scripts/build_faq.py einstein`. Only new or changed entries are processed.
3. Restart the server.

To find good questions to add, look at `logs/questions.jsonl`. Lines with `"source": "gemini"` are questions students asked that weren't in the saved list.

## Settings (`.env`)

| Setting | What it does |
|---|---|
| `ANSWER_MODEL` | Gemini model that writes answers to new questions. `gemini-3.8-flash` is the most accurate (about 3–5 s per answer). `gemini-3.5-flash-lite` takes under 1 s but gets small details wrong more often. |
| `CHECK_MODEL` | Fast model that double-checks uncertain matches |
| `EMBED_MODEL` | Model used to match questions by meaning |
| `TTS_MODEL` | Gemini text-to-speech model, used through the Interactions API |
| `VOICE_NAME` | Swami Vivekananda's voice (used for anyone whose `voice` is `null` in `data/profiles.json`). Einstein uses `Sadaltager`, Dr. Kalam uses `Achird` and Kuvempu uses `Algieba`, set in that file. After changing a voice, run `python scripts/build_faq.py <person> --force-audio` |
| `ACCEPT_THRESHOLD` | 0–1. At or above this similarity, the saved answer is used without a double-check. Keep it above the "Highest score…NOT right" line that `test_matcher.py` prints. |
| `FACE_STYLE` | Swami Vivekananda's face: `photo` (his real 1893 photograph, made to talk) or `drawing` (the first, illustrated version). Restart the server after changing it. |
| `CHECK_THRESHOLD` | 0–1. Below this, the question goes straight to Gemini. Keep it below the "Lowest score…WAS right" line. |

Each person's speaking pace and style is `speaking_style` in `data/profiles.json`. After changing it, run `python scripts/build_faq.py <person> --force-audio`.

If Google retires a model, `check_setup.py` lists the models your key can use. Put the new name in `.env`.

## Project layout

```
data/
  profiles.json     who the voice agents are, from left to right (null = an empty frame)
  vivekananda/      one folder per person:
  einstein/           faq.json              saved questions and answers
  kalam/              faq_embeddings.json   matching data (made by build_faq.py)
  kuvempu/            audio/                recorded voice clips (made by build_faq.py)
  kuvempu-kn/         the same files for Kuvempu in Kannada
app/
  main.py           web server: the pages, /api/<person>/ask, /api/speak (streamed voice), audio
  profiles.py       reads data/profiles.json
  pages.py          fills in the page templates
  texts.py          the words on the page, in English and Kannada
  matcher.py        finds the saved question with the same meaning (embeddings + double-check)
  gemini_answer.py  asks Gemini when the question isn't saved (answers in character)
  tts.py            Gemini text-to-speech: recorded clips (normalised to an even, loud volume) and live streaming
  config.py         settings from .env
templates/          home.html (the four portraits) and agent.html (the page for talking to one person)
static/             app.js (mic, asking, playing the voice), avatar.js (lip-sync, blinking),
                    face-drawing.js (moves the drawings), face-photo.js (the talking photo),
                    voice-line.js (the rippling line), home.js (home page), style.css
static/fonts/       the Mukta font and its licence
static/faces/       the drawn faces
static/img/         Swami Vivekananda's 1893 photograph
scripts/            check_setup, build_faq, test_matcher
logs/               questions students asked
backup/             earlier versions of the pages, and how to switch
```

## Troubleshooting

- **The microphone button is dark green and can't be pressed:** use Google Chrome or Microsoft Edge. Safari and Firefox don't fully support voice input. Typing still works everywhere.
- **Questions are sent too early or too late:** change `SILENCE_AFTER_SPEECH_MS` near the top of the listening section in [static/app.js](static/app.js). It's the pause length that ends a question, in milliseconds (2500 = 2.5 seconds).
- **"The microphone is blocked":** click the camera/mic icon in Chrome's address bar and allow the microphone. Voice input only works on `localhost` or an `https://` address.
- **Lips don't move:** use Google Chrome or Microsoft Edge, and click **Start talking** first. Lip-sync needs the page to be visible, because browsers pause animations in hidden tabs. If only a still photo shows, the browser can't use WebGL: turn on "Use graphics acceleration" in Chrome's settings.
- **No sound:** check the laptop and speaker volume. Click **Start talking** first, because browsers block sound until you click something.
- **Answers to new questions take 8–10 seconds:** the text appears first, then the voice starts. Saved answers play in about a second. To make a common question fast, add it to that person's `faq.json`.
