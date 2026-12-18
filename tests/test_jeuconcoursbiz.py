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


def test_pages_cover_whole_site():
    from datetime import date
    from agent.sources.jeuconcoursbiz import _all_pages
    pages = _all_pages(date(2026, 12, 18))
    assert "jeux-concours/" in pages and "instants-gagnants.php" in pages
    assert "nouveaux-concours-17-12-2026.html" in pages and "concours-clos-le-19-12-2026.html" in pages
    assert len(pages) > 100


def test_next_page():
    from agent.sources.jeuconcoursbiz import next_page
    html = '<a href="/jeux-concours/?page=1">1</a><a href="/jeux-concours/?page=2">Suivant</a>'
    assert next_page(html, "https://www.jeu-concours.biz/jeux-concours/") == \
        "https://www.jeu-concours.biz/jeux-concours/?page=2"
    assert next_page("<p>rien</p>", "https://www.jeu-concours.biz/x") is None


def test_fetch_follows_pages(monkeypatch):
    from agent.sources import jeuconcoursbiz as j
    page1 = HTML + '<a rel="next" href="p2.html">Suivant</a>'
    page2 = HTML.replace("concours/", "concours/9")

    class R:
        def __init__(self, t): self.text, self.status_code = t, 200

    class S:
        headers = {}
        calls = []
        def get(self, url, timeout=0):
            self.calls.append(url)
            return R(page1 if url.endswith("a.html") else page2 if url.endswith("p2.html") else "")
    monkeypatch.setattr(j.time, "sleep", lambda s: None)
    got = j.fetch(S(), pages=["a.html"])
    assert len(got) == 4
