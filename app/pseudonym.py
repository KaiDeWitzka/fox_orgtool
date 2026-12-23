"""UC5 / Welle 6 + W9 (Review R5): deterministische Pseudonymisierung.

Das Mapping real -> pseudo liegt serverseitig im Daten-Volume
({data_dir}/pseudonym/<uuid>.json) und nie im Repo. Pseudonyme sind pro Dokument stabil,
die Nummerierung folgt der sha256-Reihenfolge der Namen (nicht alphabetisch — die Nummer
verrät keine Sortierung, W9/R5-Hinweis). Ersetzt werden Personen-Namen (Positionen) und
deren Vorkommen in Kontakt-/Adresswerten inklusive Namens-Slugs (z. B. E-Mail
erika.beispiel@... -> person-1@...); Personen-URIs werden auf example.org-Pseudonyme
abgebildet. TTL/RDF wird graph-basiert pseudonymisiert (rdflib), nicht nur per Literal.
"""

import hashlib
import json
import os
import re
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .colors import rank_map
from .models import OrgDocument
from .orgart import art_des_dokuments, dokument_ebene
from .orgmodell import kategorie, schluessel

# --- Optionen (D-74): Pseudonym-Vorlage und Klartext fuer die Leitungsebenen -------------------
# Das Mapping speichert immer die kanonische Form "Person <n>" (stabile Nummer je Person und
# Dokument, Format wie bisher). Die Vorlage bestimmt nur die Ausgabe; URIs bleiben nummeriert,
# damit Personen im TTL-Graphen getrennt bleiben, auch wenn die Vorlage keine Nummer hat.
DEFAULT_VORLAGE = "Person {n}"
VORLAGE_MAX = 40
_VORLAGE_RE = re.compile(r"^[\w .,:()/+-]*(\{n\}[\w .,:()/+-]*)?$")
_CANON_RE = re.compile(r"^Person (\d+)$")

# Klartext "bis einschliesslich" dieser Ebene (Ebenen wie im Schema "Ebenen", colors.rank_map)
KLARTEXT_EBENEN: dict[str, int | None] = {
    "keine": None,
    "leitung": 0,  # Minister/in, Praesident/in, Buergermeister/in
    "sts": 1,  # Staatssekretaer/in, Parlamentarische/r StS; Kommune: Dezernat
    "abteilung": 2,  # Abteilungsleitung; Kommune: Amt, Fachbereich
    "unterabteilung": 3,  # Unterabteilung, Referatsgruppe; Kommune: Abteilung, Sachgebiet
}
# Nur Leitungsposten (und ihre Vertretung) in Linien- und Leitungseinheiten. Persoenliche
# Referent:innen, Sekretariate, Stabs- und Beauftragtenstellen bleiben pseudonymisiert.
_LEITUNG_TEILE = (
    "leitung",
    "leiter",
    "minister",
    "staatssekretaer",
    "praesident",
    "direktor",
    "buergermeister",
    "landrat",
    "landraetin",
    "beigeordnet",
    "dezernent",
    "vertret",
)
_KLARTEXT_KATEGORIEN = ("organisation", "leitungsfunktion", "linie")


@dataclass(frozen=True)
class PseudoOptions:
    vorlage: str = DEFAULT_VORLAGE
    klartext: frozenset[str] = field(default_factory=frozenset)  # Namen, die im Klartext bleiben


def check_vorlage(value: object) -> str | None:
    """Fehlermeldung oder None. Erlaubt: Buchstaben, Ziffern, Leerzeichen, .,:()/+- und
    hoechstens einmal den Platzhalter {n} fuer die laufende Nummer."""
    if not isinstance(value, str):
        return "Text erwartet"
    v = value.strip()
    if not v or len(v) > VORLAGE_MAX:
        return f"1 bis {VORLAGE_MAX} Zeichen"
    if not _VORLAGE_RE.match(v) or not re.search(r"[^\W_]", v.replace("{n}", "")):
        return "nur Buchstaben, Ziffern, Leerzeichen, .,:()/+- und einmal {n}"
    return None


def render_pseudo(canon: str, vorlage: str = DEFAULT_VORLAGE) -> str:
    """Kanonisches Pseudonym ("Person 7") in der Ausgabeform der Vorlage."""
    m = _CANON_RE.match(canon)
    if m is None or check_vorlage(vorlage):
        return canon
    return vorlage.strip().replace("{n}", m.group(1))


def _ist_leitung(role: str) -> bool:
    key = schluessel(role)
    return any(t in key for t in _LEITUNG_TEILE)


def klartext_namen(doc: OrgDocument, ebene: str) -> frozenset[str]:
    """D-119: Kategorien nach der Art des Dokuments (Assistent), sonst des Mandanten."""
    with art_des_dokuments(doc):
        return _klartext_namen(doc, ebene)


def _klartext_namen(doc: OrgDocument, ebene: str) -> frozenset[str]:
    """Personen (Inhaber:in und Vertretung) auf Leitungsposten bis einschliesslich ``ebene``.
    Wer einmal im Klartext steht, steht ueberall im Klartext (der Name ist ohnehin sichtbar)."""
    limit = KLARTEXT_EBENEN.get(ebene)
    if limit is None:
        return frozenset()
    ranks = rank_map(doc)
    out: set[str] = set()
    for u in doc.iter_units():
        # D-118: eine Einheit auf einer Ebene der Datei ist Linie, auch wenn die Verwaltung den Typ nicht kennt
        linie = kategorie(u) in _KLARTEXT_KATEGORIEN or dokument_ebene(doc, u) is not None
        if ranks.get(u.id, 99) > limit or not linie:
            continue
        for p in u.positions:
            if _ist_leitung(p.role):
                out.update(n for n in (p.person_name, p.deputy) if n.strip())
    return frozenset(out)


def options_for(doc: OrgDocument, vorlage: str = DEFAULT_VORLAGE, ebene: str = "keine") -> PseudoOptions:
    return PseudoOptions(vorlage=vorlage, klartext=klartext_namen(doc, ebene))


def _ausgabe(mapping: dict[str, str], opts: PseudoOptions) -> dict[str, str]:
    """Mapping fuer die Ausgabe: Klartext-Namen fallen heraus, Pseudonyme in Vorlagenform."""
    return {r: render_pseudo(c, opts.vorlage) for r, c in mapping.items() if r not in opts.klartext}


# Dokument-UUIDs sind hex (uuid4().hex[:12]) — Allowlist gegen Path-Traversal (CodeQL py/path-injection)
_UUID_RE = re.compile(r"^[0-9a-f]{12}$")


def mapping_path(data_dir: str | Path, uuid: str) -> Path:
    # Sanitizer (CodeQL py/path-injection): nur der validierte Match darf in den Pfad
    m = _UUID_RE.fullmatch(str(uuid))
    if m is None:
        raise ValueError("ungueltige Dokument-UUID")
    return Path(data_dir) / "pseudonym" / f"{m.group(0)}.json"


def load_mapping(data_dir: str | Path, uuid: str) -> dict[str, str]:
    p = mapping_path(data_dir, uuid)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return {str(k): str(v) for k, v in data.items()}
        except json.JSONDecodeError, OSError:
            return {}
    return {}


def save_mapping(data_dir: str | Path, uuid: str, mapping: dict[str, str]) -> None:
    p = mapping_path(data_dir, uuid)
    p.parent.mkdir(parents=True, exist_ok=True)
    with suppress(OSError):
        p.parent.chmod(0o700)  # W12/D-45: Klarname-Mappings nur fuer die App-UID (DSGVO)
    # R11: atomar schreiben und direkt mit 0o600 anlegen (nie Umask-Rechte, kein halbes JSON)
    payload = json.dumps(mapping, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(payload)
    os.replace(tmp, p)  # atomar
    p.chmod(0o600)


def delete_mapping(data_dir: str | Path, uuid: str) -> None:
    """Mapping mit dem Dokument loeschen (manuell + Auto-Loeschung) — sonst verwaiste
    Re-Identifikationsquelle (DSGVO, W12/D-45). Ungueltige UUID wird ignoriert."""
    with suppress(ValueError, OSError):
        mapping_path(data_dir, uuid).unlink(missing_ok=True)


def repair_mapping_permissions(data_dir: str | Path) -> None:
    """R11: Rechte reparieren (Altbestand vor W12) — Verzeichnis 0o700, Mapping-Dateien 0o600."""
    d = Path(data_dir) / "pseudonym"
    if not d.is_dir():
        return
    with suppress(OSError):
        d.chmod(0o700)
    for f in d.glob("*.json"):
        with suppress(OSError):
            f.chmod(0o600)


def cleanup_orphan_mappings(data_dir: str | Path, known_uuids: set[str]) -> list[str]:
    """R11/D-45: verwaiste Mappings loeschen — Datei im pseudonym/-Verzeichnis, deren UUID
    nicht mehr in der Dokument-Tabelle steht (Dokument vor W12 geloescht)."""
    d = Path(data_dir) / "pseudonym"
    removed: list[str] = []
    if not d.is_dir():
        return removed
    for f in sorted(d.glob("*.json")):
        m = _UUID_RE.fullmatch(f.stem)
        if m and m.group(0) not in known_uuids:
            with suppress(OSError):
                f.unlink()
                removed.append(m.group(0))
    return removed


def _slug(text: str) -> str:
    """Name -> URI-/E-Mail-Slug (erika.beispiel -> erika-beispiel)."""
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def _pseudo_uri(pseudo: str) -> str:
    return f"https://example.org/pseudo/{_slug(pseudo)}"


def _variants(real: str) -> list[str]:
    """Alle Schreibweisen eines Namens, die in Texten/URIs vorkommen können."""
    s = _slug(real)
    return [real, s, s.replace("-", "."), s.replace("-", "_")]


def _apply_text(text: str, mapping: dict[str, str]) -> str:
    """Ersetzt Namen laengste zuerst (keine Reste wie 'Person 1-Lang') inkl. Slug-Varianten
    (E-Mail-Adressen, URI-Slugs)."""
    pairs: list[tuple[str, str]] = []
    for real, pseudo in mapping.items():
        if not real or len(real) < 3:
            continue
        pairs.append((real, pseudo))
        ps = _slug(pseudo)
        for v in _variants(real)[1:]:
            if len(v) >= 3:
                pairs.append((v, ps))
    pairs.sort(key=lambda kv: len(kv[0]), reverse=True)
    for variant, replacement in pairs:
        text = text.replace(variant, replacement)
    return text


def pseudonymize_document(doc: OrgDocument, mapping: dict[str, str], opts: PseudoOptions | None = None) -> OrgDocument:
    """Gibt eine pseudonymisierte Kopie zurueck; `mapping` wird dabei ggf. erweitert.
    Nummerierung: sha256-Reihenfolge (stabil pro Dokument, nicht alphabetisch). Auch
    Klartext-Namen bekommen eine Nummer, damit die Nummern bei geaenderter Einstellung bleiben."""
    opts = opts or PseudoOptions()
    out = doc.model_copy(deep=True)
    # D-54: `deputy` (Vertretung) nennt eine Person -> wie person_name pseudonymisieren
    names = {n for u in out.iter_units() for p in u.positions for n in (p.person_name, p.deputy) if n.strip()}
    if out.matrix is not None:  # D-83 (W38): Verantwortliche in Matrix-Zellen
        names |= {c.responsible for c in out.matrix.cells if c.responsible.strip()}
    reals = sorted(names, key=lambda n: hashlib.sha256(n.encode("utf-8")).hexdigest())
    for real in reals:
        if real not in mapping:
            mapping[real] = f"Person {len(mapping) + 1}"
    shown = _ausgabe(mapping, opts)
    for u in out.iter_units():
        for p in u.positions:
            if p.person_name and p.person_name in shown:
                canon = mapping[p.person_name]
                p.person_name = shown[p.person_name]
                if p.person_uri:
                    p.person_uri = _pseudo_uri(canon)
            if p.deputy.strip() and p.deputy in shown:
                p.deputy = shown[p.deputy]
            p.remark = _apply_text(p.remark, shown)
            p.status = _apply_text(p.status, shown)
        for obj in (u.contact, u.address):
            for k in list(obj.keys()):
                obj[k] = _apply_text(str(obj[k]), shown)
    if out.matrix is not None:
        for c in out.matrix.cells:
            c.responsible = shown.get(c.responsible, _apply_text(c.responsible, shown))
            c.label = _apply_text(c.label, shown)
    _pseudo_gvpl(out, shown)
    return out


def _pseudo_gvpl(out: OrgDocument, shown: dict[str, str]) -> None:
    """D-84: Aufgabentexte im Geschaeftsverteilungsplan auf bekannte Namen pruefen."""
    # D-87: Hinweise zitieren Aufgabentexte und koennen so Namen enthalten (Bericht, API)
    out.gvpl_issues = [_apply_text(i, shown) for i in out.gvpl_issues]
    out.matrix_issues = [_apply_text(i, shown) for i in out.matrix_issues]
    if out.gvpl is None:
        return
    for t in out.gvpl.tasks:
        t.description = _apply_text(t.description, shown)
        for st in t.subtasks:
            st.description = _apply_text(st.description, shown)


def pseudonymize_raw(filename: str, raw: bytes, mapping: dict[str, str], opts: PseudoOptions | None = None) -> bytes:
    """Pseudonymisiert die Original-Quelldatei: JSON strukturell, TTL/RDF graph-basiert
    (rdflib: Personen-Labels und -URIs, danach Literal-Ersetzung), sonst Text."""
    opts = opts or PseudoOptions()
    shown = _ausgabe(mapping, opts)
    lower = filename.lower()
    if lower.endswith(".json"):
        data = json.loads(raw.decode("utf-8"))

        def walk(o) -> None:
            if isinstance(o, dict):
                person = o.get("person")
                if isinstance(person, dict) and person.get("name") and str(person["name"]) in shown:
                    real = str(person["name"])
                    person["name"] = shown[real]
                    if person.get("uri"):
                        person["uri"] = _pseudo_uri(mapping.get(real, "person"))
                # W9/R5: Namen in ALLEN String-Werten ersetzen (nicht nur contact/address),
                # damit nirgendwo in der Exportdatei ein Klarname stehen bleibt
                for k, v in list(o.items()):
                    if isinstance(v, str):
                        o[k] = _apply_text(v, shown)
                    else:
                        walk(v)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    if isinstance(v, str):
                        o[i] = _apply_text(v, shown)
                    else:
                        walk(v)

        walk(data)
        return json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
    if lower.endswith((".ttl", ".rdf", ".n3", ".nt", ".trig")):
        return _pseudonymize_graph(raw, filename, mapping, opts)
    return _apply_text(raw.decode("utf-8"), shown).encode("utf-8")


def _pseudonymize_graph(raw: bytes, filename: str, mapping: dict[str, str], opts: PseudoOptions) -> bytes:
    """TTL/RDF graph-basiert pseudonymisieren (W9/R5): Personen an org:heldBy bekommen das
    Pseudonym als rdfs:label und eine example.org/pseudo-URI; alle anderen URIs mit Namens-Slug
    und alle Literale werden per Slug-Ersetzung bereinigt."""
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import ORG, RDFS
    from rdflib.util import guess_format

    fmt = guess_format(filename) or "turtle"
    g = Graph()
    g.parse(data=raw.decode("utf-8"), format=fmt)
    # 1) Personen-Ressourcen (Objekte von org:heldBy): Label -> Pseudonym, URI -> pseudo
    renames: dict[Any, URIRef] = {}
    for person in set(g.objects(None, ORG.heldBy)):
        label = next(iter(g.objects(person, RDFS.label)), None)
        if label is None:
            continue
        real = str(label)
        if real not in mapping:
            mapping[real] = f"Person {len(mapping) + 1}"
        if real in opts.klartext:
            continue  # Leitungsebene im Klartext (D-74)
        g.remove((person, RDFS.label, label))
        g.add((person, RDFS.label, Literal(render_pseudo(mapping[real], opts.vorlage))))
        renames[person] = URIRef(_pseudo_uri(mapping[real]))
    shown = _ausgabe(mapping, opts)
    # 2) Renames auf alle Tripel anwenden
    if renames:
        for s, p, o in list(g):
            if s in renames or o in renames:
                g.remove((s, p, o))
                g.add((renames.get(s, s), p, renames.get(o, o)))
    # 3) Verbleibende URIs mit Namens-Slug und alle Literale bereinigen
    for s, p, o in list(g):
        changed = False

        def fix(node):
            nonlocal changed
            if isinstance(node, URIRef):
                u = str(node)
                nu = _apply_text(u, shown)
                if nu != u:
                    changed = True
                    return URIRef(nu)
            elif isinstance(node, Literal):
                nv = _apply_text(str(node), shown)
                if nv != str(node):
                    changed = True
                    return Literal(nv, lang=node.language)
            return node

        ns, no = fix(s), fix(o)
        if changed:
            g.remove((s, p, o))
            g.add((ns, p, no))
    return g.serialize(format="turtle").encode("utf-8")
