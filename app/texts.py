"""The words on a person's page and the short replies of the server, in each language.

"en" is English and "kn" is Kannada. To add a language, copy one block, translate it, and give a
person that language in data/profiles.json (see "languages" in the README).
"""

TEXTS = {
    "en": {
        "speech": "en-IN",  # the language Chrome listens for
        # The page (templates/agent.html)
        "page_title": "Ask {name}",
        "switch_to_this": "Talk in English",  # the link shown on this person's page in another language
        "choose": "Choose someone else",
        "start": "Start talking",
        "replay": "Replay",
        "stop": "Stop",
        "before": "Turn your speakers up. You will hear a greeting first, then you can ask anything out loud. If Chrome asks to use the microphone, click Allow.",
        "type": "Type a question",
        "ask": "Ask",
        "try": "Or ask one of these",
        "notice": "This is an AI recreation of {name}. It can be wrong, so check important facts with your teacher or a book.",
        # What the page says while it is used (static/app.js)
        "live": {
            "idle_keyboard": "Tap the microphone and ask, or hold the Space bar",
            "idle_touch": "Tap the microphone and ask",
            "no_speech_support": "Speaking needs Google Chrome or Microsoft Edge. You can still type your question.",
            "mic_start": "Start speaking your question",
            "mic_finish": "Finish and send my question",
            "listening": "Listening… take your time, then tap again to finish",
            "listening_hold": "Listening… let go of the Space bar when you finish",
            "nothing_heard": "Nothing was heard. Tap the microphone and try again.",
            "not_clear": "That was not clear. Tap the microphone and try again.",
            "mic_blocked": "The microphone is blocked. Allow it in the address bar, then try again.",
            "no_mic": "No microphone found. Connect one, or type your question.",
            "no_internet": "Speaking needs the internet. Check the connection, then try again.",
            "thinking_answer": "Let me think",
            "thinking": "Thinking…",
            "voice_loading": "Getting the voice ready…",
            "speaking": "Speaking…",
            "no_voice": "The voice is not available right now. Please read the answer.",
            "answer_failed": "The answer did not arrive. Check the internet connection, then ask again.",
            "greeting": "Hello! Press the microphone button and ask me a question.",
            "from_faq": "Saved answer",
            "from_gemini": "Answered by AI",
        },
        # Replies when there is no real answer
        "reply_not_set_up": "I don't know that one yet, and my AI helper is not set up. Please ask your teacher to add the Gemini API key.",
        "reply_failed": "Sorry, I could not find an answer right now. Please try asking again in a moment.",
        # Google refuses some questions itself (for example how to build a weapon) and sends nothing back.
        "reply_blocked": "That is not something I can talk about. Please ask me another question about my life and my work.",
    },
    "kn": {
        "speech": "kn-IN",
        "page_title": "{name} ಅವರನ್ನು ಕೇಳಿ",
        "switch_to_this": "ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡಿ",
        "choose": "ಬೇರೆಯವರನ್ನು ಆರಿಸಿ",
        "start": "ಮಾತು ಆರಂಭಿಸಿ",
        "replay": "ಮತ್ತೆ ಕೇಳಿ",
        "stop": "ನಿಲ್ಲಿಸಿ",
        "before": "ಸ್ಪೀಕರ್ ಧ್ವನಿಯನ್ನು ಹೆಚ್ಚಿಸಿ. ಮೊದಲು ಸ್ವಾಗತದ ಮಾತು ಕೇಳಿಸುತ್ತದೆ. ಆಮೇಲೆ ನಿಮ್ಮ ಪ್ರಶ್ನೆಯನ್ನು ಕನ್ನಡದಲ್ಲಿ ಕೇಳಿ. ಮೈಕ್ರೊಫೋನ್ ಬಳಸಲು Chrome ಅನುಮತಿ ಕೇಳಿದರೆ Allow ಒತ್ತಿ.",
        "type": "ಪ್ರಶ್ನೆಯನ್ನು ಟೈಪ್ ಮಾಡಿ",
        "ask": "ಕೇಳಿ",
        "try": "ಅಥವಾ ಇವುಗಳಲ್ಲಿ ಒಂದನ್ನು ಕೇಳಿ",
        "notice": "ಇದು {name} ಅವರ ಎಐ ರೂಪ. ಇದು ತಪ್ಪು ಹೇಳಬಹುದು. ಮುಖ್ಯ ವಿಷಯಗಳನ್ನು ನಿಮ್ಮ ಶಿಕ್ಷಕರ ಬಳಿ ಅಥವಾ ಪುಸ್ತಕದಲ್ಲಿ ಪರಿಶೀಲಿಸಿ.",
        "live": {
            "idle_keyboard": "ಮೈಕ್ ಒತ್ತಿ ಪ್ರಶ್ನೆ ಕೇಳಿ, ಅಥವಾ Space ಕೀ ಒತ್ತಿ ಹಿಡಿಯಿರಿ",
            "idle_touch": "ಮೈಕ್ ಒತ್ತಿ ಪ್ರಶ್ನೆ ಕೇಳಿ",
            "no_speech_support": "ಮಾತನಾಡಲು Google Chrome ಅಥವಾ Microsoft Edge ಬೇಕು. ಪ್ರಶ್ನೆಯನ್ನು ಟೈಪ್ ಮಾಡಬಹುದು.",
            "mic_start": "ಪ್ರಶ್ನೆ ಕೇಳಲು ಆರಂಭಿಸಿ",
            "mic_finish": "ಮುಗಿಸಿ, ಪ್ರಶ್ನೆಯನ್ನು ಕಳುಹಿಸಿ",
            "listening": "ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ… ನಿಧಾನವಾಗಿ ಕೇಳಿ, ಮುಗಿದ ಮೇಲೆ ಮತ್ತೆ ಒತ್ತಿ",
            "listening_hold": "ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ… ಮುಗಿದ ಮೇಲೆ Space ಕೀ ಬಿಡಿ",
            "nothing_heard": "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ಮೈಕ್ ಒತ್ತಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
            "not_clear": "ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ಮೈಕ್ ಒತ್ತಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
            "mic_blocked": "ಮೈಕ್ರೊಫೋನ್‌ಗೆ ಅನುಮತಿ ಇಲ್ಲ. ಮೇಲಿನ ವಿಳಾಸ ಪಟ್ಟಿಯಲ್ಲಿ ಅನುಮತಿ ಕೊಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
            "no_mic": "ಮೈಕ್ರೊಫೋನ್ ಸಿಗಲಿಲ್ಲ. ಒಂದನ್ನು ಜೋಡಿಸಿ, ಅಥವಾ ಪ್ರಶ್ನೆಯನ್ನು ಟೈಪ್ ಮಾಡಿ.",
            "no_internet": "ಮಾತನಾಡಲು ಇಂಟರ್ನೆಟ್ ಬೇಕು. ಸಂಪರ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ, ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
            "thinking_answer": "ಸ್ವಲ್ಪ ಯೋಚಿಸುತ್ತೇನೆ",
            "thinking": "ಯೋಚಿಸುತ್ತಿದ್ದೇನೆ…",
            "voice_loading": "ಧ್ವನಿ ಸಿದ್ಧವಾಗುತ್ತಿದೆ…",
            "speaking": "ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ…",
            "no_voice": "ಈಗ ಧ್ವನಿ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಉತ್ತರವನ್ನು ಓದಿ.",
            "answer_failed": "ಉತ್ತರ ಬರಲಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ಸಂಪರ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ, ಮತ್ತೆ ಕೇಳಿ.",
            "greeting": "ನಮಸ್ಕಾರ! ಮೈಕ್ ಒತ್ತಿ ನನಗೆ ಒಂದು ಪ್ರಶ್ನೆ ಕೇಳಿ.",
            "from_faq": "ಉಳಿಸಿದ ಉತ್ತರ",
            "from_gemini": "ಎಐ ಕೊಟ್ಟ ಉತ್ತರ",
        },
        "reply_not_set_up": "ಇದರ ಉತ್ತರ ನನಗೆ ಇನ್ನೂ ಗೊತ್ತಿಲ್ಲ, ನನ್ನ ಎಐ ಸಹಾಯಕವೂ ಸಿದ್ಧವಾಗಿಲ್ಲ. ಜೆಮಿನಿ ಎಪಿಐ ಕೀ ಸೇರಿಸಲು ನಿಮ್ಮ ಶಿಕ್ಷಕರಿಗೆ ಹೇಳಿ.",
        "reply_failed": "ಕ್ಷಮಿಸಿ, ಈಗ ನನಗೆ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ. ಸ್ವಲ್ಪ ಹೊತ್ತಿನ ನಂತರ ಮತ್ತೆ ಕೇಳಿ.",
        "reply_blocked": "ಅದರ ಬಗ್ಗೆ ನಾನು ಮಾತನಾಡಲಾರೆ. ನನ್ನ ಬದುಕು ಮತ್ತು ನನ್ನ ಬರವಣಿಗೆಯ ಬಗ್ಗೆ ಬೇರೆ ಪ್ರಶ್ನೆ ಕೇಳಿ.",
    },
}
