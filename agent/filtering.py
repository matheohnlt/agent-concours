"""Filtre : garde tout concours dont un lot vaut au moins 100 €.

Règle de Mathéo (18/12) : « dès qu'il y a un lot à plus de 100 €, on y va, pas de question à se poser ».
- aucune catégorie n'est exclue (voyages, électroménager, mode… comptent aussi) : seule la valeur compte ;
- seuls sont écartés les « lots » qui n'en sont pas (bons de réduction, remises) ;
- valeur estimée quand elle n'est pas indiquée, si le concours a l'air sérieux ;
- l'ordre de passage reste : argent, gros lots, high-tech, cartes cadeaux, puis le reste par valeur.
Restent impossibles à jouer seul : réseaux sociaux, achats, carte bancaire, SMS, courrier, envoi de photo,
panels de sondages, conditions qu'on ne remplit pas (client d'une enseigne, résident d'un autre pays…).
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

# ce qui n'est pas un vrai lot (on ne peut rien en faire sans acheter)
NOT_A_PRIZE = [
    r"\bbons? de reduction\b", r"\breductions?\b", r"\bremises?\b", r"\bcodes? promo\b", r"-\s?\d+\s?%",
    r"\bbons? de paris\b", r"\bparis sportifs?\b", r"\bfreebets?\b",
    r"\bsurprises?\b",
]

# cartes cadeaux : seulement les grosses enseignes utiles en France
GOOD_GIFT_CARDS = ["amazon", "fnac", "darty", "boulanger", "cdiscount", "apple", "playstation", "steam",
                   "xbox", "nintendo", "decathlon", "leclerc", "carrefour", "auchan", "visa", "mastercard",
                   "illicado", "kadeos", "wedoogift", "cadhoc", "ldlc", "materiel.net", "google play",
                   "e.leclerc", "intersport", "galeries lafayette", "printemps", "ikea", "zalando"]

# estimation quand la valeur n'est pas indiquée (prix neuf prudent, en euros)
ESTIMATES = [
    # un véhicule à gagner, pas « location de voiture » ni « diffuseur pour voiture »
    (r"^\W*(1|une?|\d+) (voitures?|vehicules?|automobiles?)\b|\btesla\b|\bpeugeot \d{3,4}\b|\bfiat 500\b|"
     r"\bmini cooper\b|^\W*(1|une?) (renault|citroen|dacia|toyota|volkswagen|kia|hyundai)\b", 15000),
    (r"^\W*(1|une?|\d+) (motos?|scooters?)\b", 3000),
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
    # ex-exclusions : comptent désormais dès 100 €
    (r"\bcroisieres?\b", 1500), (r"\b(\d+|une?) (voyage|sejour)s? .{0,40}\b(new york|japon|bali|maurice|maldives|"
     r"thailande|canada|antilles|reunion|mexique|caraibes|usa|etats-unis)\b", 2500),
    (r"\b(\d+|une?) (voyages?|sejours?)\b", 800), (r"\b(\d+|une?) week-?ends?\b", 300), (r"\bthermomix\b", 1400),
    (r"\bmonsieur cuisine\b", 400), (r"\brobot (cuiseur|patissier)\b", 400), (r"\bkitchenaid\b", 500),
    (r"\bdyson\b", 450), (r"\b(aspirateur|robot) (robot|laveur|aspirateur)\b", 300), (r"\baspirateurs?\b", 150),
    (r"\blave-(linge|vaisselle)\b", 450), (r"\b(refrigerateur|frigo)\b", 600),
    (r"\b(machine a cafe|expresso broyeur)\b", 350), (r"\b(canape|matelas)\b", 600),
    (r"\bvelos?\b", 400), (r"\bbarbecues?\b", 250), (r"\bweber\b", 400),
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
    r"\bsms\b", r"\bappelez\b", r"courrier", r"magasin", r"en boutique",
    r"parrain",
    # annuaires étrangers (anglais)
    r"\bfollow\b", r"\bretweet", r"\brepost", r"\bpurchase\b", r"\breceipt\b", r"\bupload\b", r"\bin-store\b",
    r"\btext (to|the word)\b", r"\bmail-in\b",
]
UNSUPPORTED_TAGS = ["instagram", "facebook", "tiktok", "twitter", "youtube", "snapchat", "x (twitter)",
                    "courrier", "sms", "magasin", "achat"]
UNSUPPORTED_CONDITIONS = [r"titulaires? d", r"clients?\b", r"adherents?", r"porteurs? de la carte",
                          r"abonnes?\b", r"membres?\b", r"resid\w* (en|a|au|du|de) (belgique|suisse|luxembourg|monaco|canada|quebec)"
                          r"(?! .*france)", r"reserve aux (belges|suisses|canadiens|luxembourgeois)", r"reserve aux (moins|mineurs)", r"necessite", r"ligne .{0,25}active", r"sur presentation", r"\b(moins de 18|mineurs?)\b"]


RANK = {"argent": 5, "gros lot": 4, "high-tech": 3, "carte cadeau": 2, "autre": 1}


RATES = {"USD": 0.86, "GBP": 1.15, "CAD": 0.62, "CHF": 1.07, "EUR": 1.0}   # conversion prudente en euros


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
    """Valeur unitaire du lot écrite dans la ligne : « (1229€) », « de 150€ », « worth $5,160 », « £500 »."""
    t = norm(line).replace("\u202f", " ").replace("\xa0", " ")
    num = r"(\d{1,3}(?:[ .,]\d{3})+|\d+)(?:[.,]\d{1,2}(?!\d))?"
    vals = []
    for m in re.finditer(num + r"\s?(?:€|euros?\b|eur\b|\$|dollars?\b|usd\b|£|gbp\b|chf\b)", t):
        vals.append(m.group(1))
    for m in re.finditer(r"(?:€|\$|£|usd|eur|chf)\s?" + num, t):
        vals.append(m.group(1))
    out = []
    for v in vals:
        try:
            out.append(int(re.sub(r"[ .,]", "", v)))
        except ValueError:
            pass
    # on prend le plus grand montant de la ligne
    return max(out) if out else None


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
        return "carte cadeau"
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
    tags = re.sub(r"sans (obligation d.)?achat", " ", " ".join(norm(t) for t in c.tags))
    if any(t in tags for t in UNSUPPORTED_TAGS):
        return False, "réseau social ou participation hors formulaire"
    p = norm(c.principle)
    p = re.sub(r"sans (obligation d.)?achat|no purchase (necessary|required)", " ", p)
    # questions et quiz : on tente quand même. Le navigateur répond si l'annuaire donne les réponses
    # ou si la question est un simple choix sans bonne réponse, et abandonne sinon.
    if _any(UNSUPPORTED_PRINCIPLE, p):
        return False, "participation impossible à automatiser proprement"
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
        if _any(NOT_A_PRIZE, t):
            continue
        cat = categorize(line) or "autre"
        val, est = stated_value(line), False
        if c.currency != "EUR" and val is not None:
            val = int(val * RATES.get(c.currency, 1.0))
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
             "autre": 0}.get(v.category, 0)
    return bonus + min(v.value, 20000) // 10
