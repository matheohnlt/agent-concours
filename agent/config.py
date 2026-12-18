"""Réglages de l'agent. Tout ce qui est personnel vient des secrets GitHub (variables d'environnement)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
HISTORY_FILE = DATA_DIR / "history.json"

MIN_VALUE_EUR = 100            # valeur minimale d'un lot
HISTORY_TTL_DAYS = 180         # durée de conservation de l'historique (les gains sont gardés à vie)
ADS_TTL_DAYS = 30              # les pubs sont supprimées de la boîte mail après ce délai
MAX_PARTICIPATIONS_PER_RUN = 600
MAX_RUN_MINUTES = int(os.environ.get("MAX_RUN_MINUTES") or 40)   # job GitHub coupé à 60 min : on garde de la marge
CATCHUP_RUN_MINUTES = int(os.environ.get("CATCHUP_RUN_MINUTES") or 10)   # créneaux de rattrapage
WORKERS = int(os.environ.get("WORKERS") or 3)                      # navigateurs en parallèle
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


@dataclass
class Identity:
    civilite: str      # "M" ou "Mme"
    prenom: str
    nom: str
    email: str
    date_naissance: str  # JJ/MM/AAAA
    adresse: str
    code_postal: str
    ville: str
    telephone: str     # 06XXXXXXXX
    pays: str = "France"
    region: str = "Grand Est"

    @property
    def birth_parts(self) -> tuple[str, str, str]:
        j, m, a = (self.date_naissance.replace("-", "/").split("/") + ["", "", ""])[:3]
        return j.zfill(2), m.zfill(2), a

    @property
    def is_complete(self) -> bool:
        return all([self.prenom, self.nom, self.email, self.date_naissance,
                    self.adresse, self.code_postal, self.ville])

    def secrets(self) -> list[str]:
        """Valeurs à ne jamais écrire dans les journaux."""
        return [v for v in (self.prenom, self.nom, self.email, self.date_naissance, self.adresse,
                            self.code_postal, self.ville, self.telephone) if v and len(v) > 2]


def load_identity() -> Identity:
    return Identity(
        civilite=_env("CIVILITE") or "M",
        prenom=_env("PRENOM"),
        nom=_env("NOM"),
        email=_env("MAIL_ADDRESS"),
        date_naissance=_env("DATE_NAISSANCE"),
        adresse=_env("ADRESSE"),
        code_postal=_env("CODE_POSTAL"),
        ville=_env("VILLE"),
        telephone=_env("TELEPHONE"),
    )


def mail_credentials() -> tuple[str, str]:
    return _env("MAIL_ADDRESS"), _env("MAIL_PASSWORD")


# Boîte dédiée GMX (gmx.fr utilise les serveurs gmx.com). Modifiables par variables d'environnement.
def imap_server() -> tuple[str, int]:
    return _env("MAIL_IMAP_HOST") or "imap.gmx.com", int(_env("MAIL_IMAP_PORT") or 993)


def smtp_server() -> tuple[str, int]:
    return _env("MAIL_SMTP_HOST") or "mail.gmx.com", int(_env("MAIL_SMTP_PORT") or 587)


def callmebot_credentials() -> tuple[str, str]:
    return _env("CALLMEBOT_PHONE"), _env("CALLMEBOT_APIKEY")


def notify_email() -> str:
    return _env("NOTIFY_EMAIL")
