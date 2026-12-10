"""Rutas y constantes compartidas."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
FEATURES = DATA / "features"
REFERENCE = DATA / "reference"
REPORTS = ROOT / "reports"

# Top 5 ligas (fase A1). Códigos de Football-Data.
TOP5 = {"E0": "Premier League", "SP1": "LaLiga", "I1": "Serie A", "D1": "Bundesliga",
        "F1": "Ligue 1"}

FIRST_SEASON = 2005  # 2005/06
CURRENT_SEASON = 2026  # 2026/27 (temporada en curso al 10/12/2026)

USER_AGENT = "futbol-prediccion/0.1 (uso personal, investigacion)"


def season_code(start_year: int) -> str:
    """2024 -> '2425'."""
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def season_label(start_year: int) -> str:
    """2024 -> '2024/25'."""
    return f"{start_year}/{(start_year + 1) % 100:02d}"
