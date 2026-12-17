"""Participation automatique aux concours « formulaire » avec Playwright.

Règles de sécurité :
- tout site avec captcha est ignoré ;
- tout formulaire qui demande un mot de passe (création de compte), une carte, un fichier
  ou une question à laquelle on ne sait pas répondre est ignoré ;
- les cases « offres partenaires / newsletter » facultatives sont décochées ;
- aucune donnée personnelle n'est écrite dans les journaux (masquage automatique).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Browser, Frame, Page, TimeoutError as PWTimeout

from . import config, log
from .config import Identity

LOG = log.get()
SCAN_JS = (Path(__file__).parent / "form_scan.js").read_text(encoding="utf-8")

ENTRY_BUTTON = re.compile(r"particip|\bjou(er|ez|e)\b|\bje joue|\btente|\bcommenc|c.est parti|j.en profite|"
                          r"\bgo\b|\bstart|\bplay|d[ée]couvrir le jeu|acc[ée]der au jeu|\bj.y vais", re.I)
SUCCESS = re.compile(r"merci|participation (a bien été |est )?(enregistr|valid|prise en compte)|bonne chance|"
                     r"vous (êtes|etes) inscrit|inscription (est )?(confirm|valid)|consultez votre (boîte|boite)|"
                     r"e-?mail de confirmation|perdu|dommage|pas gagn|retentez|à demain|a demain|"
                     r"déjà participé|deja participe|vous avez gagné|félicitations", re.I)
WIN_NOW = re.compile(r"(vous avez gagn|félicitations|felicitations|c.est gagn)", re.I)
LOST_NOW = re.compile(r"perdu|dommage|pas gagn|retentez", re.I)
ALREADY = re.compile(r"déjà participé|deja participe|déjà joué|deja joue|une seule participation", re.I)
ERROR = re.compile(r"(champ|ce champ) (est )?(obligatoire|requis|invalide)|veuillez (renseigner|saisir|remplir)|"
                   r"format (invalide|incorrect)|erreur", re.I)


@dataclass
class Result:
    status: str        # entered | won | skipped | failed
    reason: str = ""
    final_url: str = ""


def _n(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


# ---------- reconnaissance des champs ---------------------------------------------------------
KEYS = [
    ("email_confirm", r"(confirm|verif|repet|re-?saisi|retap).{0,20}(e-?mail|courriel)|(e-?mail|courriel).{0,20}(confirm|verif)"),
    ("email", r"e-?mail|courriel|adresse mail|\bmail\b"),
    ("prenom", r"pre-?nom|first.?name|given.?name|firstname|\bfname\b"),
    ("nom", r"\bnom\b|last.?name|family.?name|lastname|surname|\blname\b|nom de famille"),
    ("civilite", r"civilit|genre|\bsexe\b|gender|salutation|\btitle\b|madame|monsieur"),
    ("naissance_jour", r"(naiss|birth|dob).{0,15}(jour|day)|(jour|day).{0,15}(naiss|birth)|\bdob_?d|birth_?day\b"),
    ("naissance_mois", r"(naiss|birth|dob).{0,15}(mois|month)|(mois|month).{0,15}(naiss|birth)|\bdob_?m"),
    ("naissance_annee", r"(naiss|birth|dob).{0,15}(annee|year)|(annee|year).{0,15}(naiss|birth)|\bdob_?y"),
    ("naissance", r"naissance|birth|\bdob\b|date de naiss|anniversaire|bday"),
    ("code_postal", r"code.?postal|postal|\bcp\b|zip|postcode"),
    ("ville", r"\bville\b|city|commune|localit"),
    ("adresse2", r"(adresse|address).{0,6}(2|complement|ligne 2|line ?2)|complement d.adresse"),
    ("adresse", r"adresse|address|\brue\b|street|voie"),
    ("pays", r"\bpays\b|country"),
    ("telephone", r"t[eé]l[eé]phone|\btel\b|mobile|portable|phone|gsm|numero de tel"),
    ("age", r"\bage\b|quel age"),
]
CONSENT_OK = r"reglement|conditions|cgu|cgv|termes|j.accepte|j.ai lu|accepte le|certifie|majeur|plus de 18|" \
             r"politique de confidentialite|donnees personnelles|rgpd|participer au jeu|j.ai pris connaissance"
MARKETING = r"newsletter|offres?|partenaires?|actualit|promotion|communications? commerciale|bons plans|" \
            r"informations? commerciale|recevoir|sollicitation|marketing|nouveautes|sms"


def field_key(label: str, ftype: str) -> str:
    t = _n(label)
    if ftype == "email":
        return "email_confirm" if re.search(KEYS[0][1], t) else "email"
    if ftype == "tel":
        return "telephone"
    if ftype == "date":
        return "naissance"
    for key, pat in KEYS:
        if re.search(pat, t):
            return key
    return ""


def _value_for(key: str, ident: Identity) -> str:
    j, m, a = ident.birth_parts
    return {
        "email": ident.email, "email_confirm": ident.email, "prenom": ident.prenom, "nom": ident.nom,
        "naissance": f"{j}/{m}/{a}", "naissance_jour": j, "naissance_mois": m, "naissance_annee": a,
        "code_postal": ident.code_postal, "ville": ident.ville, "adresse": ident.adresse, "adresse2": "",
        "pays": ident.pays, "telephone": ident.telephone, "age": str(_age(ident)),
    }.get(key, "")


def _age(ident: Identity) -> int:
    from datetime import date
    j, m, a = ident.birth_parts
    try:
        b = date(int(a), int(m), int(j))
    except ValueError:
        return 30
    t = date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def _pick_option(key: str, options: list[list[str]], ident: Identity) -> str | None:
    """Choisit la bonne valeur dans une liste déroulante."""
    want = _n(_value_for(key, ident))
    if key == "civilite":
        male = _n(ident.civilite) in ("m", "m.", "mr", "monsieur", "homme")
        pats = [r"^m\.?$|^mr\.?$|monsieur|homme|^h$|male$"] if male else [r"mme|madame|femme|^f$|female|^mlle"]
        for v, txt in options:
            if any(re.search(p, _n(txt)) or re.search(p, _n(v)) for p in pats):
                return v
        return None
    if key == "pays":
        for v, txt in options:
            if _n(txt) in ("france", "france metropolitaine") or _n(v) in ("fr", "fra", "france"):
                return v
        return None
    for v, txt in options:
        nv, nt = _n(v), _n(txt)
        if want and (nv == want or nt == want or nv.lstrip("0") == want.lstrip("0") or
                     nt.lstrip("0") == want.lstrip("0")):
            return v
    if key == "naissance_mois":   # mois écrit en lettres
        months = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre",
                  "octobre", "novembre", "decembre"]
        try:
            name = months[int(want) - 1]
        except (ValueError, IndexError):
            return None
        for v, txt in options:
            if _n(txt).startswith(name[:3]):
                return v
    return None


# ---------- participation ---------------------------------------------------------------------
class Participant:
    def __init__(self, browser: Browser, ident: Identity, dry_run: bool = False):
        self.browser, self.ident, self.dry_run = browser, ident, dry_run
        self.answers: list[str] = []

    def play(self, url: str, already=None, answers: list[str] | None = None) -> Result:
        """`already(page_url)` renvoie True si cette page a déjà été jouée (même concours vu sur 2 annuaires)."""
        ctx = self.browser.new_context(user_agent=config.USER_AGENT, locale="fr-FR",
                                       timezone_id="Europe/Paris", viewport={"width": 1280, "height": 900})
        ctx.set_default_timeout(15000)
        page = ctx.new_page()
        self.answers = [re.sub(r"^R\d+\s*:\s*", "", a).strip() for a in (answers or [])]
        try:
            return self._play(page, url, already)
        except PWTimeout:
            return Result("failed", "délai dépassé", page.url)
        except Exception as e:  # noqa: BLE001 - un site cassé ne doit jamais arrêter l'agent
            return Result("failed", f"erreur: {type(e).__name__}: {str(e)[:120]}", page.url)
        finally:
            ctx.close()

    def _play(self, page: Page, url: str, already=None) -> Result:
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        _settle(page)
        _wait_for_email_field(page)
        if already and already(page.url):
            return Result("duplicate", "déjà joué via un autre annuaire", page.url)
        _dismiss_cookies(page)
        for attempt in range(3):
            frame, scan = self._find_form(page)
            if any(f.get("captcha") for f in self._scan_all(page)):
                return Result("skipped", "captcha", page.url)
            if frame is not None:
                break
            if attempt == 2 or not self._click_entry(page):
                return Result("skipped", "aucun formulaire trouvé", page.url)
            _settle(page)
        if scan["password"]:
            return Result("skipped", "création de compte demandée", page.url)
        ok, why = self._fill(frame, scan)
        if not ok:
            return Result("skipped", why, page.url)
        if self.dry_run:
            return Result("skipped", "test à blanc : formulaire rempli, non envoyé", page.url)
        if not self._submit(frame, scan):
            return Result("failed", "bouton d'envoi introuvable", page.url)
        _settle(page, 6000)
        return self._outcome(page, frame)

    # --- analyse ---
    def _scan_all(self, page: Page) -> list[dict]:
        out = []
        for fr in page.frames:
            try:
                out.append(fr.evaluate(SCAN_JS))
            except Exception:  # noqa: BLE001 - iframe inaccessible
                continue
        return out

    def _find_form(self, page: Page) -> tuple[Frame | None, dict]:
        for fr in page.frames:
            try:
                scan = fr.evaluate(SCAN_JS)
            except Exception:  # noqa: BLE001
                continue
            if scan.get("formFound"):
                return fr, scan
        return None, {}

    def _click_entry(self, page: Page) -> bool:
        for fr in page.frames:
            try:
                loc = fr.get_by_role("button", name=ENTRY_BUTTON).or_(fr.get_by_role("link", name=ENTRY_BUTTON))
                if loc.count():
                    loc.first.click(timeout=5000)
                    return True
            except Exception:  # noqa: BLE001
                continue
        return False

    # --- remplissage ---
    def _fill(self, fr: Frame, scan: dict) -> tuple[bool, str]:
        radios_done: set[str] = set()
        for f in scan["fields"]:
            loc = fr.locator(f'[data-agent-idx="{f["idx"]}"]')
            label, ftype, req = f["label"], f["type"], f["required"]
            if ftype == "checkbox":
                t = _n(label)
                consent = re.search(CONSENT_OK, t)
                marketing = re.search(MARKETING, t) and not consent
                want = bool(req or (consent and not marketing))
                if want != f["checked"]:
                    _safe_check(loc, want)
                continue
            key = field_key(label, ftype)
            if ftype == "radio":
                group = f["name"] or label
                if group in radios_done:
                    continue
                if key == "civilite" or re.search(r"madame|monsieur|\bmme\b|\bm\.", _n(label)):
                    male = _n(self.ident.civilite) in ("m", "m.", "mr", "monsieur", "homme")
                    target = r"monsieur|\bm\.?\b|\bmr\b|homme" if male else r"madame|mme|femme"
                    if re.search(target, _n(label)):
                        _safe_check(loc, True)
                        radios_done.add(group)
                    continue
                group_fields = [r for r in scan["fields"] if r["type"] == "radio" and r["name"] == f["name"]]
                if any(r["checked"] for r in group_fields):
                    radios_done.add(group)
                    continue
                if self.answers:
                    ans = _n(self.answers[0])
                    hit = next((r for r in group_fields if ans and (ans in _n(r["label"]) or
                                                                     _n(r["value"]) == ans)), None)
                    if hit:
                        _safe_check(fr.locator(f'[data-agent-idx="{hit["idx"]}"]'), True)
                        self.answers.pop(0)
                        radios_done.add(group)
                        continue
                if req or self.answers:
                    return False, f"question à choix sans réponse connue ({label[:40]})"
                continue
            if f["tag"] == "select":
                if not key:
                    if req and not f["value"]:
                        return False, f"liste inconnue obligatoire ({label[:40]})"
                    continue
                v = _pick_option(key, f["options"], self.ident)
                if v is None:
                    if req:
                        return False, f"option introuvable ({key})"
                    continue
                loc.select_option(v)
                continue
            if not key:
                if req and not f["value"]:
                    if self.answers and f["tag"] in ("input", "textarea"):
                        loc.fill(self.answers.pop(0))
                        continue
                    return False, f"champ inconnu obligatoire ({label[:40]})"
                continue
            value = _value_for(key, self.ident)
            if not value:
                if req:
                    return False, f"donnée manquante ({key})"
                continue
            if ftype == "date":
                j, m, a = self.ident.birth_parts
                value = f"{a}-{m}-{j}"
            loc.fill(value)
        return True, ""

    def _submit(self, fr: Frame, scan: dict) -> bool:
        btn = fr.locator('[data-agent-submit="1"]')
        if btn.count():
            btn.first.click()
            return True
        try:
            fr.locator('[data-agent-idx="0"]').press("Enter")
            return True
        except Exception:  # noqa: BLE001
            return False

    def _outcome(self, page: Page, frame: Frame) -> Result:
        texts = []
        for fr in page.frames:
            try:
                texts.append(fr.locator("body").inner_text(timeout=5000))
            except Exception:  # noqa: BLE001
                continue
        body = "\n".join(texts)
        if any(f.get("captcha") for f in self._scan_all(page)) and not SUCCESS.search(body):
            return Result("skipped", "captcha après envoi", page.url)
        if ALREADY.search(body):
            return Result("entered", "déjà participé", page.url)
        if WIN_NOW.search(body) and not LOST_NOW.search(body):
            return Result("won", "gagné à l'instant gagnant (à vérifier par mail)", page.url)
        if SUCCESS.search(body):
            return Result("entered", "participation confirmée", page.url)
        # le formulaire a disparu = probablement envoyé
        frame_ok, scan = self._find_form(page)
        if frame_ok is None:
            return Result("entered", "formulaire envoyé (confirmation non lue)", page.url)
        if ERROR.search(body):
            return Result("failed", "le site a refusé le formulaire", page.url)
        return Result("failed", "résultat inconnu après envoi", page.url)


def _safe_check(loc, want: bool) -> None:
    try:
        loc.set_checked(want, force=True, timeout=3000)
    except Exception:  # noqa: BLE001 - case stylisée : on clique sur le libellé
        try:
            loc.evaluate("(e, w) => { if (e.checked !== w) e.click(); }", want)
        except Exception:  # noqa: BLE001
            pass


def _wait_for_email_field(page: Page, ms: int = 8000) -> None:
    """Les formulaires chargés en JavaScript (React, iframes Qualifio/Kontest…) arrivent tard."""
    sel = "input[type=email], input[name*=mail i], input[id*=mail i], input[placeholder*=mail i]"
    try:
        page.wait_for_selector(sel, timeout=ms, state="attached")
        return
    except PWTimeout:
        pass
    try:   # on fait défiler : certains formulaires ne se chargent qu'une fois visibles
        page.mouse.wheel(0, 2500)
        page.wait_for_timeout(1500)
    except Exception:  # noqa: BLE001
        pass


def _settle(page: Page, ms: int = 4000) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=ms)
    except PWTimeout:
        pass


COOKIE_BUTTON = re.compile(r"^(tout )?refuser|continuer sans accepter|refuser tout|tout refuser|reject all|"
                           r"je refuse|non merci", re.I)


def _dismiss_cookies(page: Page) -> None:
    """Refuse les cookies non essentiels quand la bannière le permet."""
    for fr in page.frames:
        try:
            loc = fr.get_by_role("button", name=COOKIE_BUTTON)
            if loc.count():
                loc.first.click(timeout=3000)
                return
        except Exception:  # noqa: BLE001
            continue
