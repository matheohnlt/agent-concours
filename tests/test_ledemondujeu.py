from pathlib import Path

from agent.sources.ledemondujeu import parse_listing

HTML = (Path(__file__).parent / "fixtures" / "ledemondujeu_listing.html").read_text(encoding="utf-8")


def test_parse_listing():
    items = parse_listing(HTML)
    assert [c.source_id for c in items] == ["386215", "400001", "384311", "386455"]
    m6, boul, mc, insta = items
    assert m6.organizer == "m6.fr"
    assert m6.end_date.isoformat() == "2030-12-27"
    assert m6.principle == "Laissez vos coordonnées"
    assert m6.url.endswith("toconc.php?c=386215")
    assert boul.prizes == ["1 PlayStation 5 Slim", "1 iPhone 16 Pro (1229€)", "50 bons d'achat de 10€"]
    assert boul.is_daily and boul.comments == 12
    assert "Mastercard" in mc.conditions
    assert "Instagram" in insta.tags
