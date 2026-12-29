# Switching between the saved versions

Three versions of the pages are saved in this folder. Switching changes how the pages look and
work. The saved questions, the recorded voices and your `.env` settings stay as they are.

Open a terminal in the `AI-VOICE-AGENT` folder and run one of these:

**1. Newest: classroom wall design, Kuvempu speaks Kannada (and English)**

```bash
unzip -o backup/kannada-2026-12-27.zip
```

**2. Classroom wall design, everyone speaks only English**

```bash
unzip -o backup/new-design-2026-12-27.zip
```

**3. Old design with white cards, everyone speaks only English**

```bash
unzip -o backup/old-design-2026-12-27.zip
```

Then restart the server and reload the page in Chrome (Cmd + Shift + R).

If you only want Kuvempu's page to open in English, you don't need to switch: click
**Talk in English** on his page, or change `"first_language": "kn"` to `"en"` in `data/profiles.json`.

If you change the pages yourself (the files in `templates/`, `static/` or `app/`,
`data/profiles.json` or `README.md`), save a copy first: switching replaces those files.

The two files from 26 December are the two English designs from before Kuvempu was added: with
them, the fourth place is empty.
