from webapp1.query_glossary import expand_query


def test_student_wording_gets_rulebook_terms():
    assert expand_query("Kako se ponavlja midterm") == "Kako se ponavlja midterm (parcijalni ispit)"
    assert expand_query("Kako zamrznuti godinu?") == "Kako zamrznuti godinu? (mirovanje)"
    assert expand_query("Koliko kredita ima semestar i kad je finale?") == \
        "Koliko kredita ima semestar i kad je finale? (zavrsni ispit, ECTS)"
    assert expand_query("Kad je međuispit?") == "Kad je međuispit? (parcijalni ispit)"


def test_questions_without_student_wording_are_unchanged():
    for q in ("Koliko puta mogu izaći na isti ispit?", "Kako dobiti stipendiju?", "What is the final grade?",
              "Kada je parcijalni ispit?"):
        assert expand_query(q) == q


def test_expansion_does_not_change_the_detected_language():
    import sys
    from webapp1.config import CHATBOT_DIR
    sys.path.insert(0, str(CHATBOT_DIR))
    from text_utils import detect_language
    for q in ("How do I retake a midterm?", "How many credits is my thesis?"):
        assert detect_language(expand_query(q)) == detect_language(q) == "en"
