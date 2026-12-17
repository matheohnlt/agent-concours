"""Filtre : garde les concours dont un lot pertinent vaut au moins 100 €.

Règles voulues par Mathéo :
- priorité à l'argent, puis high-tech, consoles, grosses cartes cadeaux utilisables en France, très gros lots (voitures) ;
- pas de voyage, d'électroménager, de mode ;
- valeur estimée quand elle n'est pas indiquée, seulement si le concours a l'air sérieux.
Seuls les concours « laissez vos coordonnées » sur un site web sont joués (pas de réseau social, pas de quiz,
pas d'inscription à un panel de sondages, pas d'achat ni de carte bancaire).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from . import config
from .models import Contest


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


# --- catégories de lots (mots normalisés, sans accents) ---------------------------------------
MONEY = [r"\bcheques?\b", r"\bvirements?\b", r"\bpaypal\b", r"\bcash\b", r"\bespeces\b",
         r"\bsommes? d.argent\b", r"\bargent\b", r"\b\d[\d\s.]*\s?(€|euros?)\b(?! de reduction)",
         r"\bcartes? (cadeaux?|prepayees?|visa|mastercard)\b", r"\bbons? d.achat\b", r"\be-?cartes? cadeaux?\b",
         r"\bcredit d.achat\b"]
TECH = [r"\biphone\b", r"\bsmartphones?\b", r"\bsamsung galaxy\b", r"\bgalaxy\b", r"\bpixel\b",
        r"\bmacbook\b", r"\bordinateurs?\b", r"\bpc (portable|gamer)\b", r"\blaptop\b", r"\bipad\b",
        r"\btablettes?\b", r"\btelevise?u?r?s?\b", r"\btv\b", r"\boled\b", r"\bvideoprojecteur\b",
        r"\bconsoles?\b", r"\bps5\b", r"\bplaystation\b", r"\bxbox\b", r"\bnintendo\b", r"\bswitch\b",
        r"\bsteam deck\b", r"\bairpods\b", r"\bcasques? (audio|sans fil|bose|sony|beats|gaming)\b",
        r"\bapple watch\b", r"\bmontres? connectees?\b", r"\bgopro\b", r"\bdrones?\b", r"\bdji\b",
        r"\bappareils? photo\b", r"\breflex\b", r"\bhybride\b", r"\benceintes?\b", r"\bsonos\b",
        r"\bbarre de son\b", r"\bmeta quest\b", r"\bcasque vr\b", r"\btrottinettes? electriques?\b",
        r"\bvelos? electriques?\b", r"\bvae\b", r"\bcarte graphique\b", r"\becran\b",
        r"\bconnectee?s?\b", r"\bcameras?\b", r"\bimprimante 3d\b", r"\bstation electrique\b", r"\bbatterie externe\b"]
BIG = [r"\b(1|une?|\d+) (voitures?|vehicules?|automobiles?|motos?|scooters?)\b", r"\blot moto\b",
       r"\btesla\b", r"\bpeugeot \d{3,4}\b", r"\brenault\b", r"\bfiat 500\b", r"\bmini cooper\b"]

EXCLUDE = [
    # voyages / séjours
    r"\bsejours?\b", r"\bvoyages?\b", r"\bnuits?\b", r"\bweek-?ends?\b", r"\bcroisieres?\b", r"\bvols?\b",
    r"\bhotel\b", r"\bhebergement\b", r"\bairbnb\b", r"\bcircuit\b", r"\bescapade\b", r"\bvacances\b",
    # électroménager / maison
    r"\baspirateurs?\b", r"\blave-", r"\brefrigerateur\b", r"\bfrigo\b", r"\bcafetiere\b", r"\bexpresso\b",
    r"\bthermomix\b", r"\bmonsieur cuisine\b", r"\bfriteuse\b", r"\bairfryer\b", r"\bmicro-?ondes\b",
    r"\bfour\b", r"\bplancha\b", r"\brobot (cuiseur|patissier|aspirateur)\b", r"\bblender\b",
    r"\bcouettes?\b", r"\boreillers?\b", r"\bmatelas\b", r"\bliterie\b", r"\bmeubles?\b", r"\bcanape\b",
    # mode / beauté
    r"\bvetements?\b", r"\btenues?\b", r"\bt-?shirts?\b", r"\btee-?shirts?\b", r"\bsacs?\b", r"\bchaussures?\b",
    r"\bbaskets?\b", r"\bsneakers?\b", r"\bbijoux?\b", r"\bmaquillage\b", r"\bcosmetiques?\b",
    r"\bparfums?\b", r"\bsoins?\b", r"\bbeaute\b",
    # sans intérêt
    r"\bplaces? de cinema\b", r"\bplaces? de concert\b", r"\binvitations?\b", r"\bbebe\b", r"\bpoussette\b",
    r"\babonnements?\b", r"\bgoodies\b", r"\bentrees?\b", r"\bbillets?\b", r"\bpass\b",
    r"\bcoffrets?\b", r"\bpaniers? gourmands?\b", r"\bvins?\b", r"\bchampagne\b",
    # vu au premier passage réel
    r"\blocations?\b", r"\btraversees?\b", r"\bgetyourguide\b", r"\bbons? de reduction\b", r"\breduction\b",
    r"\bremise\b", r"\bwinamax\b", r"\bbons? de paris\b", r"\bparis sportifs?\b", r"\bvestes?\b",
    r"\bjeux? .{0,40}sur (ps5|ps4|xbox|switch|pc)\b", r"\bkit\b", r"\baccessoires?\b", r"\bsurprises?\b",
]

# cartes cadeaux : seulement les grosses enseignes utiles en France
GOOD_GIFT_CARDS = ["amazon", "fnac", "darty", "boulanger", "cdiscount", "apple", "playstation", "steam",
                   "xbox", "nintendo", "decathlon", "leclerc", "carrefour", "auchan", "visa", "mastercard",
                   "illicado", "kadeos", "wedoogift", "cadhoc", "ldlc", "materiel.net", "google play",
                   "e.leclerc", "intersport", "galeries lafayette", "printemps", "ikea", "zalando"]

# estimation quand la valeur n'est pas indiquée (prix neuf prudent, en euros)
ESTIMATES = [
    (r"\b(voiture|vehicule|automobile|tesla)\b", 15000), (r"\b(moto|scooter)\b", 3000),
    (r"\biphone \d+ pro\b", 1100), (r"\biphone\b", 800), (r"\bmacbook\b", 1100), (r"\bipad pro\b", 1000),
    (r"\bipad\b", 400), (r"\bsamsung galaxy s\d+", 800), (r"\bgalaxy\b", 400), (r"\bpixel\b", 600),
    (r"\bps5\b|\bplaystation 5\b", 450), (r"\bxbox series x\b", 450), (r"\bxbox\b", 300),
    (r"\bnintendo switch 2\b|\bswitch 2\b", 470), (r"\bnintendo switch\b|\bswitch\b", 300),
    (r"\bsteam deck\b", 420), (r"\bconsoles?\b", 300), (r"\bmeta quest\b|\bcasque vr\b", 350),
    (r"\b(ordinateur|pc portable|laptop|pc gamer)\b", 700), (r"\btablettes?\b", 250),
    (r"\b(televiseur|tv|oled)\b", 500), (r"\bvideoprojecteur\b", 400), (r"\bairpods pro\b", 250),
    (r"\bairpods\b", 150), (r"\bapple watch\b", 400), (r"\bmontres? connectees?\b", 200),
    (r"\bgopro\b", 350), (r"\b(drone|dji)\b", 400), (r"\b(appareil photo|reflex|hybride)\b", 600),
    (r"\bsonos\b", 300), (r"\bbarre de son\b", 250), (r"\btrottinettes? electriques?\b", 350),
    (r"\b(velos? electriques?|vae)\b", 1200), (r"\bsmartphones?\b", 300),
]

# types de participation qu'on sait faire seul : un formulaire de coordonnées
UNSUPPORTED_PRINCIPLE = [
    r"instagram", r"facebook", r"tiktok", r"twitter", r"\bx\.com\b", r"youtube", r"snapchat", r"linkedin",
    r"suivez", r"abonnez", r"aimez", r"likez", r"commentez", r"partagez", r"taguez", r"identifiez",
    r"sondages?", r"enquetes?", r"panel", r"missions?", r"creez (un|votre) compte",
    r"achat", r"achetez", r"ticket de caisse", r"preuve d.achat", r"code[- ]barre", r"code unique",
    r"carte (bancaire|mastercard|visa|de fidelite)", r"telecharge[rz] l.appli", r"application mobile",
    r"envoyez (une|votre|vos) (photo|video|dessin)", r"\bphotos? de vous\b", r"dessin", r"redigez", r"racontez",
    r"trouvez les \d+ differences", r"actions demandees", r"visiter des pages",
    r"sms", r"appel(ez)?", r"courrier", r"\bquiz\b", r"repondez", r"question", r"magasin", r"en boutique",
    r"parrain",
]
UNSUPPORTED_TAGS = ["instagram", "facebook", "tiktok", "twitter", "youtube", "snapchat", "x (twitter)",
                    "courrier", "sms", "magasin", "achat", "quiz", "question"]
UNSUPPORTED_CONDITIONS = [r"titulaires? d", r"clients?\b", r"adherents?", r"porteurs? de la carte",
                          r"abonnes?\b", r"membres?\b", r"residant (en|a) (belgique|suisse|luxembourg|monaco)"
                          r"(?! .*france)", r"reserve aux (moins|mineurs)", r"necessite", r"ligne .{0,25}active", r"sur presentation", r"\b(moins de 18|mineurs?)\b"]


RESALE_MIN_EUR = 300   # au-delà, un lot non exclu vaut le coup même hors catégorie (il se revend)
RANK = {"argent": 5, "gros lot": 4, "high-tech": 3, "carte cadeau": 2, "revendable": 1}


@dataclass
class Verdict:
    keep: bool
    reason: str
    value: int = 0
    prize: str = ""
    estimated: bool = False
    category: str = ""


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


def stated_value(line: str) -> int | None:
    """Valeur unitaire du lot écrite dans la ligne : « (1229€) », « de 150€ », « (65€ chacun) »."""
    t = norm(line).replace(" ", " ").replace("\xa0", " ")
    vals = []
    for m in re.finditer(r"(\d{1,3}(?:[ .]\d{3})*|\d+)(?:,\d+)?\s?(?:€|euros?|eur\b)", t):
        try:
            vals.append(int(m.group(1).replace(" ", "").replace(".", "")))
        except ValueError:
            pass
    if not vals:
        return None
    # « (2500€) » à la fin = valeur totale du lot ; sinon on prend le plus grand montant
    return max(vals)


def estimate_value(line: str) -> int | None:
    t = norm(line)
    for pat, v in ESTIMATES:
        if re.search(pat, t):
            return v
    return None


def categorize(line: str) -> str:
    t = norm(line)
    if _any(BIG, t):
        return "gros lot"
    if re.search(r"cartes? cadeaux?|bons? d.achat|e-?cartes?|credit d.achat", t):
        return "carte cadeau" if any(g in t for g in GOOD_GIFT_CARDS) or "visa" in t else ""
    if _any(MONEY, t):
        return "argent"
    if _any(TECH, t):
        return "high-tech"
    return ""


def looks_serious(c: Contest) -> bool:
    """Concours sérieux = organisateur identifiable (nom de domaine), date de fin, au moins un avis."""
    org = norm(c.organizer)
    return bool(c.end_date) and ("." in org or c.comments >= 3)


def supported(c: Contest) -> tuple[bool, str]:
    tags = " ".join(norm(t) for t in c.tags)
    if any(t in tags for t in UNSUPPORTED_TAGS):
        return False, "réseau social ou participation hors formulaire"
    p = norm(c.principle)
    if c.answers and re.search(r"questions?|quiz|repondez", p) and not re.search(r"change chaque jour", p):
        # l'annuaire publie les réponses : on peut répondre au questionnaire
        p = re.sub(r"\+?\s*(repondez a )?(\d+ )?(questions?|quiz)", " ", p)
        p = re.sub(r"repondez", " ", p)
    if _any(UNSUPPORTED_PRINCIPLE, p):
        return False, "participation impossible à automatiser proprement"
    if "coordonnees" not in p and "formulaire" not in p and "inscri" not in p and p:
        return False, f"principe inconnu : {c.principle[:60]}"
    if _any(UNSUPPORTED_CONDITIONS, norm(c.conditions)):
        return False, "conditions non remplies"
    return True, ""


def evaluate(c: Contest) -> Verdict:
    ok, why = supported(c)
    if not ok:
        return Verdict(False, why)
    best: Verdict | None = None
    serious = looks_serious(c)
    for line in c.prizes:
        t = norm(line)
        if _any(EXCLUDE, t):
            continue
        cat = categorize(line)
        val, est = stated_value(line), False
        if not cat and val is not None and val >= RESALE_MIN_EUR:
            cat = "revendable"      # gros lot non exclu qui se revend bien (guitare à 4 000 €…)
        if not cat:
            continue
        if val is None and serious:
            val, est = estimate_value(line), True
        if val is None or val < config.MIN_VALUE_EUR:
            continue
        v = Verdict(True, "ok", val, line, est, cat)
        if best is None or (RANK[cat], val) > (RANK[best.category], best.value):
            best = v
    return best or Verdict(False, "aucun lot pertinent d'au moins 100 €")


def score(v: Verdict) -> int:
    """Pour trier : argent d'abord, puis valeur."""
    bonus = {"argent": 3000, "gros lot": 2000, "high-tech": 1000, "carte cadeau": 500,
             "revendable": 300}.get(v.category, 0)
    return bonus + min(v.value, 20000) // 10
