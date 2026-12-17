"""Collecte des concours sur jeu-concours.biz (annuaire français, sans connexion).

Chaque concours est un <article> : h3 = organisateur + lien « concours-clos-le-JJ-MM-AAAA.html »,
icônes (img alt), h5 « Cadeaux à gagner » + <p> (lignes « • … valeur 296 € »),
h5 « Principe du concours » + <p>, h5 « Réponses » + <p>, bandeaux d'alerte (role=alert),
lien « PARTICIPER » vers concours/ID.html qui redirige vers le site de l'organisateur.
"""
from __future__ import annotations

import re
import time
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag

from .. import config, log
from ..models import Contest

BASE = "https://www.jeu-concours.biz/"
PAGES = ["nouveaux-concours.html", "concours-bientot-clos.html", "meilleursconcours.php", "tirageausort.php",
         "quotidien.php", "jeux-concours-gagner-high-tech-hi-fi-smartphones-6.html"]
LOG = log.get()


def fetch(session: requests.Session | None = None) -> list[Contest]:
    s = session or requests.Session()
    s.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"})
    found: dict[str, Contest] = {}
    for page in PAGES:
        try:
            r = s.get(urljoin(BASE, page), timeout=30)
        except requests.RequestException as e:
            LOG.warning("jeu-concours.biz: %s injoignable (%s)", page, e)
            continue
        if r.status_code != 200:
            continue
        for c in parse_listing(r.text):
            found.setdefault(c.key, c)
        time.sleep(1.0)
    LOG.info("jeu-concours.biz: %d concours collectés", len(found))
    return list(found.values())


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
