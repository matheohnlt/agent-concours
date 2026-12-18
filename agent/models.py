from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date


@dataclass
class Contest:
    """Un concours trouvé sur un annuaire."""

    source: str            # ex. "ledemondujeu"
    source_id: str         # identifiant du concours chez la source
    organizer: str         # ex. "m6.fr"
    url: str               # lien qui mène au formulaire (redirection de l'annuaire)
    prizes: list[str] = field(default_factory=list)   # une ligne par lot
    principle: str = ""    # « Laissez vos coordonnées », « Suivez le compte »…
    conditions: str = ""
    end_date: date | None = None
    tags: list[str] = field(default_factory=list)     # « Tirage au sort », « Instagram », « Fréquence quotidienne »…
    comments: int = 0
    answers: list[str] = field(default_factory=list)  # réponses aux questions publiées par l'annuaire
    currency: str = "EUR"  # devise des valeurs affichées (EUR, USD, GBP…)
    country: str = "FR"    # pays de l'annuaire ; "WW" = concours ouvert à l'international

    @property
    def key(self) -> str:
        return f"{self.source}:{self.source_id}"

    @property
    def is_daily(self) -> bool:
        return any("quotidien" in t.lower() for t in self.tags)

    @property
    def is_weekly(self) -> bool:
        return any("hebdo" in t.lower() for t in self.tags)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["end_date"] = self.end_date.isoformat() if self.end_date else None
        return d
