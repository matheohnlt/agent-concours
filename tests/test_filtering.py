from datetime import date

from agent.filtering import evaluate, stated_value, categorize
from agent.models import Contest


def mk(prizes, principle="Laissez vos coordonnées", tags=("Tirage au sort",), conditions="Résider en France",
       organizer="boulanger.com", comments=5):
    return Contest("t", "1", organizer, "https://x", list(prizes), principle, conditions,
                   date(2030, 1, 1), list(tags), comments)


def test_values():
    assert stated_value("1 iPhone 16 Pro (1229€)") == 1229
    assert stated_value("Des virements de 1 000 €") == 1000
    assert stated_value("1 PS5") is None


def test_categories():
    assert categorize("1 chèque de 500€") == "argent"
    assert categorize("1 carte cadeau Amazon de 200€") == "carte cadeau"
    assert categorize("1 carte cadeau Jardiland de 200€") == "carte cadeau"
    assert categorize("1 PlayStation 5") == "high-tech"
    assert categorize("1 Peugeot 208") == "gros lot"


def test_keep_money_and_tech():
    assert evaluate(mk(["1 chèque de 1500€"])).category == "argent"
    v = evaluate(mk(["1 PlayStation 5 Slim", "50 bons d'achat de 10€"]))
    assert v.keep and v.estimated and v.value == 450


def test_everything_worth_100_is_kept():
    # règle du 18/12 : tout lot d'au moins 100 €, quelle que soit la catégorie
    assert evaluate(mk(["1 séjour à l'île Maurice (6000€)"])).keep
    assert evaluate(mk(["1 couette + 2 oreillers (439€)"])).keep
    assert evaluate(mk(["15 week-ends de location de voiture Avis (300€)"])).keep
    assert evaluate(mk(["1 fauteuil valeur 250 €"])).keep
    assert evaluate(mk(["20 cartes cadeaux Airbnb de 1200€"])).category == "carte cadeau"
    assert evaluate(mk(["1 Thermomix TM7"])).value == 1400
    v = evaluate(mk(["1 guitare American Professional Jaguar + 1 processeur valeur 4 254 €"]))
    assert v.keep and v.category == "autre" and v.value == 4254
    assert not evaluate(mk(["10 places de cinéma (83€)"])).keep          # moins de 100 €


def test_not_real_prizes():
    assert not evaluate(mk(["5 bons de réduction Ikea de 2000 euros"])).keep
    assert not evaluate(mk(["1 bon de paris Winamax de 1000 euros"])).keep


def test_still_impossible():
    assert not evaluate(mk(["1 MacBook Air (1300€)"], principle="Suivez 2 comptes", tags=["Instagram"])).keep
    assert not evaluate(mk(["Des virements bancaires"], principle="Inscrivez-vous + répondez à des sondages")).keep
    assert not evaluate(mk(["1 iPhone 16"], conditions="Jeu ouvert aux titulaires d'une carte Mastercard")).keep
    assert not evaluate(mk(["1 iPhone 16 (900€)"], conditions="Réservé aux résidents de Belgique")).keep


def test_questions_and_no_purchase_are_tried():
    assert evaluate(mk(["1 chèque de 500€"], principle="Laissez vos coordonnées + répondez à 1 question")).keep
    assert evaluate(mk(["1 chèque de 500€"], principle="Jeu sans obligation d'achat : laissez vos coordonnées")).keep
    assert evaluate(mk(["1 chèque de 500€"], principle="Jouez sur la page du jeu")).keep


def test_foreign_values():
    assert stated_value("a Tremonti PRS guitar worth $1,500") == 1500
    assert stated_value("£250 Amazon voucher") == 250
    c = mk(["a $500 Amazon gift card"])
    c.currency = "USD"
    v = evaluate(c)
    assert v.keep and v.value == 430


def test_no_estimate_when_not_serious():
    assert not evaluate(mk(["1 iPhone 16"], organizer="inconnu", comments=0)).keep


def test_first_real_run_cases():
    assert evaluate(mk(["1 moto KTM 390 (6749€)"])).category == "gros lot"
    assert evaluate(mk(["1 virement de 10000€"])).category == "argent"
    assert evaluate(mk(["Inscrivez-vous : 1 chèque de 500€"], principle="Inscrivez-vous pour tenter votre chance")).keep


def test_estimates_not_fooled():
    assert evaluate(mk(["15 week-ends de location de voiture Avis"])).value == 300
    assert not evaluate(mk(["4 diffuseurs de parfum pour voiture"])).keep
    assert not evaluate(mk(["3 sacs de voyage"])).keep
    assert evaluate(mk(["1 séjour de 3 nuits pour 2 personnes en Suisse"])).value == 800
    assert evaluate(mk(["1 Peugeot 208"])).keep
    assert evaluate(mk(["1 voiture électrique"])).value == 15000


def test_dedupe_across_directories():
    from agent.main import dedupe
    a = mk(["6 bons d'achat Cdiscount de 500€"], organizer="cdiscount.com")
    a.source, a.source_id = "ledemondujeu", "1"
    b = mk(["6 bons d'achat Cdiscount de 500 euros"], organizer="Cdiscount")
    b.source, b.source_id = "jeuconcoursbiz", "2"
    other = mk(["1 TV (500€)"], organizer="Darty")
    other.source, other.source_id = "jeuconcoursbiz", "3"
    todo, twins = dedupe([(a, None), (b, None), (other, None)])
    assert [c.key for c, _ in todo] == ["ledemondujeu:1", "jeuconcoursbiz:3"]
    assert twins == {"ledemondujeu:1": ["jeuconcoursbiz:2"]}
