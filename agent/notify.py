"""Alertes : par mail vers l'adresse principale de Mathéo (envoyé depuis la boîte dédiée).

WhatsApp (CallMeBot) reste possible en option si les secrets CALLMEBOT_* existent un jour.
"""
from __future__ import annotations

import smtplib
from email.message import EmailMessage

import requests

from . import config, log

LOG = log.get()
CALLMEBOT = "https://api.callmebot.com/whatsapp.php"


def alert(subject: str, text: str, original: bytes | None = None) -> bool:
    """Prévient Mathéo. `original` = mail reçu, joint tel quel pour qu'il ait tout sous les yeux."""
    sent = _email(subject, text, original)
    if config.callmebot_credentials()[1]:
        sent = whatsapp(f"{subject}\n{text}") or sent
    if not sent:
        print(f"---- alerte (non envoyée) ----\n{subject}\n{text}")
    return sent


def _email(subject: str, text: str, original: bytes | None) -> bool:
    addr, pwd = config.mail_credentials()
    to = config.notify_email()
    if not (addr and pwd and to):
        LOG.warning("alerte mail non configurée (MAIL_ADDRESS, MAIL_PASSWORD, NOTIFY_EMAIL)")
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = addr, to, f"[Agent concours] {subject}"
    msg.set_content(text)
    if original:
        msg.add_attachment(original, maintype="message", subtype="rfc822", filename="mail-original.eml")
    try:
        host, port = config.smtp_server()
        smtp = smtplib.SMTP_SSL(host, port, timeout=30) if port == 465 else smtplib.SMTP(host, port, timeout=30)
        with smtp as s:
            if port != 465:
                s.starttls()
            s.login(addr, pwd)
            s.send_message(msg)
    except (smtplib.SMTPException, OSError) as e:
        LOG.error("alerte mail : échec (%s)", type(e).__name__)
        return False
    LOG.info("alerte mail envoyée")
    return True


def whatsapp(text: str) -> bool:
    phone, key = config.callmebot_credentials()
    if not phone or not key:
        return False
    try:
        r = requests.get(CALLMEBOT, params={"phone": phone, "text": text[:1500], "apikey": key}, timeout=30)
        return r.status_code == 200 and "error" not in r.text.lower()[:200]
    except requests.RequestException:
        return False
