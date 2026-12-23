"""UC4 / Welle 5: Kennzahlen pro Organigramm (Controlling) + CSV/Excel-Export.

Metriken: Einheiten pro Ebene, Ø Referate pro Abteilung, Vakanzquote
(N.N./unbesetzt), Tiefe/Breite des Baums. CSV mit UTF-8-BOM und Semikolon
(de-Excel-Default), `sep=comma` optional.
"""

import csv
import io
from typing import Any

from .colors import (
    RANK_ABTEILUNG,
    RANK_LEITUNG,
    RANK_REFERAT,
    RANK_STS,
    RANK_UNTERABTEILUNG,
    rank_map,
    type_rank,
)
from .models import OrgDocument
from .orgart import profil_von

# W10/R4: Ebenen-Namen nach D-30 (gleiche Logik wie Farbschema 'ebenen' und Baum)
RANK_LABELS = {
    RANK_LEITUNG: "Leitung",
    RANK_STS: "Staatssekretär*innen",
    RANK_ABTEILUNG: "Abteilung",
    RANK_UNTERABTEILUNG: "Unterabteilung / Referatsgruppe",
    RANK_REFERAT: "Referat",
}
# D-54: Kommune (Organisationsmodell 5) - gleiche Ebenen-Nummern, andere Bezeichnungen
KOMMUNE_RANK_LABELS = {
    RANK_LEITUNG: "Verwaltungsspitze",
    RANK_STS: "Dezernat",
    RANK_ABTEILUNG: "Amt / Fachbereich",
    RANK_UNTERABTEILUNG: "Fachdienst / Abteilung / Sachgebiet",
}


# D-116: Organisationsart (app/orgart.py)
UNTERNEHMEN_RANK_LABELS = {
    RANK_LEITUNG: "Unternehmensleitung",
    RANK_STS: "Bereich / Ressort",
    RANK_ABTEILUNG: "Abteilung",
    RANK_UNTERABTEILUNG: "Team / Gruppe",
}
BILDUNG_RANK_LABELS = {
    RANK_LEITUNG: "Leitung",
    RANK_STS: "Fachbereich / Fakultät",
    RANK_ABTEILUNG: "Programmbereich / Institut",
    RANK_UNTERABTEILUNG: "Team",
}
EIGENE_RANK_LABELS = {RANK_LEITUNG: "Leitung", 1: "Ebene 1", 2: "Ebene 2", 3: "Ebene 3", 4: "Ebene 4"}
_LABELS = {
    "kommune": KOMMUNE_RANK_LABELS,
    "unternehmen": UNTERNEHMEN_RANK_LABELS,
    "bildung": BILDUNG_RANK_LABELS,
    "eigene": EIGENE_RANK_LABELS,
}
# Abteilungs- und Referatszahlen nach D-30 ergeben nur in Bund und Land einen Sinn
OHNE_BUNDES_KENNZAHLEN = frozenset({*_LABELS, "dokument"})


def rank_labels(carrier: str) -> dict[int, str]:
    return _LABELS.get(carrier, RANK_LABELS)


def compute_metrics(doc: OrgDocument) -> dict[str, Any]:
    units = list(doc.iter_units())
    depths: dict[str, int] = {}

    def walk(u: Any, d: int) -> None:
        depths[u.id] = d
        for c in u.children:
            walk(c, d + 1)

    for root in doc.organisations:
        walk(root, 0)
    depth_counts: dict[int, int] = {}
    for d in depths.values():
        depth_counts[d] = depth_counts.get(d, 0) + 1
    tiefe = (max(depth_counts) + 1) if depth_counts else 0
    breite = max(depth_counts.values()) if depth_counts else 0
    # W10/R4: exakt nach D-30-Typ — Referatsgruppe/Stabsreferat zaehlen nicht als Referat
    carrier = profil_von(doc)
    labels = rank_labels(carrier)
    if carrier == "dokument":  # D-118: Bezeichnungen aus der Datei
        labels = {RANK_LEITUNG: "Leitung", **{i + 1: name for i, name in enumerate(doc.levels)}}
    referate: int | None = sum(1 for u in units if type_rank(u) == RANK_REFERAT)
    abteilungen: int | None = sum(1 for u in units if type_rank(u) == RANK_ABTEILUNG)
    if carrier in OHNE_BUNDES_KENNZAHLEN:  # D-54/D-116: Bundes-Kennzahlen nur fuer Bund und Land
        referate = abteilungen = None
    # W10/R4: "pro Ebene" nach D-30-Ebene (rank_map), nicht nach Baumtiefe
    rank_counts: dict[int, int] = {}
    for rank in rank_map(doc).values():
        rank_counts[rank] = rank_counts.get(rank, 0) + 1
    # Tiefer als die unterste benannte Ebene: "unter Referat" statt eines nackten "Ebene 5"
    tiefste = labels[max(labels)]
    pro_ebene = [
        {"ebene": r, "name": labels.get(r, f"unter {tiefste}"), "einheiten": rank_counts[r]}
        for r in sorted(rank_counts)
    ]
    positions = [p for u in units for p in u.positions]
    vacant = sum(1 for p in positions if p.is_vacant)
    return {
        "unit_count": len(units),
        "position_count": len(positions),
        "tiefe": tiefe,
        "breite": breite,
        "pro_ebene": pro_ebene,
        "abteilungen": abteilungen,
        "referate": referate,
        "referate_pro_abteilung": round(referate / abteilungen, 2) if abteilungen and referate is not None else None,
        "posten_vakant": vacant,
        "vakanz_quote": round(vacant / len(positions), 4) if positions else 0.0,
    }


def _fmt_de(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def metrics_rows(metrics: dict[str, Any]) -> list[tuple[str, str]]:
    """Kennzahlen als (Bezeichnung, Wert)-Zeilen; gemeinsame Quelle fuer CSV und Textexport (D-97)."""
    rows: list[tuple[str, str]] = [
        ("Einheiten gesamt", str(metrics["unit_count"])),
        ("Posten gesamt", str(metrics["position_count"])),
        ("Tiefe (Ebenen)", str(metrics["tiefe"])),
        ("Breite (max. Einheiten pro Ebene)", str(metrics["breite"])),
    ]
    for row in metrics["pro_ebene"]:
        label = row.get("name") or f"Ebene {row['ebene']}"
        rows.append((f"Einheiten in Ebene {row['ebene']} ({label})", str(row["einheiten"])))
    # Ebene (oben) und Typ (hier) sind verschieden: auf Abteilungsebene stehen auch andere Typen
    rows.append(("Einheiten vom Typ Abteilung", "-" if metrics["abteilungen"] is None else str(metrics["abteilungen"])))
    rows.append(("Einheiten vom Typ Referat", "-" if metrics["referate"] is None else str(metrics["referate"])))
    rpa = metrics["referate_pro_abteilung"]
    rows.append(("Ø Referate pro Abteilung", _fmt_de(rpa, 2) if rpa is not None else "-"))
    rows.append(("Vakante Posten (N.N./unbesetzt)", str(metrics["posten_vakant"])))
    rows.append(("Vakanzquote", _fmt_de(metrics["vakanz_quote"] * 100, 1) + " %"))
    return rows


def metrics_csv(metrics: dict[str, Any], sep: str = ";") -> str:
    out = io.StringIO()
    w = csv.writer(out, delimiter=sep, lineterminator="\r\n")
    w.writerow(["Kennzahl", "Wert"])
    for label, value in metrics_rows(metrics):
        w.writerow([label, value])
    return "\ufeff" + out.getvalue()
