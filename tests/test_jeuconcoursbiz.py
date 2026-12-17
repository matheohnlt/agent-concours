from pathlib import Path

from agent.filtering import evaluate
from agent.sources.jeuconcoursbiz import parse_listing

HTML = (Path(__file__).parent / "fixtures" / "jeuconcoursbiz_listing.html").read_text(encoding="utf-8")


def test_parse():
    tv, sfr = parse_listing(HTML)
    assert tv.organizer == "Son-Vidéo" and tv.end_date.isoformat() == "2030-12-23"
    assert tv.prizes[0].startswith("1 téléviseur") and tv.answers == ["R1 : Sylvester Stallone", "R2 : 3",
                                                                       "R3 : Sylvester Stallone"]
    assert sfr.is_daily and "SFR" in sfr.conditions


def test_filter():
    tv, sfr = parse_listing(HTML)
    assert not evaluate(sfr).keep          # réservé aux clients SFR


def test_quiz_allowed_with_answers():
    tv, _ = parse_listing(HTML)
    v = evaluate(tv)
    assert v.keep and v.value == 890


def test_subsidiary_estimate():
    from agent.sources.jeuconcoursbiz import _answers
    assert _answers(["R1 : Anvers", "Estimation: +/- 8000 participants."]) == ["R1 : Anvers", "R2 : 8000"]
