from pathlib import Path

from agent.filtering import evaluate
from agent.sources.contestgirl import _next_page, parse_listing

HTML = (Path(__file__).parent / "fixtures" / "contestgirl_listing.html").read_text(encoding="utf-8")


def test_only_worldwide():
    got = parse_listing(HTML)
    assert [c.organizer for c in got] == ["Ultrean", "Joyshaper", "Lenovo"]
    assert all(c.country == "WW" and c.currency == "USD" for c in got)


def test_values_and_filter():
    ultrean, joy, lenovo = parse_listing(HTML)
    assert evaluate(ultrean).keep and evaluate(ultrean).value == 103       # 120 $ ≈ 103 €
    assert not evaluate(joy).keep                                          # réseau social
    v = evaluate(lenovo)
    assert v.keep and v.value == 1633 and lenovo.end_date.isoformat() == "2030-12-30"


def test_next():
    assert _next_page(HTML, "https://www.contestgirl.com/contests/contests.pl?f=s&c=us").endswith("page=2")
