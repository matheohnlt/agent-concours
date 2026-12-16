"""Gestion de la boîte mail dédiée (GMX, IMAP standard).

- trie le courrier dans des dossiers : « Concours Gagné », « Concours Confirmations », « Concours Pubs », « Concours Suspect » ;
- clique (simple requête web) sur les liens de confirmation, seulement pour les sites où l'agent a joué ;
- n'ouvre jamais de pièce jointe, n'exécute rien ;
- prévient Mathéo par mail (sur son adresse principale) à chaque gain probable ;
- met à la corbeille les pubs de plus de 30 jours.
"""
from __future__ import annotations

import email
import imaplib
import re
from datetime import date, timedelta
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parseaddr
from html import unescape
from urllib.parse import urlparse

import requests

from . import config, log, notify
from .storage import History

LOG = log.get()
FOLDERS = {"win": "Concours Gagné", "confirm": "Concours Confirmations", "ads": "Concours Pubs",
           "suspect": "Concours Suspect"}
TRASH_NAMES = ["Trash", "Corbeille", "Papierkorb", "Deleted Items", "Éléments supprimés"]

WIN = re.compile(
    r"vous (avez|etes|êtes) (bien )?(gagn|remport|été tiré|ete tire|été désigné|ete designe|l.heureu|le gagnant|la gagnante)|"
    r"(êtes|etes) (l.un|l.une|parmi) (des|les) (heureux )?gagnant|"
    r"félicitations.{0,120}(gagn|remport|tiré au sort|tire au sort|lauréat|laureat)|"
    r"felicitations.{0,120}(gagn|remport|tire au sort|laureat)|"
    r"\bvotre (lot|gain|dotation)\b.{0,80}(envoy|expédi|expedi|livr|récupér|recuper|réclam|reclam)|"
    r"coordonnées pour (l.envoi|recevoir) (de )?votre (lot|gain)", re.I | re.S)
NOT_WIN = re.compile(r"tentez de gagner|pour gagner|à gagner|a gagner|jouez|participez|"
                     r"chance de gagner|gagnez (un|une|des|jusqu)", re.I)
CONFIRM = re.compile(r"confirm|valid|activ|finalis|vérifi|verifi|double opt|cliquez .{0,30}lien", re.I)
CONFIRM_LINK = re.compile(r"confirm|valid|activ|verif|optin|opt-in|subscribe|finalis|token|double", re.I)


def _decode(s: str | None) -> str:
    try:
        return str(make_header(decode_header(s or "")))
    except Exception:  # noqa: BLE001
        return s or ""


def _text(msg: Message) -> tuple[str, str]:
    """Retourne (texte lisible, html brut). Ignore toutes les pièces jointes."""
    plain, html = [], []
    for part in msg.walk():
        if part.get_content_maintype() == "multipart" or part.get_filename():
            continue
        ctype = part.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        try:
            payload = part.get_payload(decode=True) or b""
            txt = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            continue
        (plain if ctype == "text/plain" else html).append(txt)
    h = "\n".join(html)
    readable = "\n".join(plain) or re.sub(r"<[^>]+>", " ", unescape(re.sub(r"(?is)<(script|style).*?</\1>", "", h)))
    return re.sub(r"\s+", " ", readable), h


def _links(text: str, html: str) -> list[str]:
    urls = re.findall(r'href=["\'](https?://[^"\']+)["\']', html, re.I) + re.findall(r"https?://[^\s<>\"']+", text)
    return list(dict.fromkeys(unescape(u) for u in urls))


def _domain(addr_or_url: str) -> str:
    if "@" in addr_or_url and "://" not in addr_or_url:
        return addr_or_url.rsplit("@", 1)[-1].lower().strip(">")
    return (urlparse(addr_or_url).hostname or "").lower()


def _root(domain: str) -> str:
    parts = domain.removeprefix("www.").split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else domain


def classify(sender: str, subject: str, body: str, hist: History) -> str:
    dom = _domain(sender)
    known = hist.known_domain(dom) or hist.known_domain(_root(dom))
    head = f"{subject} {body[:3000]}"
    if WIN.search(head) and not (NOT_WIN.search(subject) and not WIN.search(subject)):
        return "win" if known else "suspect"
    if known and CONFIRM.search(head):
        return "confirm"
    return "ads"


def confirm_links(sender: str, text: str, html: str, hist: History) -> list[str]:
    sroot = _root(_domain(sender))
    out = []
    for u in _links(text, html):
        d = _domain(u)
        if not d or not CONFIRM_LINK.search(u):
            continue
        if _root(d) == sroot or hist.known_domain(d) or hist.known_domain(_root(d)):
            out.append(u)
    return out[:2]


class Mailbox:
    def __init__(self, hist: History):
        self.hist = hist
        self.addr, self.pwd = config.mail_credentials()
        self.imap: imaplib.IMAP4_SSL | None = None

    def __enter__(self):
        host, port = config.imap_server()
        self.imap = imaplib.IMAP4_SSL(host, port)
        self.imap.login(self.addr, self.pwd)
        for folder in FOLDERS.values():
            self.imap.create(_q(folder))   # déjà existant = erreur ignorée
        return self

    def __exit__(self, *exc):
        try:
            self.imap.logout()
        except Exception:  # noqa: BLE001
            pass

    def process_inbox(self, limit: int = 300) -> dict:
        stats = {"win": 0, "confirm": 0, "ads": 0, "suspect": 0, "clicked": 0}
        self.imap.select("INBOX")
        typ, data = self.imap.uid("search", None, "ALL")
        uids = (data[0] or b"").split()[-limit:]
        for uid in uids:
            typ, msgdata = self.imap.uid("fetch", uid, "(BODY.PEEK[])")
            if typ != "OK" or not msgdata or not isinstance(msgdata[0], tuple):
                continue
            msg = email.message_from_bytes(msgdata[0][1])
            sender = parseaddr(msg.get("From", ""))[1]
            subject = _decode(msg.get("Subject"))
            text, html = _text(msg)
            kind = classify(sender, subject, text, self.hist)
            stats[kind] += 1
            if kind == "win":
                self.hist.add_win(sender=_domain(sender), subject=subject[:150])
                notify.alert(f"🎉 Gain probable : {subject[:80]}",
                             f"L'agent a reçu un mail de gain de {_domain(sender)} (où il a bien participé).\n"
                             f"Le mail original est joint. S'il demande une réponse ou tes coordonnées, réponds vite "
                             f"depuis la boîte dédiée ({self.addr}), dossier « Concours Gagné ».\n"
                             f"Un vrai organisateur ne demande jamais de payer ni de coordonnées bancaires.",
                             msgdata[0][1])
            elif kind == "suspect":
                self.hist.event("suspect", sender=_domain(sender), subject=subject[:120])
                notify.alert(f"⚠️ Gain douteux : {subject[:80]}",
                             f"Mail « vous avez gagné » d'un expéditeur où l'agent n'a pas joué ({_domain(sender)}).\n"
                             f"C'est peut-être une arnaque : ne clique sur rien et ne donne aucune coordonnée bancaire. "
                             f"Il est rangé dans le dossier « Concours Suspect » de la boîte dédiée. Le mail est joint pour vérifier.")
            elif kind == "confirm":
                for u in confirm_links(sender, text, html, self.hist):
                    try:
                        r = requests.get(u, timeout=20, headers={"User-Agent": config.USER_AGENT})
                        stats["clicked"] += r.status_code < 400
                    except requests.RequestException:
                        pass
            self._move(uid, _q(FOLDERS[kind]))
        self.imap.expunge()
        LOG.info("boîte mail : %s", stats)
        return stats

    def purge_ads(self, days: int = config.ADS_TTL_DAYS) -> int:
        trash = self._trash_folder()
        typ, _ = self.imap.select(_q(FOLDERS["ads"]))
        if typ != "OK":
            return 0
        before = (date.today() - timedelta(days=days)).strftime("%d-%b-%Y")
        typ, data = self.imap.uid("search", None, f"BEFORE {before}")
        uids = (data[0] or b"").split()
        for uid in uids:
            if trash:
                self._move(uid, f'"{trash}"')
            else:
                self.imap.uid("STORE", uid, "+FLAGS", r"(\Deleted)")
        self.imap.expunge()
        LOG.info("boîte mail : %d pubs anciennes supprimées", len(uids))
        return len(uids)

    def _move(self, uid: bytes, folder: str) -> None:
        """`folder` est déjà encodé et entre guillemets."""
        try:
            typ, _ = self.imap.uid("MOVE", uid, folder)
        except imaplib.IMAP4.error:
            typ = "NO"
        if typ != "OK":
            self.imap.uid("COPY", uid, folder)
            self.imap.uid("STORE", uid, "+FLAGS", r"(\Deleted)")

    def _trash_folder(self) -> str | None:
        typ, data = self.imap.list()
        names = []
        for line in data or []:
            s = line.decode(errors="replace")
            m = re.search(r'"([^"]+)"\s*$', s) or re.search(r"(\S+)\s*$", s)
            if not m:
                continue
            if r"\Trash" in s:
                return m.group(1)
            names.append(m.group(1))
        for n in names:
            if n in TRASH_NAMES or any(_imap_utf7(t) == n for t in TRASH_NAMES):
                return n
        return None


def _q(name: str) -> str:
    """Nom de dossier IMAP encodé (UTF-7 modifié) et entre guillemets."""
    return '"' + _imap_utf7(name) + '"'


def _imap_utf7(s: str) -> str:
    import base64
    out, buf = [], []

    def flush():
        if buf:
            b = base64.b64encode("".join(buf).encode("utf-16-be")).decode().rstrip("=").replace("/", ",")
            out.append("&" + b + "-")
            buf.clear()
    for ch in s:
        if 0x20 <= ord(ch) <= 0x7e:
            flush()
            out.append("&-" if ch == "&" else ch)
        else:
            buf.append(ch)
    flush()
    return "".join(out)

