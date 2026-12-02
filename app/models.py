"""Domänenmodell eines Organigramms.

Beide Quellformate (JSON-Export und TTL/RDF des Organigramm-Tools) werden in dieses
eine Modell normalisiert; alle weiteren Schritte (Layout, SVG, PDF, Berichte,
Vergleich, Suche) arbeiten nur noch mit OrgDocument.
"""

from collections.abc import Iterator

from pydantic import BaseModel, Field


class Position(BaseModel):
    """Ein Posten (org:Post) mit Rolle, Status und ggf. Person."""

    uri: str = ""
    role: str = ""
    status: str = ""
    person_name: str = ""
    person_uri: str = ""

    @property
    def is_vacant(self) -> bool:
        """Vakanz-/N.N.-Markierung (unbesetzt oder N.N.)."""
        s = self.status.strip().lower()
        return s in {"n.n.", "n.n", "unbesetzt", "vacant"} or "n.n." in s

    @property
    def is_deputy(self) -> bool:
        """Stellvertretung / Ansprechperson bis auf Weiteres."""
        s = self.status.strip().lower()
        return "stellvertretung" in s or "ansprechperson" in s or "vertreten" in s


class Unit(BaseModel):
    """Eine Organisationseinheit (Abteilung, Referat, Stabsstelle ...)."""

    id: str
    name: str
    alt_name: str = ""
    type: str = ""
    uri: str = ""
    purpose: str = ""
    is_main: bool = False
    layout_style: str = "default"
    bg_color: str = ""
    orientation: str = ""
    address: dict[str, object] = Field(default_factory=dict)
    contact: dict[str, object] = Field(default_factory=dict)
    positions: list[Position] = Field(default_factory=list)
    children: list["Unit"] = Field(default_factory=list)
    orphan_parent: str = ""  # TTL: org:unitOf auf unbekannte Einheit (fehlende Elterndaten)

    def iter_units(self) -> Iterator["Unit"]:
        yield self
        for child in self.children:
            yield from child.iter_units()

    def find(self, unit_id: str) -> "Unit | None":
        for u in self.iter_units():
            if u.id == unit_id:
                return u
        return None


Unit.model_rebuild()


class OrgDocument(BaseModel):
    title: str = ""
    version: str = ""
    uri: str = ""
    creator: str = ""
    note: str = ""
    paper_size: str = "A0"
    paper_orientation: str = "landscape"
    schema_version: str = ""
    source_format: str = ""  # "json" | "ttl" | "pdf" (W14)
    organisations: list[Unit] = Field(default_factory=list)

    def iter_units(self) -> Iterator[Unit]:
        for root in self.organisations:
            yield from root.iter_units()

    @property
    def unit_count(self) -> int:
        return sum(1 for _ in self.iter_units())

    @property
    def position_count(self) -> int:
        return sum(len(u.positions) for u in self.iter_units())

    def find(self, unit_id: str) -> Unit | None:
        for root in self.organisations:
            found = root.find(unit_id)
            if found is not None:
                return found
        return None

    def parent_map(self) -> dict[str, str]:
        """Kind-ID -> Eltern-ID (leere Wurzeln fehlen)."""
        out: dict[str, str] = {}

        def walk(u: Unit, parent: str | None) -> None:
            if parent is not None:
                out[u.id] = parent
            for c in u.children:
                walk(c, u.id)

        for root in self.organisations:
            walk(root, None)
        return out
