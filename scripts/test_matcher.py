"""Check how well student questions are matched to the saved list, and tune the thresholds.

Each test question is worded differently from the saved ones. Questions marked None
are not in the list (or are off-topic) and should go to Gemini instead.

Usage:
    python scripts/test_matcher.py            # everyone
    python scripts/test_matcher.py einstein   # only one person
"""

from __future__ import annotations

import sys

from _common import with_retries

from app import config
from app.matcher import FaqMatcher, clean_question, embed_texts
from app.profiles import PROFILES

# (question, acceptable saved ids)  - None means "should NOT match; ask Gemini"
VIVEKANANDA: list[tuple[str, tuple[str, ...] | None]] = [
    ("when was swamiji born", ("birth_date",)),
    ("tell me the birth date of vivekananda", ("birth_date",)),
    ("which city is his birthplace", ("birth_place",)),
    ("what was vivekananda called as a boy", ("birth_name",)),
    ("what was the name of his dad", ("father",)),
    ("who was his mom", ("mother",)),
    ("who taught swami vivekananda about god", ("guru",)),
    ("when did he meet ramakrishna for the first time", ("guru", "met_ramakrishna")),
    ("what happened on 11 september 1893", ("chicago_speech",)),
    ("how did he begin his speech in chicago", ("chicago_first_words",)),
    ("what did he tell the audience in chicago about religions", ("chicago_message", "religions_views")),
    ("when was the ramakrishna mission founded", ("ramakrishna_mission",)),
    ("where is the headquarters of ramakrishna math", ("belur_math",)),
    ("what year did vivekananda pass away", ("death_date",)),
    ("at what age did swami vivekananda die", ("age_at_death",)),
    ("why do we celebrate youth day", ("national_youth_day",)),
    ("what is the arise awake quote", ("famous_quote",)),
    ("tell me a motivational quote", ("more_quotes", "famous_quote")),
    ("which books did he write", ("books",)),
    ("who was margaret noble", ("sister_nivedita",)),
    ("why did he swim to a rock in kanyakumari", ("kanyakumari",)),
    ("what did he say to students", ("message_for_youth", "lessons_for_students")),
    ("what does vivekananda mean", ("name_meaning",)),
    ("who named him", ("who_named",)),
    ("what did he do in new york", ("vedanta_society",)),
    ("what is karma yoga", ("four_yogas",)),
    ("how did he die", ("death_cause", "death_date")),
    ("did he know jamsetji tata", ("jamsetji_tata",)),
    ("what were his views on education", ("education_views",)),
    ("hello there", ("about_agent",)),
    ("thank you very much", ("thanks",)),
    ("how many brothers did he have", ("siblings",)),
    ("what did he think about girls going to school", ("women_views",)),
    ("when did his guru die", ("ramakrishna_death",)),
    ("how many years did he spend wandering india", ("wandering_monk",)),
    ("when did he come back to india from america", ("return_to_india",)),
    # Students talking to him directly
    ("where were you born", ("birth_place",)),
    ("who was your guru", ("guru",)),
    ("what was your childhood name", ("birth_name",)),
    ("can you tell me about your mother", ("mother",)),
    ("why did you go to chicago", ("chicago_speech", "journey_to_america")),
    ("what is your message for students", ("message_for_youth", "lessons_for_students")),
    ("who are you", ("about_agent", "who_was")),
    # Not in the list: should go to Gemini
    ("what was his favourite food", None),
    ("how tall was swami vivekananda", None),
    ("did vivekananda ever meet mahatma gandhi", None),
    ("what was the name of his dog", None),
    ("who won the cricket world cup", None),
    ("what is the capital of france", None),
    ("who is the prime minister of india", None),
    ("what is photosynthesis", None),
    ("what was your favourite food", None),
    ("do you like cricket", None),
]

EINSTEIN: list[tuple[str, tuple[str, ...] | None]] = [
    ("when was einstein born", ("birth_date",)),
    ("which country are you from", ("birth_place", "citizenship")),
    ("who was your dad", ("father",)),
    ("what was your mother's name", ("mother",)),
    ("did you have a sister", ("siblings",)),
    ("were you a slow child", ("childhood",)),
    ("tell me the compass story", ("compass",)),
    ("is it true you failed in mathematics", ("failed_maths",)),
    ("which college did you study in", ("education",)),
    ("what was your job before becoming a scientist", ("patent_office",)),
    ("what is e=mc2", ("emc2",)),
    ("please explain relativity to me in easy words", ("relativity",)),
    ("how does gravity bend space", ("general_relativity", "eclipse")),
    ("why does time go slower in a fast rocket", ("time_dilation",)),
    ("is it possible to go faster than light", ("speed_of_light",)),
    ("why did you win the nobel prize", ("nobel_prize",)),
    ("why didn't you get the nobel for relativity", ("nobel_not_relativity",)),
    ("did you know satyendra nath bose", ("bose",)),
    ("did you ever meet rabindranath tagore", ("tagore",)),
    ("what did you think of gandhiji", ("gandhi",)),
    ("were you married", ("wife",)),
    ("how many kids did you have", ("children",)),
    ("why did you leave your country", ("left_germany",)),
    ("did you invent the atom bomb", ("atomic_bomb",)),
    ("which instrument did you play", ("violin",)),
    ("why are you sticking out your tongue in the photo", ("tongue_photo",)),
    ("what was your iq", ("genius",)),
    ("what did you say about imagination", ("famous_quote",)),
    ("give me some advice for my studies", ("message_for_students",)),
    ("do you believe in god", ("religion",)),
    ("when did you die", ("death_date",)),
    ("what happened to your brain", ("brain",)),
    ("who are you", ("about_agent", "who_was")),
    ("thank you professor", ("thanks",)),
    # Not in the list: should go to Gemini
    ("what was your favourite food", None),
    ("did you ever meet marie curie", None),
    ("what is a neutron star", None),
    ("did you visit japan", None),
    ("what is photosynthesis", None),
    ("who won the cricket world cup", None),
    ("who is the prime minister of india", None),
]

KALAM: list[tuple[str, tuple[str, ...] | None]] = [
    ("when was kalam sir born", ("birth_date",)),
    ("what is your native place", ("birth_place",)),
    ("what does apj mean in your name", ("full_name",)),
    ("what was your father's job", ("father",)),
    ("what was your mother's name", ("mother",)),
    ("how many brothers and sisters did you have", ("siblings",)),
    ("did you really sell newspapers as a boy", ("newspapers",)),
    ("where did you do your engineering", ("college",)),
    ("who was your favourite teacher", ("teacher_birds",)),
    ("why couldn't you become a pilot", ("fighter_pilot",)),
    ("did you fly in a sukhoi", ("sukhoi",)),
    ("who is vikram sarabhai", ("vikram_sarabhai",)),
    ("what did you do at isro", ("slv3",)),
    ("did you ever fail", ("slv3_failure", "fighter_pilot")),
    ("why are you called missile man", ("missile_man",)),
    ("what does agni mean", ("agni",)),
    ("what did you do in pokhran", ("pokhran",)),
    ("how did you help children who had polio", ("calipers",)),
    ("when did you become the president of india", ("president",)),
    ("why do people call you people's president", ("peoples_president",)),
    ("which awards did you get", ("bharat_ratna",)),
    ("which books have you written", ("books",)),
    ("what is wings of fire", ("wings_of_fire",)),
    ("what was your dream for india", ("vision_2020",)),
    ("were you married", ("marriage",)),
    ("are you a vegetarian", ("simple_life",)),
    ("can you play any instrument", ("hobbies",)),
    ("what is your famous line about dreams", ("famous_quote",)),
    ("what is your message to students", ("message_for_students",)),
    ("how can i be successful", ("message_for_students", "success_tips")),
    ("when did abdul kalam die", ("death_date",)),
    ("how did you die", ("death_cause",)),
    ("where is your memorial", ("memorial",)),
    ("who are you", ("about_agent", "who_was")),
    ("thank you sir", ("thanks",)),
    # Not in the list: should go to Gemini
    ("what was your favourite colour", None),
    ("did you meet nelson mandela", None),
    ("what is the chandrayaan mission", None),
    ("which party should my parents vote for", None),
    ("what is photosynthesis", None),
    ("who won the cricket world cup", None),
    ("what is the capital of france", None),
]

KUVEMPU: list[tuple[str, tuple[str, ...] | None]] = [
    ("when was kuvempu born", ("birth_date",)),
    ("which village are you from", ("birth_place",)),
    ("what is your real name", ("full_name", "pen_name")),
    ("how did you get your pen name", ("pen_name",)),
    ("what was your dad's name", ("father",)),
    ("who was your mom", ("mother",)),
    ("how many sisters did you have", ("siblings",)),
    ("how was your life as a small boy", ("childhood",)),
    ("where did you go to school", ("school",)),
    ("which college did you study in", ("college",)),
    ("who taught you kannada in college", ("teacher",)),
    ("why did you change from english to kannada", ("start_kannada",)),
    ("what was the first thing you wrote", ("first_book",)),
    ("should children study in their mother tongue", ("mother_tongue_education",)),
    ("for which work did you get the gyanpeeth award", ("jnanpith",)),
    ("what is your greatest work", ("ramayana_darshanam",)),
    ("what is new in your ramayana", ("ramayana_difference", "ramayana_darshanam")),
    ("tell me the names of your novels", ("novels",)),
    ("what happens in kanooru heggadithi", ("kanooru_heggadithi",)),
    ("what is the bride in the hills about", ("malegalalli_madumagalu",)),
    ("which plays have you written", ("plays",)),
    ("who wrote the state song of karnataka", ("state_anthem",)),
    ("what does o nanna chetana mean", ("anikethana",)),
    ("what is the song about the farmer", ("farmers",)),
    ("tell me the story about the rats", ("children_writing",)),
    ("explain vishwa manava to me", ("vishwamanava",)),
    ("what are your five principles", ("five_principles",)),
    ("what did you think about the caste system", ("caste",)),
    ("do you believe in god", ("religion",)),
    ("which ashram did you stay in", ("ramakrishna_ashrama",)),
    ("were you married", ("wife",)),
    ("how many kids did you have", ("children",)),
    ("what is mantra mangalya", ("mantra_mangalya",)),
    ("who gave the name manasagangotri", ("vice_chancellor",)),
    ("which awards did you win", ("awards",)),
    ("why do people call you rashtrakavi", ("rashtrakavi",)),
    ("can i visit your house", ("kavimane",)),
    ("give me some advice for my studies", ("message_for_students",)),
    ("when did you die", ("death_date",)),
    ("who are you", ("about_agent", "who_was")),
    ("thank you sir", ("thanks",)),
    # Not in the list: should go to Gemini
    ("what was your favourite food", None),
    ("did you ever meet mahatma gandhi", None),
    ("how tall were you", None),
    ("which party should my parents vote for", None),
    ("what is photosynthesis", None),
    ("who won the cricket world cup", None),
    ("what is the capital of france", None),
]

# The same, in Kannada: spoken forms, and English words the way Chrome writes them down
KUVEMPU_KN: list[tuple[str, tuple[str, ...] | None]] = [
    ("ನಿಮ್ಮ ಬರ್ತ್‌ಡೇ ಯಾವತ್ತು", ("birth_date",)),
    ("ನೀವು ಹುಟ್ಟಿದ ಊರು ಯಾವುದು", ("birth_place",)),
    ("ನಿಮ್ಮ ಒರಿಜಿನಲ್ ಹೆಸರೇನು", ("full_name", "pen_name")),
    ("ಕುವೆಂಪು ಅನ್ನೋ ಹೆಸರು ಹೇಗೆ ಬಂತು", ("pen_name",)),
    ("ನಿಮ್ಮ ಅಪ್ಪ ಯಾರು", ("father",)),
    ("ನಿಮ್ಮ ಅಮ್ಮ ಯಾರು", ("mother",)),
    ("ನಿಮಗೆ ಎಷ್ಟು ಜನ ತಂಗಿಯರು", ("siblings",)),
    ("ಚಿಕ್ಕ ಹುಡುಗನಾಗಿದ್ದಾಗ ನಿಮ್ಮ ಜೀವನ ಹೇಗಿತ್ತು", ("childhood",)),
    ("ನೀವು ಸ್ಕೂಲ್ ಎಲ್ಲಿ ಓದಿದ್ದು", ("school",)),
    ("ನೀವು ಡಿಗ್ರಿ ಎಲ್ಲಿ ಮಾಡಿದ್ದು", ("college",)),
    ("ನಿಮಗೆ ಕನ್ನಡ ಕಲಿಸಿದ ಮೇಷ್ಟ್ರು ಯಾರು", ("teacher",)),
    ("ಇಂಗ್ಲಿಷ್ ಬಿಟ್ಟು ಕನ್ನಡದಲ್ಲಿ ಯಾಕೆ ಬರೆದ್ರಿ", ("start_kannada",)),
    ("ನೀವು ಮೊದಲು ಬರೆದದ್ದು ಏನು", ("first_book",)),
    ("ಮಕ್ಕಳು ಕನ್ನಡ ಮಾಧ್ಯಮದಲ್ಲಿ ಓದಬೇಕಾ", ("mother_tongue_education",)),
    ("ಯಾವ ಪುಸ್ತಕಕ್ಕೆ ಜ್ಞಾನಪೀಠ ಬಂತು", ("jnanpith",)),
    ("ನಿಮ್ಮ ಅತ್ಯುತ್ತಮ ಕೃತಿ ಯಾವುದು", ("ramayana_darshanam",)),
    ("ನಿಮ್ಮ ರಾಮಾಯಣ ಯಾಕೆ ಬೇರೆ ಥರ ಇದೆ", ("ramayana_difference",)),
    ("ನೀವು ಬರೆದ ಕಾದಂಬರಿಗಳನ್ನು ಹೇಳಿ", ("novels",)),
    ("ಕಾನೂರು ಹೆಗ್ಗಡತಿ ಕಾದಂಬರಿಯಲ್ಲಿ ಏನಾಗುತ್ತದೆ", ("kanooru_heggadithi",)),
    ("ಮಲೆಗಳಲ್ಲಿ ಮದುಮಗಳು ಯಾವುದರ ಬಗ್ಗೆ ಇದೆ", ("malegalalli_madumagalu",)),
    ("ನೀವು ಯಾವ ಯಾವ ನಾಟಕ ಬರೆದಿದ್ದೀರಿ", ("plays",)),
    ("ಕರ್ನಾಟಕದ ರಾಜ್ಯ ಗೀತೆ ಯಾರು ಬರೆದದ್ದು", ("state_anthem",)),
    ("ಓ ನನ್ನ ಚೇತನ ಅಂದ್ರೆ ಏನು", ("anikethana",)),
    ("ರೈತರ ಮೇಲೆ ಬರೆದ ಹಾಡು ಯಾವುದು", ("farmers",)),
    ("ಇಲಿಗಳ ಕಥೆ ಹೇಳಿ", ("children_writing",)),
    ("ವಿಶ್ವಮಾನವ ಅಂದ್ರೆ ಏನು ಅಂತ ವಿವರಿಸಿ", ("vishwamanava",)),
    ("ಪಂಚ ಮಂತ್ರಗಳು ಯಾವುವು", ("five_principles",)),
    ("ಜಾತಿ ವ್ಯವಸ್ಥೆ ಸರಿಯೇ", ("caste",)),
    ("ದೇವರು ಇದ್ದಾನೆ ಎಂದು ನಂಬುತ್ತೀರಾ", ("religion",)),
    ("ನೀವು ಯಾವ ಆಶ್ರಮದಲ್ಲಿ ಇದ್ದಿರಿ", ("ramakrishna_ashrama",)),
    ("ನಿಮ್ಮ ಪತ್ನಿ ಯಾರು", ("wife",)),
    ("ನಿಮಗೆ ಮಕ್ಕಳು ಎಷ್ಟು", ("children",)),
    ("ಮಂತ್ರ ಮಾಂಗಲ್ಯದ ಬಗ್ಗೆ ತಿಳಿಸಿ", ("mantra_mangalya",)),
    ("ಮಾನಸ ಗಂಗೋತ್ರಿಗೆ ಯಾರು ಹೆಸರಿಟ್ಟರು", ("vice_chancellor",)),
    ("ನಿಮಗೆ ಯಾವ್ಯಾವ ಅವಾರ್ಡ್ ಸಿಕ್ಕಿದೆ", ("awards",)),
    ("ರಾಷ್ಟ್ರಕವಿ ಅಂತ ಯಾಕೆ ಕರೀತಾರೆ", ("rashtrakavi",)),
    ("ನಿಮ್ಮ ಮನೆಗೆ ಭೇಟಿ ಕೊಡಬಹುದಾ", ("kavimane",)),
    ("ಚೆನ್ನಾಗಿ ಓದಲು ನಮಗೆ ಸಲಹೆ ಕೊಡಿ", ("message_for_students",)),
    ("ನೀವು ಯಾವಾಗ ಸತ್ತಿರಿ", ("death_date",)),
    ("where did you study in college", ("college",)),
    ("ತುಂಬಾ ಥ್ಯಾಂಕ್ಸ್ ಸರ್", ("thanks",)),
    # Not in the list: should go to Gemini
    ("ನಿಮಗೆ ಯಾವ ಊಟ ಇಷ್ಟ", None),
    ("ನೀವು ಮಹಾತ್ಮ ಗಾಂಧಿಯನ್ನು ಭೇಟಿಯಾಗಿದ್ದೀರಾ", None),
    ("ನೀವು ಎಷ್ಟು ಎತ್ತರ ಇದ್ದಿರಿ", None),
    ("ನಾವು ಯಾವ ಪಕ್ಷಕ್ಕೆ ಮತ ಹಾಕಬೇಕು", None),
    ("ದ್ಯುತಿಸಂಶ್ಲೇಷಣೆ ಎಂದರೆ ಏನು", None),
    ("ಕ್ರಿಕೆಟ್ ವಿಶ್ವಕಪ್ ಗೆದ್ದವರು ಯಾರು", None),
    ("ಭಾರತದ ರಾಜಧಾನಿ ಯಾವುದು", None),
]

TESTS = {
    "vivekananda": VIVEKANANDA, "einstein": EINSTEIN, "kalam": KALAM,
    "kuvempu": KUVEMPU, "kuvempu-kn": KUVEMPU_KN,
}


def run_tests(slug: str) -> None:
    profile, tests = PROFILES[slug], TESTS[slug]
    print(f"\n=== {profile.name} ({slug}) ===")
    matcher = FaqMatcher(profile)
    if not matcher.ready:
        print(f"No embeddings yet. Run: python scripts/build_faq.py {slug} --skip-audio")
        return

    qvecs = with_retries(lambda: embed_texts([clean_question(q, profile) for q, _ in tests]), "embeddings")

    print(f"ACCEPT_THRESHOLD = {config.ACCEPT_THRESHOLD}   CHECK_THRESHOLD = {config.CHECK_THRESHOLD}"
          f"   CHECK_MODEL = {config.CHECK_MODEL}\n")
    print(f"{'':2} {'score':>5}  {'how':<9}  {'question':<52} -> result")
    hits, wrong_scores, should_match_scores = 0, [], []
    for (q, expected), qvec in zip(tests, qvecs):
        m = with_retries(lambda: matcher.match(q, qvec=qvec), "check")
        got = m.entry["id"] if m.entry else None
        ok = got is None if expected is None else got in expected
        hits += ok
        closest_ok = expected is not None and m.closest and m.closest["id"] in expected
        (should_match_scores if closest_ok else wrong_scores).append(m.score)
        want = "ask Gemini" if expected is None else "/".join(expected)
        note = "" if ok else f"   (wanted: {want})"
        print(f"{'✓' if ok else '✗':2} {m.score:5.3f}  {m.how:<9}  {q[:52]:<52} -> {got or 'ask Gemini'}{note}")

    n = len(tests)
    print(f"\nAccuracy: {hits}/{n} = {hits / n:.0%}")
    checked = sum(config.CHECK_THRESHOLD <= s < config.ACCEPT_THRESHOLD for s in wrong_scores + should_match_scores)
    print(f"{checked} of {n} questions needed the double-check.")
    if wrong_scores:
        print(f"\nHighest score whose closest saved question was NOT right: {max(wrong_scores):.3f}"
              f"  -> keep ACCEPT_THRESHOLD above this.")
    if should_match_scores:
        print(f"Lowest score whose closest saved question WAS right:      {min(should_match_scores):.3f}"
              f"  -> keep CHECK_THRESHOLD below this.")


def main() -> int:
    if not config.GEMINI_API_KEY:
        print("GEMINI_API_KEY is missing. Copy .env.example to .env and paste your key.")
        return 1
    for slug in sys.argv[1:] or [s for s in TESTS if s in PROFILES]:
        if slug not in TESTS or slug not in PROFILES:
            print(f"No tests for {slug!r}. Choose from: {', '.join(TESTS)}")
            return 1
        run_tests(slug)
    return 0


if __name__ == "__main__":
    sys.exit(main())
