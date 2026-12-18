"""Collecte des concours sur jeu-concours.biz (annuaire français, sans connexion).

Chaque concours est un <article> : h3 = organisateur + lien « concours-clos-le-JJ-MM-AAAA.html »,
icônes (img alt), h5 « Cadeaux à gagner » + <p> (lignes « • … valeur 296 € »),
h5 « Principe du concours » + <p>, h5 « Réponses » + <p>, bandeaux d'alerte (role=alert),
lien « PARTICIPER » vers concours/ID.html qui redirige vers le site de l'organisateur.
"""
from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag

from .. import config, log
from ..models import Contest

BASE = "https://www.jeu-concours.biz/"
# Le site annonce ~1 800 concours en cours. Jusqu'au 17/12 on ne lisait que 6 pages (~220 concours) :
# on parcourt maintenant toutes les catégories de lots, les fréquences, les étoiles, les nouveautés
# des 3 dernières semaines et les clôtures des 2 prochains mois (les doublons sont fusionnés).
PAGES = [
    "jeux-concours/", "nouveaux-concours.html", "concours-bientot-clos.html", "meilleursconcours.php",
    "tirageausort.php", "instants-gagnants.php", "quotidien.php", "hebdomadaire.php", "mensuel.php",
    "concours-5etoiles.php", "concours-4etoiles.php", "concours-3etoiles.php", "concours-1a2etoiles.php",
    "jeux-concours-gagner-argent-bons-achat-1.html", "jeux-concours-gagner-high-tech-hi-fi-smartphones-6.html",
    "jeux-concours-gagner-pc-informatique-14.html", "jeux-concours-gagner-consoles-de-jeux-video-7.html",
    "jeux-concours-gagner-voitures-motos-velos-trottinettes-10.html", "jeux-concours-gagner-voyages-et-sejours-11.html",
    "jeux-concours-gagner-maison-deco-19.html", "jeux-concours-gagner-cuisine-gastronomie-5.html",
    "jeux-concours-gagner-bijoux-beaute-2.html", "jeux-concours-gagner-vetements-lingerie-4.html",
    "jeux-concours-gagner-enfants-jouets-20.html", "jeux-concours-gagner-bebes-puericulture-13.html",
    "jeux-concours-gagner-sports-materiel-places-match-15.html", "jeux-concours-gagner-coffrets-cadeaux-17.html",
    "jeux-concours-gagner-loisirs-activites-18.html", "jeux-concours-gagner-inclassables-12.html",
    "calendrier-de-l-avent.php",
]
NEW_DAYS_BACK = 21
CLOSING_DAYS_AHEAD = 60
MAX_PAGES_PER_LISTING = 8
LOG = log.get()


def _all_pages(today: date | None = None) -> list[str]:
    today = today or date.today()
    pages = list(PAGES)
    pages += [f"nouveaux-concours-{(today - timedelta(days=d)):%d-%m-%Y}.html" for d in range(1, NEW_DAYS_BACK + 1)]
    pages += [f"concours-clos-le-{(today + timedelta(days=d)):%d-%m-%Y}.html" for d in range(1, CLOSING_DAYS_AHEAD + 1)]
    return pages


def fetch(session: requests.Session | None = None, pages: list[str] | None = None) -> list[Contest]:
    s = session or requests.Session()
    s.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"})
    found: dict[str, Contest] = {}
    seen: set[str] = set()
    for page in pages or _all_pages():
        url = urljoin(BASE, page)
        for _ in range(MAX_PAGES_PER_LISTING):
            if url in seen:
                break
            seen.add(url)
            try:
                r = s.get(url, timeout=30)
            except requests.RequestException as e:
                LOG.warning("jeu-concours.biz: %s injoignable (%s)", url, e)
                break
            if r.status_code != 200:
                break
            items = parse_listing(r.text)
            new = [c for c in items if c.key not in found]
            for c in new:
                found[c.key] = c
            time.sleep(0.7)
            nxt = next_page(r.text, url)
            closed = sum(1 for c in items if c.end_date and c.end_date < date.today())
            if not items or not nxt or closed * 2 > len(items):
                break                      # fin de liste, ou on arrive dans les concours terminés
            url = nxt
    LOG.info("jeu-concours.biz: %d concours collectés (%d pages lues)", len(found), len(seen))
    return list(found.values())


def next_page(html: str, url: str) -> str | None:
    """Lien « page suivante » s'il existe (rel=next, « Suivant », « » »)."""
    soup = BeautifulSoup(html, "lxml")
    a = soup.find("a", rel="next") or soup.find("link", rel="next")
    if not a:
        for cand in soup.find_all("a", href=True):
            t = cand.get_text(" ", strip=True).lower()
            if t in ("suivant", "suivante", "page suivante", "»", "›", ">", "next") or t.startswith("suivant"):
                a = cand
                break
    if not a or not a.get("href"):
        return None
    nxt = urljoin(url, a["href"])
    return nxt if nxt != url and "jeu-concours.biz" in nxt else None


def _lines(tag: Tag | None) -> list[str]:
    if not tag:
        return []
    out = []
    for l in tag.get_text("\n", strip=True).split("\n"):
        l = re.sub(r"\s+", " ", l).strip().lstrip("•").strip()
        if l:
            out.append(l)
    return out


def _after(art: Tag, title_re: str) -> Tag | None:
    for h in art.find_all(["h4", "h5", "h6"]):
        if re.search(title_re, h.get_text(" ", strip=True), re.I):
            return h.find_next("p")
    return None


def _answers(lines: list[str]) -> list[str]:
    """« R1 : Anvers », puis « Estimation: +/- 8000 participants » pour la question subsidiaire."""
    out = [a for a in lines if re.match(r"R\d+\s*:", a)]
    for a in lines:
        m = re.match(r"Estimation\s*:?\s*(?:\+/-|environ|~)?\s*([\d  .]+)", a, re.I)
        if m:
            out.append("R%d : %s" % (len(out) + 1, re.sub(r"\D", "", m.group(1))))
    return out


def parse_listing(html: str) -> list[Contest]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.find_all("article"):
        link = art.find("a", href=re.compile(r"concours/(\d+)\.html"))
        if not link:
            continue
        cid = re.search(r"concours/(\d+)\.html", link["href"]).group(1)
        h3 = art.find("h3")
        org = h3.find("a").get_text(" ", strip=True) if h3 and h3.find("a") else ""
        end = None
        clos = art.find("a", href=re.compile(r"concours-clos-le-\d{2}-\d{2}-\d{4}"))
        if clos:
            d = re.search(r"(\d{2}-\d{2}-\d{4})", clos["href"]).group(1)
            end = datetime.strptime(d, "%d-%m-%Y").date()
        tags = sorted({i.get("alt", "").strip() for i in art.find_all("img") if i.get("alt")})
        alerts = [a.get_text(" ", strip=True) for a in art.select('[role=alert], .alert')]
        comments = 0
        m = re.search(r"COMMENTEZ CE JEU\s*(\d+)", art.get_text(" ", strip=True), re.I)
        if m:
            comments = int(m.group(1))
        answers = _lines(_after(art, r"^R[ée]ponses"))
        out.append(Contest(
            source="jeuconcoursbiz", source_id=cid, organizer=org, url=urljoin(BASE, link["href"]),
            prizes=[l for l in _lines(_after(art, r"Cadeaux")) if not l.endswith(":")],
            principle=" ".join(_lines(_after(art, r"^Principe"))),
            conditions=" ".join(alerts), end_date=end, tags=tags, comments=comments,
            answers=_answers(answers),
        ))
    return out
