"""Concours du monde entier ouverts à l'international, via contestgirl.com (annuaire nord-américain, sans connexion).

On ne garde que les concours dont l'éligibilité affichée dit « international » ou « worldwide » : les autres
sont réservés aux résidents des États-Unis ou du Canada, et un gain serait refusé à une adresse française.

L'annuaire publie chaque concours dans un bloc qui contient un lien « countHits.pl » (redirection vers le site
de l'organisateur), le lot (« worth $1,500 »), la date de fin (« December 21, 2026 ») et l'éligibilité.
On lit le texte de chaque bloc plutôt que des classes CSS, pour résister aux changements de mise en page.
"""
from __future__ import annotations

import re
import time
from datetime import datetime
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Tag

from .. import config, log
from ..models import Contest

BASE = "https://www.contestgirl.com/"
# f = fréquence (s simple, d quotidien, w hebdo, m mensuel, o autre) ; c = pays de l'annuaire
LISTS = [f"contests/contests.pl?f={f}&c={c}&b=nb&sort=p&ar=na&s=_" for c in ("us", "ca") for f in "sdwmo"]
MAX_PAGES = 12
WORLDWIDE = re.compile(r"\b(international(ly)?|world\s?-?wide|all countries|open globally|global giveaway)\b", re.I)
NOT_FOR_US = re.compile(r"(exclud\w*|except|not open to|void in)[^.]{0,60}\b(france|europe|eu)\b", re.I)
DATE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
                  r"\s+(\d{1,2}),?\s+(\d{4})\b")
LOG = log.get()


def fetch(session: requests.Session | None = None) -> list[Contest]:
    s = session or requests.Session()
    s.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "en-US,en;q=0.8,fr;q=0.6"})
    found: dict[str, Contest] = {}
    seen_blocks = 0
    for lst in LISTS:
        url = urljoin(BASE, lst)
        for _ in range(MAX_PAGES):
            try:
                r = s.get(url, timeout=30)
            except requests.RequestException as e:
                LOG.warning("contestgirl: %s injoignable (%s)", url, e)
                break
            if r.status_code != 200:
                LOG.warning("contestgirl: %s a répondu %s", url, r.status_code)
                break
            blocks = parse_listing(r.text, keep_all=True)
            seen_blocks += len(blocks)
            for c in blocks:
                if c.country == "WW":
                    found.setdefault(c.key, c)
            time.sleep(1.0)
            nxt = _next_page(r.text, url)
            if not blocks or not nxt:
                break
            url = nxt
    LOG.info("contestgirl: %d concours ouverts à l'international (sur %d lus)", len(found), seen_blocks)
    return list(found.values())


def _container(a: Tag) -> Tag:
    """Plus grand ancêtre du lien qui ne contient qu'un seul concours."""
    node = a
    while node.parent is not None and node.parent.name not in ("body", "html", "[document]"):
        if len(node.parent.find_all("a", href=re.compile(r"countHits\.pl"))) > 1:
            break
        node = node.parent
    return node


def parse_listing(html: str, keep_all: bool = False) -> list[Contest]:
    soup = BeautifulSoup(html, "lxml")
    out, done = [], set()
    for a in soup.find_all("a", href=re.compile(r"countHits\.pl")):
        q = parse_qs(urlparse(a["href"]).query)
        cid = (q.get("chi") or [""])[0] or re.sub(r"\W", "", a["href"])[-12:]
        if cid in done:
            continue
        done.add(cid)
        box = _container(a)
        text = re.sub(r"\s+", " ", box.get_text(" ", strip=True))
        title = a.get_text(" ", strip=True) or text[:80]
        sponsor = title.split("--")[0].strip()
        end = None
        m = DATE.search(text)
        if m:
            try:
                end = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y").date()
            except ValueError:
                pass
        ww = bool(WORLDWIDE.search(text)) and not NOT_FOR_US.search(text)
        if not ww and not keep_all:
            continue
        prize = _prize(text, title)
        tags = []
        if "(Social Media)" in title or re.search(r"\bsocial media\b", text, re.I):
            tags.append("instagram")      # concours à faire sur un réseau social : on ne sait pas le jouer seul
        if re.search(r"\bdaily\b", text, re.I):
            tags.append("Fréquence quotidienne")
        if re.search(r"\bweekly\b", text, re.I):
            tags.append("Fréquence hebdomadaire")
        out.append(Contest(
            source="contestgirl", source_id=cid, organizer=sponsor, url=urljoin(BASE, a["href"]),
            prizes=[prize], principle="", conditions="", end_date=end, tags=tags, comments=3,
            currency="CAD" if "c=ca" in a["href"] else "USD", country="WW" if ww else "US",
        ))
    return out


def _prize(text: str, title: str) -> str:
    m = re.search(r"\b(?:win|prize[s]? (?:is|are|of)|grand prize[^.]{0,10}is)\b([^.]{5,220})", text, re.I)
    p = (m.group(1) if m else title).strip(" :")
    v = re.search(r"(?:worth|valued at|ARV[: ]*|value[: ]*)\s*(\$\s?[\d,]+)", text, re.I)
    if v and v.group(1) not in p:
        p += f" ({v.group(1).replace(' ', '')})"
    return p


def _next_page(html: str, url: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    for a in soup.find_all("a", href=True):
        t = a.get_text(" ", strip=True).lower()
        if t in ("next", "next page", "next >", "next »", ">", "»") or t.startswith("next "):
            nxt = urljoin(url, a["href"])
            if nxt != url and "contestgirl.com" in nxt:
                return nxt
    return None
