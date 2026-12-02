"""Konsistenz-Report (UC2 / Welle 2) pro Organigramm.

Pruefungen:
- referat_ohne_leitung: Einheit vom Typ Referat ohne Posten mit Leitungsrolle
- doppelte_leitung:   Einheit mit mehr als einer Leitungsrolle (Warnung)
- nn_markierung:      Vakanz-/N.N.-Posten (Hinweis)
- fehlende_eltern:    TTL-Einheit mit org:unitOf auf unbekannte Einheit (Warnung)
- einheit_ohne_posten: Einheit ohne jeglichen Posten (Hinweis)

Organisationsmodell (D-51, docs/08-organisationsmodell.md), alles Hinweise:
- typ_unbekannt:      Typ passt zu keiner Kategorie aus 6.2, wird uebernommen und markiert
- typ_varianten:      gleichartige Typen, einer davon als RDF-Klassenname (z. B. aus TTL)
- ggo_abteilung:      Bund: Abteilung mit weniger als 5 Referaten (GGO § 8)
- ggo_unterabteilung: Bund: Unterabteilung/Referatsgruppe mit weniger als 5 Referaten (GGO § 8)

doppelte_leitung ist seit D-51 ein Hinweis (Doppelspitze und Teilung sind zulaessig).
"""

from dataclasses import dataclass, field

from .colors import RANK_ABTEILUNG, RANK_REFERAT, RANK_UNTERABTEILUNG, is_staff, type_rank
from .models import OrgDocument, Unit
from .orgmodell import ist_bund, ist_klassenname, ist_unbekannt, kategorien, typ_familie

GGO_MIN_REFERATE = 5

SEVERITY_ORDER = {"warnung": 0, "hinweis": 1}


@dataclass
class Finding:
    kind: str
    severity: str  # "warnung" | "hinweis"
    unit_id: str
    unit_name: str
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "unit_id": self.unit_id,
            "unit_name": self.unit_name,
            "detail": self.detail,
        }


@dataclass
class Report:
    unit_count: int = 0
    position_count: int = 0
    findings: list[Finding] = field(default_factory=list)
    by_kategorie: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        by_kind: dict[str, int] = {}
        by_sev: dict[str, int] = {}
        for f in self.findings:
            by_kind[f.kind] = by_kind.get(f.kind, 0) + 1
            by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
        return {
            "unit_count": self.unit_count,
            "position_count": self.position_count,
            "finding_count": len(self.findings),
            "by_kind": by_kind,
            "by_severity": by_sev,
            "by_kategorie": dict(sorted(self.by_kategorie.items())),
            "findings": [f.as_dict() for f in self.findings],
        }


def _is_leitung(role: str) -> bool:
    return "leitung" in role.lower()


def _is_referat(unit: Unit) -> bool:
    # Nur das Referat selbst (und das Stabsreferat), nicht die Referatsgruppe (D-51).
    if type_rank(unit) == RANK_REFERAT:
        return True
    return is_staff(unit) and (unit.type or "").lower().rstrip().endswith("referat")


def _referate_unter(unit: Unit) -> int:
    n = 0
    for child in unit.children:
        if type_rank(child) == RANK_REFERAT:
            n += 1
        elif type_rank(child) != RANK_ABTEILUNG:
            n += _referate_unter(child)
    return n


def _modell_findings(doc: OrgDocument) -> list[Finding]:
    out: list[Finding] = []
    kat = kategorien(doc)
    familien: dict[str, list[Unit]] = {}
    bund = ist_bund(doc)
    for unit in doc.iter_units():
        if ist_unbekannt(unit):
            out.append(
                Finding(
                    "typ_unbekannt",
                    "hinweis",
                    unit.id,
                    unit.name,
                    f"Typ „{unit.type}“ passt zu keiner Kategorie des Organisationsmodells; übernommen",
                )
            )
        if unit.type and kat.get(unit.id) != "organisation":
            familien.setdefault(typ_familie(unit.type), []).append(unit)
        if not bund:
            continue
        rank = type_rank(unit)
        if rank in (RANK_ABTEILUNG, RANK_UNTERABTEILUNG):
            n = _referate_unter(unit)
            if n < GGO_MIN_REFERATE:
                kind = "ggo_abteilung" if rank == RANK_ABTEILUNG else "ggo_unterabteilung"
                out.append(
                    Finding(
                        kind,
                        "hinweis",
                        unit.id,
                        unit.name,
                        f"{n} Referat(e); GGO § 8 sieht in der Regel mindestens {GGO_MIN_REFERATE} vor",
                    )
                )
    for units in familien.values():
        typen = sorted({u.type for u in units})
        if len(typen) > 1 and any(ist_klassenname(t) for t in typen):
            first = units[0]
            out.append(
                Finding(
                    "typ_varianten",
                    "hinweis",
                    first.id,
                    first.name,
                    f"gleichartige Typen zusammengeführt: {', '.join(typen)} ({len(units)} Einheiten)",
                )
            )
    return out


def build_report(doc: OrgDocument) -> Report:
    findings: list[Finding] = []
    for unit in doc.iter_units():
        leitung = [p for p in unit.positions if _is_leitung(p.role)]
        if _is_referat(unit) and not leitung:
            findings.append(
                Finding(
                    "referat_ohne_leitung",
                    "warnung",
                    unit.id,
                    unit.name,
                    "Typ Referat, aber kein Posten mit Leitungsrolle",
                )
            )
        if len(leitung) > 1:
            rollen = ", ".join(p.role for p in leitung)
            findings.append(
                Finding("doppelte_leitung", "hinweis", unit.id, unit.name, f"{len(leitung)} Leitungsrollen: {rollen}")
            )
        for p in unit.positions:
            if p.is_vacant:
                findings.append(
                    Finding(
                        "nn_markierung",
                        "hinweis",
                        unit.id,
                        unit.name,
                        f"Posten „{p.role or p.uri}“ ist als N.N./unbesetzt markiert (Status: {p.status or '-'})",
                    )
                )
        if not unit.positions:
            findings.append(Finding("einheit_ohne_posten", "hinweis", unit.id, unit.name, "kein Posten hinterlegt"))
        if unit.orphan_parent:
            findings.append(
                Finding(
                    "fehlende_eltern",
                    "warnung",
                    unit.id,
                    unit.name,
                    f"Eltern-URI fehlt im Dokument: {unit.orphan_parent}",
                )
            )
    findings.extend(_modell_findings(doc))
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.kind, f.unit_name.lower()))
    by_kat: dict[str, int] = {}
    for k in kategorien(doc).values():
        by_kat[k] = by_kat.get(k, 0) + 1
    return Report(unit_count=doc.unit_count, position_count=doc.position_count, findings=findings, by_kategorie=by_kat)
