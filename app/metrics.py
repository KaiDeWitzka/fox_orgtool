"""UC4 / Welle 5: Kennzahlen pro Organigramm (Controlling) + CSV/Excel-Export.

Metriken: Einheiten pro Ebene, Ø Referate pro Abteilung, Vakanzquote
(N.N./unbesetzt), Tiefe/Breite des Baums. CSV mit UTF-8-BOM und Semikolon
(de-Excel-Default), `sep=comma` optional.
"""

import csv
import io
from typing import Any

from .models import OrgDocument


def compute_metrics(doc: OrgDocument) -> dict[str, Any]:
    units = list(doc.iter_units())
    depths: dict[str, int] = {}

    def walk(u: Any, d: int) -> None:
        depths[u.id] = d
        for c in u.children:
            walk(c, d + 1)

    for root in doc.organisations:
        walk(root, 0)
    pro_ebene: dict[int, int] = {}
    for d in depths.values():
        pro_ebene[d] = pro_ebene.get(d, 0) + 1
    tiefe = (max(pro_ebene) + 1) if pro_ebene else 0
    breite = max(pro_ebene.values()) if pro_ebene else 0
    referate = sum(1 for u in units if "referat" in (u.type or "").lower())
    abteilungen = sum(
        1 for u in units if "abteilung" in (u.type or "").lower() and "unter" not in (u.type or "").lower()
    )
    positions = [p for u in units for p in u.positions]
    vacant = sum(1 for p in positions if p.is_vacant)
    return {
        "unit_count": len(units),
        "position_count": len(positions),
        "tiefe": tiefe,
        "breite": breite,
        "pro_ebene": [{"ebene": i + 1, "einheiten": pro_ebene.get(i, 0)} for i in range(tiefe)],
        "abteilungen": abteilungen,
        "referate": referate,
        "referate_pro_abteilung": round(referate / abteilungen, 2) if abteilungen else None,
        "posten_vakant": vacant,
        "vakanz_quote": round(vacant / len(positions), 4) if positions else 0.0,
    }


def _fmt_de(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def metrics_csv(metrics: dict[str, Any], sep: str = ";") -> str:
    out = io.StringIO()
    w = csv.writer(out, delimiter=sep, lineterminator="\r\n")
    w.writerow(["Kennzahl", "Wert"])
    w.writerow(["Einheiten gesamt", metrics["unit_count"]])
    w.writerow(["Posten gesamt", metrics["position_count"]])
    w.writerow(["Tiefe (Ebenen)", metrics["tiefe"]])
    w.writerow(["Breite (max. Einheiten pro Ebene)", metrics["breite"]])
    for row in metrics["pro_ebene"]:
        w.writerow([f"Einheiten in Ebene {row['ebene']}", row["einheiten"]])
    w.writerow(["Abteilungen", metrics["abteilungen"]])
    w.writerow(["Referate", metrics["referate"]])
    rpa = metrics["referate_pro_abteilung"]
    w.writerow(["Ø Referate pro Abteilung", _fmt_de(rpa, 2) if rpa is not None else "-"])
    w.writerow(["Vakante Posten (N.N./unbesetzt)", metrics["posten_vakant"]])
    w.writerow(["Vakanzquote", _fmt_de(metrics["vakanz_quote"] * 100, 1) + " %"])
    return "﻿" + out.getvalue()
