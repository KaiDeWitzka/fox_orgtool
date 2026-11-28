"""Konsistenz-Report (UC2 / Welle 2) pro Organigramm.

Pruefungen:
- referat_ohne_leitung: Einheit vom Typ Referat ohne Posten mit Leitungsrolle
- doppelte_leitung:   Einheit mit mehr als einer Leitungsrolle (Warnung)
- nn_markierung:      Vakanz-/N.N.-Posten (Hinweis)
- fehlende_eltern:    TTL-Einheit mit org:unitOf auf unbekannte Einheit (Warnung)
- einheit_ohne_posten: Einheit ohne jeglichen Posten (Hinweis)
"""

from dataclasses import dataclass, field

from .models import OrgDocument, Unit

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
            "findings": [f.as_dict() for f in self.findings],
        }


def _is_leitung(role: str) -> bool:
    return "leitung" in role.lower()


def _is_referat(unit: Unit) -> bool:
    return "referat" in (unit.type or "").lower()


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
                Finding("doppelte_leitung", "warnung", unit.id, unit.name, f"{len(leitung)} Leitungsrollen: {rollen}")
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
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.kind, f.unit_name.lower()))
    return Report(unit_count=doc.unit_count, position_count=doc.position_count, findings=findings)
