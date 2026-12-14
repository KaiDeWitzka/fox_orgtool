"""Geschaeftsverteilungsplan lesend fuer andere Systeme (D-87, API v1).

Liefert die Aufgaben mit dem aktuellen Namen und Pfad ihrer Einheit. Im Modell steht an der
Aufgabe nur die ID (D-84); aufgeloest wird bei jeder Abfrage, deshalb ist eine Umbenennung sofort
sichtbar. Verwaiste Aufgaben (Einheit fehlt) bleiben in der Antwort, gekennzeichnet ohne Namen.
"""

from typing import Any

from .models import OrgDocument, Unit


def gvpl_view(doc: OrgDocument, unit: str | None = None) -> dict[str, Any]:
    """Antwort fuer ``GET /documents/{uuid}/gvpl``. ``unit`` filtert auf eine Einheit
    (nur deren eigene Aufgaben, nicht die der Untereinheiten); unbekannt -> ``KeyError``."""
    # Pfade per Durchlauf durch den Baum, erste Fundstelle gewinnt wie bei ``doc.find``. Nicht ueber
    # parent_map: bei doppelten IDs entstuenden dort falsche Pfade oder Zyklen (Advisor W42)
    paths: dict[str, list[str]] = {}

    def walk(u: Unit, above: list[str]) -> None:
        here = [*above, u.name]
        paths.setdefault(u.id, here)
        for c in u.children:
            walk(c, here)

    for root in doc.organisations:
        walk(root, [])
    if unit is not None and unit not in paths:
        raise KeyError(unit)

    gv = doc.gvpl
    tasks: list[dict[str, Any]] = []
    for t in gv.tasks if gv is not None else []:
        if unit is not None and t.unit != unit:
            continue
        known = t.unit in paths
        tasks.append(
            {
                "id": t.id,
                "unit": t.unit,
                "unit_name": paths[t.unit][-1] if known else None,
                "unit_path": list(paths[t.unit]) if known else [],
                "orphan": not known,
                "description": t.description,
                "subtasks": [{"id": s.id, "description": s.description} for s in t.subtasks],
            }
        )
    return {
        "present": gv is not None,
        "title": gv.title if gv is not None else "",
        "as_of": gv.as_of if gv is not None else "",
        "document_version": doc.version,
        "task_count": len(tasks),
        "orphan_count": sum(1 for t in tasks if t["orphan"]),
        "issues": list(doc.gvpl_issues) if unit is None else [],
        "tasks": tasks,
    }
