"""Konsistenz-Report (UC2 / Welle 2) pro Organigramm.

Pruefungen:
- referat_ohne_leitung: Einheit vom Typ Referat ohne Posten mit Leitungsrolle
- doppelte_leitung:   Einheit mit mehr als einer Leitungsrolle (Warnung)
- nn_markierung:      Vakanz-/N.N.-Posten (Hinweis)
- fehlende_eltern:    TTL-Einheit mit org:unitOf auf unbekannte Einheit (Warnung)
- einheit_ohne_posten: Einheit ohne jeglichen Posten (Hinweis)

Organisationsmodell (D-52, docs/08-organisationsmodell.md), alles Hinweise:
- typ_unbekannt:      Typ passt zu keiner Kategorie aus 6.2, wird uebernommen und markiert
- typ_varianten:      gleichartige Typen, einer davon als RDF-Klassenname (z. B. aus TTL)
- ggo_abteilung:      Bund: Abteilung mit weniger als 5 Referaten (GGO § 8)
- ggo_unterabteilung: Bund: Unterabteilung/Referatsgruppe mit weniger als 5 Referaten (GGO § 8)

doppelte_leitung ist seit D-52 ein Hinweis (Doppelspitze und Teilung sind zulaessig).

Organisationsmodell Teil 2 (D-54):
- doppelte_id (Warnung):        dieselbe Einheiten-ID mehrfach im Dokument
- zyklus (Warnung):             Elternangabe haette einen Zyklus geschlossen, Einheit steht als Wurzel
- ttl_widerspruch (Warnung):    org:hasUnit eines anderen Elternteils widerspricht org:unitOf
- relation_unbekannt (Warnung): Beziehung verweist auf eine Einheit, die es nicht gibt
- relation_art (Hinweis):       Art der Beziehung ist weder betreut noch Dienst-/Rechts-/Fachaufsicht
- betreut_abgeleitet (Hinweis): Zustaendigkeit aus dem Namen einer Leitungsfunktion abgeleitet
- anbindung_nicht_gezeichnet (Hinweis): "angebunden" gilt nur fuer freistehende Einheiten ohne
                                 Untereinheiten (D-61); sonst bleibt die Einheit, wo sie ist
- angabe_unbekannt (Hinweis):   Traeger, Behoerdenstufe oder AGS nicht erkannt
- traeger_unklar (Hinweis):     kein Traeger angegeben und nicht als Bund erkennbar
- status_als_bemerkung (Hinweis): Statustext ist eine Rolle/Bemerkung, kein Status
- kuerzel_abweichung (Hinweis): Name enthaelt ein anderes Kuerzel als das Kuerzel-Feld
- person_mehrfach (Hinweis):    Bund: dieselbe Person in mehreren Referaten (GGO § 7)
"""

import re
from dataclasses import dataclass, field

from .colors import RANK_ABTEILUNG, RANK_REFERAT, RANK_UNTERABTEILUNG, is_staff, type_rank
from .models import RELATION_ARTEN, OrgDocument, Unit
from .orgart import aktive_art, art_des_dokuments, dokument_ebene
from .orgmodell import (
    ist_bund,
    ist_klassenname,
    ist_unbekannt,
    kategorien,
    norm_behoerdenstufe,
    norm_traeger,
    schluessel,
    traeger_von,
    typ_familie,
)

GGO_MIN_REFERATE = 5

SEVERITY_ORDER = {"warnung": 0, "hinweis": 1}


@dataclass
class Finding:
    kind: str
    severity: str  # "warnung" | "hinweis"
    unit_id: str
    unit_name: str
    detail: str
    unit_code: str = ""  # Kuerzel der Einheit fuer die Anzeige im Bericht (Design D-63)

    def as_dict(self) -> dict[str, str]:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "unit_id": self.unit_id,
            "unit_name": self.unit_name,
            "unit_code": self.unit_code,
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
    # Nur das Referat selbst (und das Stabsreferat), nicht die Referatsgruppe (D-52).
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
        if ist_unbekannt(unit) and dokument_ebene(doc, unit) is None:  # D-118: Ebenen der Datei sind bekannt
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


_AGS = re.compile(r"^\d{8}$|^\d{12}$")  # Gemeindeschluessel (8) bzw. Regionalschluessel (12)
_AUFSICHT = ("dienstaufsicht", "rechtsaufsicht", "fachaufsicht")


def _id_findings(units: list[Unit]) -> tuple[dict[str, Unit], list[Finding]]:
    by_id: dict[str, Unit] = {}
    out: list[Finding] = []
    for u in units:
        if u.id in by_id:
            out.append(Finding("doppelte_id", "warnung", u.id, u.name, f"ID „{u.id}“ ist mehrfach vergeben"))
        else:
            by_id[u.id] = u
    return by_id, out


def _baum_findings(u: Unit) -> list[Finding]:
    out: list[Finding] = []
    if u.cycle_parent:
        detail = f"Elternangabe „{u.cycle_parent}“ würde einen Zyklus schließen; Einheit steht als Wurzel"
        out.append(Finding("zyklus", "warnung", u.id, u.name, detail))
    if u.parent_conflict:
        detail = f"org:hasUnit von „{u.parent_conflict}“ widerspricht org:unitOf; org:unitOf gilt"
        out.append(Finding("ttl_widerspruch", "warnung", u.id, u.name, detail))
    return out


def _angaben_findings(u: Unit) -> list[Finding]:
    out: list[Finding] = []
    for label, raw, ok in (
        ("Träger", u.carrier, norm_traeger(u.carrier)),
        ("Behördenstufe", u.authority_level, norm_behoerdenstufe(u.authority_level)),
        ("AGS", u.ags, u.ags if _AGS.match(u.ags.strip()) else ""),
    ):
        if raw.strip() and not ok:
            out.append(Finding("angabe_unbekannt", "hinweis", u.id, u.name, f"{label} „{raw}“ nicht erkannt"))
    for p in u.positions:
        if p.status_is_remark:
            detail = f"„{p.status.strip()}“ ist kein Status (besetzt/unbesetzt/vertreten), als Bemerkung geführt"
            out.append(Finding("status_als_bemerkung", "hinweis", u.id, u.name, detail))
    if u.alt_name and u.type and u.name.lower().startswith(u.type.lower() + " "):
        rest = u.name[len(u.type) + 1 :].strip()
        if rest and len(rest) <= 16 and any(c.isdigit() for c in rest) and rest != u.alt_name.strip():
            detail = f"Name nennt „{rest}“, Kürzel ist „{u.alt_name}“; nichts geändert"
            out.append(Finding("kuerzel_abweichung", "hinweis", u.id, u.name, detail))
    return out


def _relation_findings(doc: OrgDocument, by_id: dict[str, Unit]) -> list[Finding]:
    out: list[Finding] = []
    drawn = doc.attached_map()
    for r in doc.relations:
        art = schluessel(r.kind)
        src = by_id.get(r.source)
        src_name = src.name if src else (r.source_label or r.source)
        if art not in RELATION_ARTEN:
            out.append(
                Finding(
                    "relation_art", "hinweis", r.source, src_name, f"Beziehungsart „{r.kind}“ unbekannt; übernommen"
                )
            )
        fehlt = [x for x in (r.source, r.target) if x not in by_id]
        if art in _AUFSICHT and len(fehlt) == 1:
            # Aufsicht: eine Seite darf ausserhalb des Dokuments liegen, wenn sie benannt ist
            label = r.source_label if fehlt[0] == r.source else r.target_label
            if label:
                fehlt = []
        if fehlt:
            detail = f"{r.kind} → {r.target}: Einheit(en) {', '.join(fehlt)} gibt es im Dokument nicht"
            out.append(Finding("relation_unbekannt", "warnung", r.source, src_name, detail))
        elif art == "angebunden" and drawn.get(r.source) != r.target and src:
            detail = (
                f"angebunden an „{by_id[r.target].name}“ wird nicht seitlich gezeichnet: nur freistehende "
                "Einheiten ohne Untereinheiten (nicht die Hauptorganisation, keine Kette) lassen sich anbinden"
            )
            out.append(Finding("anbindung_nicht_gezeichnet", "hinweis", src.id, src.name, detail))
        elif r.origin == "abgeleitet" and src:
            detail = f"betreut „{by_id[r.target].name}“ (aus dem Namen abgeleitet, bitte bestätigen)"
            out.append(Finding("betreut_abgeleitet", "hinweis", src.id, src.name, detail))
    return out


def _traeger_findings(doc: OrgDocument) -> list[Finding]:
    # D-117: ein Traeger gehoert zur Verwaltung; Unternehmen, Bildung und eigene Organisation haben keinen
    if not doc.organisations or traeger_von(doc) or ist_bund(doc) or aktive_art() != "verwaltung" or doc.levels:
        return []
    main = next((r for r in doc.organisations if r.is_main), doc.organisations[0])
    detail = "kein Träger (Bund/Land/Kommune/mittelbar) angegeben; Ebenen nach Bundes-Gliederung"
    return [Finding("traeger_unklar", "hinweis", main.id, main.name, detail)]


def _person_findings(units: list[Unit], by_id: dict[str, Unit]) -> list[Finding]:
    """GGO § 7 (nur Bund, nur mit Personendaten): eine Person in mehreren Referaten."""
    referate_je_person: dict[str, set[str]] = {}
    for u in units:
        if type_rank(u) == RANK_REFERAT:
            for p in u.positions:
                if p.person_name.strip():
                    referate_je_person.setdefault(p.person_name.strip(), set()).add(u.id)
    out: list[Finding] = []
    for ids in referate_je_person.values():
        if len(ids) > 1:
            first = by_id[sorted(ids)[0]]
            detail = f"eine Person ist in {len(ids)} Referaten eingetragen (GGO § 7: in der Regel nur eines)"
            out.append(Finding("person_mehrfach", "hinweis", first.id, first.name, detail))
    return out


def _modell2_findings(doc: OrgDocument) -> list[Finding]:
    """Organisationsmodell Teil 2 (D-54)."""
    units = list(doc.iter_units())
    by_id, out = _id_findings(units)
    for u in units:
        out += _baum_findings(u) + _angaben_findings(u)
    out += _relation_findings(doc, by_id)
    out += [Finding("matrix", "warnung", "", "Matrix", d.removeprefix("Matrix: ")) for d in doc.matrix_issues]  # D-75
    out += [Finding("ebenen", "warnung", "", "Ebenen", d.removeprefix("Ebenen: ")) for d in doc.level_issues]  # D-118
    out += [Finding("gvpl", "warnung", "", "GVPL", d.removeprefix("GVPL: ")) for d in doc.gvpl_issues]  # D-84
    out += _traeger_findings(doc)
    if ist_bund(doc):
        out += _person_findings(units, by_id)
    return out


def build_report(doc: OrgDocument) -> Report:
    """D-119: Kategorien und Hinweise nach der Art des Dokuments (Assistent), sonst des Mandanten."""
    with art_des_dokuments(doc):
        return _build_report(doc)


def _build_report(doc: OrgDocument) -> Report:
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
    findings.extend(_modell2_findings(doc))
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.kind, f.unit_name.lower()))
    codes = {u.id: u.alt_name for u in doc.iter_units() if u.alt_name}
    for f in findings:
        f.unit_code = f.unit_code or codes.get(f.unit_id, "")
    by_kat: dict[str, int] = {}
    for k in kategorien(doc).values():
        by_kat[k] = by_kat.get(k, 0) + 1
    return Report(unit_count=doc.unit_count, position_count=doc.position_count, findings=findings, by_kategorie=by_kat)
