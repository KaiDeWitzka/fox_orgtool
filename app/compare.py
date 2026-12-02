"""Versionsvergleich (UC 1b / W3): Diff zweier Organigramm-Staende (A = alt, B = neu).

Einheiten werden zuerst ueber die stabile `id` gematcht, sonst ueber die `uri`.
Change-Kinds: neu, entfernt, verschoben, umbenannt, typ_geaendert, posten_geaendert.
`marks` enthaelt die farbige Markierung fuer die Karte des neueren Stands (B)."""

from dataclasses import dataclass
from typing import Any

from .models import OrgDocument, Unit

KIND_ORDER = ["neu", "entfernt", "verschoben", "umbenannt", "typ_geaendert", "posten_geaendert"]

# Markierung auf der Karte: neu=gruen, verschoben=amber, geaendert=blau (entfernt existiert auf B nicht)
MARK_OF_KIND = {
    "neu": "neu",
    "verschoben": "verschoben",
    "umbenannt": "geaendert",
    "typ_geaendert": "geaendert",
    "posten_geaendert": "geaendert",
}


@dataclass
class Change:
    kind: str
    unit_id: str
    name: str
    detail: str

    def as_dict(self) -> dict[str, str]:
        return {"kind": self.kind, "unit_id": self.unit_id, "name": self.name, "detail": self.detail}


def _pos_sig(u: Unit) -> list[tuple[str, str, str, str]]:
    # D-54: Vertretung gehoert zur Stelle; ein Wechsel ist eine Aenderung des Postens
    return sorted((p.role, p.person_name, p.status, p.deputy) for p in u.positions)


def _pos_label(r: str, p: str, s: str, d: str) -> str:
    base = f"{r} ({p or s or '—'})"
    return f"{base} [Vertretung: {d}]" if d else base


def _pos_detail(ua: Unit, ub: Unit) -> str:
    sa, sb = set(_pos_sig(ua)), set(_pos_sig(ub))
    added = sorted(sb - sa)
    removed = sorted(sa - sb)
    parts = []
    if added:
        parts.append("+ " + ", ".join(_pos_label(*x) for x in added))
    if removed:
        parts.append("- " + ", ".join(_pos_label(*x) for x in removed))
    return "; ".join(parts) if parts else "Posten geaendert"


def compare_documents(a: OrgDocument, b: OrgDocument) -> dict[str, Any]:
    """Diff A (alt) -> B (neu). Rueckgabe mit changes, by_kind und marks fuer die Karte von B."""
    ia = {u.id: u for u in a.iter_units()}
    ib = {u.id: u for u in b.iter_units()}
    uri_a = {u.uri: u.id for u in a.iter_units() if u.uri}
    pa, pb = a.parent_map(), b.parent_map()

    changes: list[Change] = []
    matched_a: set[str] = set()
    marks: dict[str, list[str]] = {"neu": [], "verschoben": [], "geaendert": []}

    for idb, ub in ib.items():
        ida = idb if idb in ia else uri_a.get(ub.uri, "")
        ua = ia.get(ida) if ida else None
        if ua is None:
            changes.append(Change("neu", idb, ub.name or idb, f"neu in Version {b.version or '—'}"))
            marks["neu"].append(idb)
            continue
        matched_a.add(ida)
        if pa.get(ida) != pb.get(idb):
            changes.append(
                Change("verschoben", idb, ub.name or idb, f"Eltern: {pa.get(ida) or '—'} -> {pb.get(idb) or '—'}")
            )
            marks["verschoben"].append(idb)
        if ua.name != ub.name:
            changes.append(Change("umbenannt", idb, ub.name or idb, f"Name: {ua.name or '—'} -> {ub.name or '—'}"))
            marks["geaendert"].append(idb)
        if ua.type != ub.type:
            changes.append(Change("typ_geaendert", idb, ub.name or idb, f"Typ: {ua.type or '—'} -> {ub.type or '—'}"))
            marks["geaendert"].append(idb)
        if _pos_sig(ua) != _pos_sig(ub):
            changes.append(Change("posten_geaendert", idb, ub.name or idb, _pos_detail(ua, ub)))
            marks["geaendert"].append(idb)

    for ida, ua in ia.items():
        if ida not in matched_a:
            changes.append(Change("entfernt", ida, ua.name or ida, f"entfallen in Version {b.version or '—'}"))

    order = {k: i for i, k in enumerate(KIND_ORDER)}
    changes.sort(key=lambda c: (order.get(c.kind, 99), c.name.lower()))
    by_kind = {k: sum(1 for c in changes if c.kind == k) for k in KIND_ORDER if any(c.kind == k for c in changes)}
    return {
        "a": {"title": a.title, "version": a.version, "unit_count": a.unit_count},
        "b": {"title": b.title, "version": b.version, "unit_count": b.unit_count},
        "change_count": len(changes),
        "by_kind": by_kind,
        "changes": [c.as_dict() for c in changes],
        "marks": {k: sorted(set(v)) for k, v in marks.items()},
    }


def diff_marks(a: OrgDocument, b: OrgDocument) -> dict[str, str]:
    """unit_id -> mark-Klasse fuer die SVG-Karte von B (neu/verschoben/geaendert)."""
    out: dict[str, str] = {}
    res = compare_documents(a, b)
    for kind, ids in res["marks"].items():
        for i in ids:
            out[i] = kind
    return out
