"""Alertes WhatsApp via CallMeBot (gratuit). Le numéro et la clé viennent des secrets GitHub."""
from __future__ import annotations

import requests

from . import config, log

LOG = log.get()
API = "https://api.callmebot.com/whatsapp.php"


def whatsapp(text: str) -> bool:
    phone, key = config.callmebot_credentials()
    if not phone or not key:
        LOG.warning("WhatsApp non configuré : message non envoyé")
        print("---- message WhatsApp (non envoyé) ----\n" + text)
        return False
    try:
        r = requests.get(API, params={"phone": phone, "text": text[:1500], "apikey": key}, timeout=30)
        ok = r.status_code == 200 and "error" not in r.text.lower()[:200]
    except requests.RequestException as e:
        LOG.error("WhatsApp : échec d'envoi (%s)", type(e).__name__)
        return False
    LOG.info("WhatsApp : %s", "message envoyé" if ok else f"refusé (code {r.status_code})")
    return ok
