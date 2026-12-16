"""Collecte des concours sur ledemondujeu.com (annuaire français, sans connexion).

La page liste les concours dans des balises <article> :
  h3 = organisateur, « Clôture le JJ/MM/AAAA », icônes (img alt = type, réseau, fréquence),
  h4 « Par tirage au sort » + <p> des lots, h4 « Principe » + <p>, h4 « Conditions » + <p>,
  lien « VOIR LE CONCOURS » vers toconc.php?c=ID qui redirige vers le site de l'organisateur.
"""
from __future__ import annotations

import re
import time
from datetime import date, datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag

from .. import config, log
from ..models import Contest

BASE = "https://www.ledemondujeu.com/"
CATEGORIES = ["concours-tirage-au-sort-{}.html", "concours-instants-gagnants-{}.html"]
MAX_PAGES = 80
LOG = log.get()


def fetch(session: requests.Session | None = None, max_pages: int = MAX_PAGES) -> list[Contest]:
    s = session or _session()
    found: dict[str, Contest] = {}
    for pattern in CATEGORIES:
        for page in range(1, max_pages + 1):
            url = urljoin(BASE, pattern.format(page))
            try:
                r = s.get(url, timeout=30)
            except requests.RequestException as e:
                LOG.warning("ledemondujeu: %s injoignable (%s)", url, e)
                break
            if r.status_code != 200:
                break
            items = parse_listing(r.text)
            new = [c for c in items if c.key not in found]
            if not new:
                break
            for c in new:
                found[c.key] = c
            time.sleep(1.0)   # politesse envers le site
    LOG.info("ledemondujeu: %d concours collectés", len(found))
    return list(found.values())


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"})
    return s


def parse_listing(html: str) -> list[Contest]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.find_all("article"):
        c = _parse_article(art)
        if c:
            out.append(c)
    return out


def _lines(tag: Tag | None) -> list[str]:
    if not tag:
        return []
    text = tag.get_text("\n", strip=True)
    return [re.sub(r"\s+", " ", l).strip() for l in text.split("\n") if l.strip()]


def _section(art: Tag, title_re: str) -> Tag | None:
    for h in art.find_all("h4"):
        if re.search(title_re, h.get_text(" ", strip=True), re.I):
            return h.find_next_sibling("p") or h.find_next("p")
    return None


def _parse_article(art: Tag) -> Contest | None:
    link = art.find("a", href=re.compile(r"toconc\.php\?c=\d+"))
    if not link:
        return None
    cid = re.search(r"c=(\d+)", link["href"]).group(1)
    h3 = art.find("h3")
    organizer = h3.get_text(" ", strip=True) if h3 else ""

    end = None
    m = re.search(r"Cl[ôo]ture le (\d{2}/\d{2}/\d{4})", art.get_text(" ", strip=True))
    if m:
        try:
            end = datetime.strptime(m.group(1), "%d/%m/%Y").date()
        except ValueError:
            pass

    tags = sorted({img.get("alt", "").strip() for img in art.find_all("img") if img.get("alt")})
    # bandeaux d'information (« Jeu ouvert aux titulaires d'une carte Mastercard »…)
    extra = []
    for h4 in art.find_all("h4"):
        prev = h4.find_previous_sibling()
        if prev is not None and prev.name not in ("p", "h4"):
            t = prev.get_text(" ", strip=True)
            if t and "Cl" not in t[:3]:
                extra.append(t)

    prize_p = None
    for h in art.find_all("h4"):
        t = h.get_text(" ", strip=True).lower()
        if t.startswith("par ") or "instant" in t or "gagnant" in t or "tirage" in t:
            prize_p = h.find_next_sibling("p") or h.find_next("p")
            break

    comments = 0
    for b in art.find_all(["button", "a", "span"]):
        mm = re.search(r"Commentaires\s*(\d+)", b.get_text(" ", strip=True))
        if mm:
            comments = int(mm.group(1))
            break

    return Contest(
        source="ledemondujeu",
        source_id=cid,
        organizer=organizer,
        url=urljoin(BASE, link["href"]),
        prizes=_lines(prize_p),
        principle=" ".join(_lines(_section(art, r"^Principe"))),
        conditions=" ".join(_lines(_section(art, r"^Conditions")) + extra),
        end_date=end,
        tags=tags,
        comments=comments,
    )


def is_open(c: Contest, today: date | None = None) -> bool:
    return c.end_date is None or c.end_date >= (today or date.today())
