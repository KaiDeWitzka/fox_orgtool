"""UC3 / Welle 4: serverseitige Volltextsuche + Erreichbarkeitsfinder.

Suche ueber Einheiten (Name, Kurzname, Typ, Zweck, URI), Posten (Rolle, Person,
Status) sowie Kontakt- und Adressfelder. Der Erreichbarkeitsfinder liefert zu
einer Einheit Kontakt/Adresse und die Stellvertretungs-Kette nach oben bis zum
ersten echten Amtsinhaber (Position weder Stellvertretung noch vakant).
"""

from dataclasses import dataclass, field

from .models import OrgDocument, Unit


@dataclass
class Hit:
    unit_id: str
    unit_name: str
    unit_type: str
    path: list[str]
    matches: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "unit_id": self.unit_id,
            "unit_name": self.unit_name,
            "unit_type": self.unit_type,
            "path": self.path,
            "matches": self.matches,
        }


def _with_paths(doc: OrgDocument) -> list[tuple[Unit, list[str]]]:
    """Jede Einheit mit dem Pfad ihrer Fundstelle (Namen von der Wurzel bis zur Einheit). Per
    Durchlauf durch den Baum statt ueber IDs, damit gleiche IDs ihren eigenen Pfad behalten."""
    out: list[tuple[Unit, list[str]]] = []

    def walk(u: Unit, above: list[str]) -> None:
        here = [*above, u.name or u.id]
        out.append((u, here))
        for c in u.children:
            walk(c, here)

    for root in doc.organisations:
        walk(root, [])
    return out


def search_document(doc: OrgDocument, q: str) -> dict[str, object]:
    needle = q.strip().lower()
    hits: list[Hit] = []
    if needle:
        for unit, path in _with_paths(doc):
            hay: list[tuple[str, str]] = [
                ("name", unit.name),
                ("alt_name", unit.alt_name),
                ("type", unit.type),
                ("purpose", unit.purpose),
                ("uri", unit.uri),
            ]
            for p in unit.positions:
                hay += [("role", p.role), ("person", p.person_name), ("status", p.status)]
                hay += [("deputy", p.deputy), ("remark", p.remark)]  # D-54
            for k, v in unit.contact.items():
                hay.append(("contact", f"{k} {v}"))
            for k, v in unit.address.items():
                hay.append(("address", f"{k} {v}"))
            matched: list[str] = []
            for label, text in hay:
                if text and needle in str(text).lower() and label not in matched:
                    matched.append(label)
            if matched:
                hits.append(Hit(unit.id, unit.name, unit.type, path, matched))
    return {"query": q.strip(), "hit_count": len(hits), "hits": [h.as_dict() for h in hits]}


def reachability(doc: OrgDocument, unit_id: str) -> dict[str, object] | None:
    unit = doc.find(unit_id)
    if unit is None:
        return None
    parents = doc.parent_map()
    chain: list[dict[str, object]] = []
    cur: Unit | None = unit
    while cur is not None:
        deputies = [
            {"role": p.role, "person_name": p.person_name, "status": p.status} for p in cur.positions if p.is_deputy
        ]
        vacant = [p.role for p in cur.positions if p.is_vacant]
        chain.append({"unit_id": cur.id, "unit_name": cur.name, "deputies": deputies, "vacant": vacant})
        if any(not p.is_deputy and not p.is_vacant for p in cur.positions):
            break  # erster echter Amtsinhaber beendet die Kette
        nxt = parents.get(cur.id, "")
        cur = doc.find(nxt) if nxt else None
    return {
        "unit_id": unit.id,
        "unit_name": unit.name,
        "contact": {str(k): str(v) for k, v in unit.contact.items()},
        "address": {str(k): str(v) for k, v in unit.address.items()},
        "deputy_chain": chain,
    }
