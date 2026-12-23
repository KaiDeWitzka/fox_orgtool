"""Domänenmodell eines Organigramms.

Beide Quellformate (JSON-Export und TTL/RDF des Organigramm-Tools) werden in dieses
eine Modell normalisiert; alle weiteren Schritte (Layout, SVG, PDF, Berichte,
Vergleich, Suche) arbeiten nur noch mit OrgDocument.
"""

from collections.abc import Iterator

from pydantic import BaseModel, Field

STATUS_WERTE = ("besetzt", "unbesetzt", "vertreten")  # D-54, Organisationsmodell 6.3


class Position(BaseModel):
    """Ein Posten (org:Post) mit Rolle, Status und ggf. Person.

    `status` ist der Text aus der Quelle (unveraendert). `deputy` (Vertretung) und `remark`
    (Bemerkung) kommen aus dem Organisationsmodell (D-54); ein Statustext, der eigentlich eine
    Rolle oder Bemerkung ist (z. B. "Stellvertretung", "Vorsitzender"), landet zusaetzlich in
    `remark`, wenn die Quelle keine Bemerkung hat."""

    uri: str = ""
    role: str = ""
    status: str = ""
    person_name: str = ""
    person_uri: str = ""
    deputy: str = ""
    remark: str = ""

    @property
    def status_norm(self) -> str:
        """Kontrollierter Status besetzt/unbesetzt/vertreten, "" wenn unbekannt oder keiner."""
        s = " ".join(self.status.strip().lower().split())
        if not s:
            return ""
        if self.is_vacant:
            return "unbesetzt"
        if "ansprechperson" in s or s.startswith("vertreten") or s == "vertretendurchansprechperson":
            return "vertreten"
        if s == "besetzt":
            return "besetzt"
        return ""

    @property
    def status_is_remark(self) -> bool:
        """Statustext vorhanden, aber kein kontrollierter Status (Rolle/Bemerkung, 6.3)."""
        return bool(self.status.strip()) and not self.status_norm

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
    sort_order: int | None = None  # D-73: manuelle Reihenfolge unter Geschwistern (JSON layout.order)
    orientation: str = ""
    address: dict[str, object] = Field(default_factory=dict)
    contact: dict[str, object] = Field(default_factory=dict)
    positions: list[Position] = Field(default_factory=list)
    children: list[Unit] = Field(default_factory=list)
    orphan_parent: str = ""  # TTL: org:unitOf auf unbekannte Einheit (fehlende Elterndaten)
    # D-54 Organisationsmodell: Angaben zur Organisation (an der Wurzel) und zur Ebene
    carrier: str = ""  # Traeger: bund | land | kommune | mittelbar (Rohwert, wenn unbekannt)
    authority_level: str = ""  # Behoerdenstufe: oberste | obere | mittlere | untere
    federal_state: str = ""
    ags: str = ""  # Amtlicher Gemeindeschluessel (Kommune)
    legal_form: str = ""
    level_label: str = ""  # Ebenen-Label aus der Quelle (z. B. "Amt", "Fachbereich")
    kgst_code: str = ""  # KGSt-Kennziffer (z. B. "51")
    parent_conflict: str = ""  # TTL: org:hasUnit eines anderen Elternteils widerspricht org:unitOf
    cycle_parent: str = ""  # Elternangabe, die einen Zyklus erzeugt haette (Einheit wird Wurzel)

    def iter_units(self) -> Iterator[Unit]:
        yield self
        for child in self.children:
            yield from child.iter_units()

    def find(self, unit_id: str) -> Unit | None:
        for u in self.iter_units():
            if u.id == unit_id:
                return u
        return None


Unit.model_rebuild()

# "angebunden" (D-61): freistehende Einheit haengt seitlich an einer anderen, ohne ihr unterstellt
# zu sein (z. B. Parlamentarische Staatssekretaere am Minister, ein Gremium an der Leitung)
RELATION_ARTEN = ("betreut", "dienstaufsicht", "rechtsaufsicht", "fachaufsicht", "angebunden")


class Relation(BaseModel):
    """Beziehung ausserhalb der Linie (D-54): Aufsicht zwischen Organisationen oder
    "betreut" (Zustaendigkeit ohne Hierarchie). `source`/`target` sind Einheiten-IDs dieses
    Dokuments. Bei Aufsicht darf eine Seite eine Organisation ausserhalb des Dokuments sein
    (Kommunalaufsicht durch den Kreis, Fachaufsicht ueber eine nachgeordnete Behoerde); sie
    traegt dann ein Label. Richtung: `source` uebt die Aufsicht ueber `target` aus bzw.
    `source` betreut `target`."""

    kind: str
    source: str
    target: str
    origin: str = "explizit"  # explizit | abgeleitet
    source_label: str = ""
    target_label: str = ""


class MatrixCell(BaseModel):
    """Zelle der Matrix (D-75) mit Aufgabe (D-83, W38): ``label`` ist der Text der Aufgabe,
    ``responsible`` der Name der verantwortlichen Person (wird pseudonymisiert)."""

    row: str
    column: str
    label: str = ""
    responsible: str = ""


class Matrix(BaseModel):
    """Matrix-Organisation (D-75): Zeilen und Spalten sind Einheiten des Dokuments, die sich
    kreuzen (z. B. Schichten x Streams). ``owner`` ist die Einheit, unter der die Matrix steht;
    ihre anderen Untereinheiten (z. B. ein Programmbuero) stehen in der Ansicht seitlich."""

    title: str = ""
    owner: str = ""
    rows: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    cells: list[MatrixCell] = Field(default_factory=list)


class Subtask(BaseModel):
    """Teilaufgabe im Geschaeftsverteilungsplan (D-84)."""

    id: str = ""
    description: str = ""


class Task(BaseModel):
    """Aufgabe im Geschaeftsverteilungsplan (D-84). ``unit`` ist die ID einer Einheit dieses
    Dokuments; der Name steht nur an der Einheit, damit eine Umbenennung ueberall wirkt."""

    id: str = ""
    unit: str = ""
    description: str = ""
    subtasks: list[Subtask] = Field(default_factory=list)


class Gvpl(BaseModel):
    """Geschaeftsverteilungsplan (D-84): Aufgaben je Einheit, eigener Stand neben dem
    Organigramm. Struktur Aufgabe -> Teilaufgaben nach dem Vorbild von KIRAS (BMUV)."""

    title: str = ""
    as_of: str = ""
    tasks: list[Task] = Field(default_factory=list)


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
    relations: list[Relation] = Field(default_factory=list)
    matrix: Matrix | None = None  # D-75
    matrix_issues: list[str] = Field(default_factory=list)  # D-75: Korrekturen beim Einlesen
    gvpl: Gvpl | None = None  # D-84: Geschaeftsverteilungsplan
    gvpl_issues: list[str] = Field(default_factory=list)  # D-84: Korrekturen beim Einlesen
    # D-118: Ebenen unter der Leitung, von oben nach unten (eigene Organisation; JSON document.levels,
    # TTL orgt:ebenen). Leer = Ebenen aus der Organisationsart bzw. dem Traeger.
    levels: list[str] = Field(default_factory=list)
    # D-119: Organisationsart, die der Assistent gewaehlt hat (JSON document.orgArt, TTL orgt:organisationsart);
    # leer = Voreinstellung des Mandanten
    org_art: str = ""
    level_issues: list[str] = Field(default_factory=list)  # D-118: Korrekturen beim Einlesen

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

    def attached_map(self) -> dict[str, str]:
        """Anbindung (D-61): freistehende Einheit -> Ziel-Einheit, wie sie der Baum zeichnet.

        Gilt nur fuer Wurzeln ohne Untereinheiten, die nicht die Hauptorganisation sind (sie stehen
        dann seitlich neben dem Ziel wie ein Stab, D-30). Das Ziel muss im Dokument stehen und darf
        selbst nicht angebunden sein (keine Ketten); je Einheit zaehlt die erste Anbindung. Die
        Anbindung ist keine Unterstellung: Bericht, Kennzahlen und Ebenen sehen weiter eine Wurzel."""
        roots = {r.id: r for r in self.organisations}
        ids = {u.id for u in self.iter_units()}
        out: dict[str, str] = {}
        for r in self.relations:
            if r.kind.strip().lower() != "angebunden" or r.source in out:
                continue
            src = roots.get(r.source)
            if src is None or src.is_main or src.children or r.target not in ids or r.target == r.source:
                continue
            out[r.source] = r.target
        return {s: t for s, t in out.items() if t not in out}

    def parent_map(self) -> dict[str, str]:
        """Kind-ID -> Eltern-ID (leere Wurzeln fehlen). Bei doppelten IDs zaehlt nur die erste
        Fundstelle in Baumreihenfolge, wie bei ``find`` (Wurzeln eingeschlossen). Damit zeigt jede ID
        auf eine ID, deren erste Fundstelle frueher liegt, und die Abbildung kann keinen Zyklus
        enthalten. Vorher brachten doppelte IDs (Kind mit der ID der Wurzel, vertauschte IDs) jede
        Schleife zum Haengen, die nach oben laeuft (Suche, Erreichbarkeit, KIRAS-Export; Fix nach
        Advisor W42/W43). Aufwand linear."""
        out: dict[str, str] = {}
        seen: set[str] = set()

        def walk(u: Unit, parent: str | None) -> None:
            if u.id not in seen:
                seen.add(u.id)
                if parent is not None:
                    out[u.id] = parent
            for c in u.children:
                walk(c, u.id)

        for root in self.organisations:
            walk(root, None)
        return out
