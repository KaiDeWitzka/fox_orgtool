"""Organigramm als JSON oder TTL schreiben (W13, D-58).

Gegenstueck zu `app/parsers.py`: Was hier entsteht, liest der Parser verlustfrei wieder ein
(Einheiten, Typen, Kuerzel, Hierarchie, Posten mit Rolle/Status/Vertretung/Bemerkung, Angaben des
Organisationsmodells, Personen, Kontakt und Anschrift). Personen stehen nur drin, wenn die Quelle
sie liefert: der PDF-Import erkennt keine, im Assistenten (W15) traegt sie der Nutzer selbst ein.
"""

import json
import re
from typing import Any

from rdflib import RDF, RDFS, SKOS, BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS

from .kiras import to_kiras
from .models import Gvpl, Matrix, OrgDocument, Position, Unit

ORG = Namespace("http://www.w3.org/ns/org#")
VCARD = Namespace("http://www.w3.org/2006/vcard/ns#")
BUNDORGS = Namespace("https://example.org/vokabular/bundorgs/")
ORGT = Namespace("https://example.org/vokabular/orgt#")
BASE = "https://example.org/import/"


def _slug(text: str) -> str:
    t = text.lower()
    t = t.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t or "x"


# --- JSON ------------------------------------------------------------------------------------


def _json_position(p: Position) -> dict[str, Any]:
    out: dict[str, Any] = {"positionType": p.role, "person": {"name": p.person_name} if p.person_name else {}}
    if p.status:
        out["positionStatus"] = p.status
    if p.deputy:
        out["deputy"] = p.deputy
    if p.remark:
        out["remark"] = p.remark
    return out


def _json_unit(u: Unit) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": u.id,
        "type": u.type,
        "name": u.name,
        "altName": u.alt_name,
        "positions": [_json_position(p) for p in u.positions],
        "departments": [],
        "organisations": [_json_unit(c) for c in u.children],
    }
    if u.contact:
        out["contact"] = dict(u.contact)
    if u.address:
        out["address"] = dict(u.address)
    if u.is_main:
        out["isMainOrganisation"] = True
    for key, value in (
        ("purpose", u.purpose),
        ("carrier", u.carrier),
        ("authorityLevel", u.authority_level),
        ("federalState", u.federal_state),
        ("ags", u.ags),
        ("legalForm", u.legal_form),
        ("levelLabel", u.level_label),
        ("kgstCode", u.kgst_code),
    ):
        if value:
            out[key] = value
    layout: dict[str, Any] = {}
    if u.bg_color:
        layout["bgColor"] = u.bg_color
    if u.sort_order is not None:
        layout["order"] = u.sort_order
    if layout:
        out["layout"] = layout
    return out


def to_json(doc: OrgDocument) -> bytes:
    data: dict[str, Any] = {
        "document": {
            "title": doc.title,
            "version": doc.version,
            "paperSize": doc.paper_size or "A0",
            "paperOrientation": doc.paper_orientation or "landscape",
            "note": doc.note,
            **({"levels": list(doc.levels)} if doc.levels else {}),  # D-118: eigene Ebenen
            **({"orgArt": doc.org_art} if doc.org_art else {}),  # D-119: Organisationsart
        },
        "organisations": [_json_unit(r) for r in doc.organisations],
    }
    if doc.relations:
        data["relations"] = [
            {
                "type": r.kind,
                "from": r.source,
                "to": r.target,
                "origin": r.origin,
                # D-96: Name einer Organisation ausserhalb des Dokuments (fehlte bisher im Export)
                **({"fromLabel": r.source_label} if r.source_label else {}),
                **({"toLabel": r.target_label} if r.target_label else {}),
            }
            for r in doc.relations
            if r.origin != "abgeleitet"  # abgeleitete Beziehungen entstehen beim Einlesen neu
        ]
    if doc.matrix is not None:
        m = doc.matrix
        data["matrix"] = {
            "title": m.title,
            "owner": m.owner,
            "rows": m.rows,
            "columns": m.columns,
            "cells": [
                {
                    "row": c.row,
                    "column": c.column,
                    "label": c.label,
                    **({"responsible": c.responsible} if c.responsible else {}),
                }
                for c in m.cells
            ],
        }
    if doc.gvpl is not None:  # D-84: Geschaeftsverteilungsplan, Einheit nur als ID
        data["gvpl"] = gvpl_to_json(doc.gvpl)
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# --- TTL -------------------------------------------------------------------------------------


def _ttl_unit_triples(g: Graph, s: URIRef, u: Unit) -> None:
    g.add((s, RDF.type, ORG.Organization if u.is_main else ORG.OrganizationalUnit))
    if u.type:
        cls = ORGT["typ-" + _slug(u.type)]
        g.add((s, RDF.type, cls))
        g.add((cls, RDFS.label, Literal(u.type, lang="de")))
    g.add((s, RDFS.label, Literal(u.name, lang="de")))
    if u.alt_name:
        g.add((s, SKOS.altLabel, Literal(u.alt_name)))
    if u.purpose:
        g.add((s, ORG.purpose, Literal(u.purpose)))
    for pred, value in (
        ("traeger", u.carrier),
        ("behoerdenstufe", u.authority_level),
        ("bundesland", u.federal_state),
        ("ags", u.ags),
        ("rechtsform", u.legal_form),
        ("ebenenLabel", u.level_label),
        ("kgstKennziffer", u.kgst_code),
        ("hintergrundfarbe", u.bg_color),
    ):
        if value:
            g.add((s, ORGT[pred], Literal(value)))
    if u.sort_order is not None:
        g.add((s, ORGT.reihenfolge, Literal(u.sort_order)))
    for key, cvalue in u.contact.items():
        if key in ("email", "tel", "url"):
            g.add((s, VCARD[key], Literal(str(cvalue))))
    if u.address.get("adr"):
        g.add((s, VCARD.adr, Literal(str(u.address["adr"]))))


def _ttl_posts(g: Graph, s: URIRef, u: Unit) -> None:
    for i, p in enumerate(u.positions):
        post = URIRef(f"{s}/posten-{i + 1}")
        g.add((post, RDF.type, ORG.Post))
        g.add((post, RDFS.label, Literal(p.role)))
        g.add((s, ORG.hasPost, post))
        if p.status:
            st = ORGT["status-" + _slug(p.status)]
            g.add((post, BUNDORGS.positionsstatus, st))
            g.add((st, RDFS.label, Literal(p.status, lang="de")))
        if p.person_name:
            person = URIRef(f"{post}/person")
            g.add((person, RDFS.label, Literal(p.person_name)))
            g.add((post, ORG.heldBy, person))
        if p.deputy:
            g.add((post, ORGT.vertretung, Literal(p.deputy)))
        if p.remark:
            g.add((post, ORGT.bemerkung, Literal(p.remark)))


def _ttl_subjects(doc: OrgDocument, base: str) -> dict[int, URIRef]:
    """Subjekt je Einheit (Schluessel: ``id()`` des Objekts). Die erste Fundstelle jeder ID bekommt
    ``einheit/<slug>``; weitere Fundstellen derselben ID und IDs mit schon vergebenem Kurznamen
    (``a b`` und ``a_b``) bekommen ``<slug>-2``, ``-3`` ..., ohne einen vergebenen oder spaeter
    benoetigten Kurznamen zu treffen. Vorher brach der Export mit "ID doppelt" ab (Fix D-89)."""
    units = list(doc.iter_units())
    taken: set[str] = set()
    out: dict[int, URIRef] = {}
    first: set[str] = set()
    for u in units:  # 1. Durchlauf: erste Fundstelle jeder ID mit freiem Kurznamen
        slug = _slug(u.id)
        if u.id not in first and slug not in taken:
            first.add(u.id)
            taken.add(slug)
            out[id(u)] = URIRef(base + "einheit/" + slug)
    nxt: dict[str, int] = {}  # naechster Zaehler je Kurzname: linear statt quadratisch
    for u in units:  # 2. Durchlauf: Wiederholungen und Kurznamen-Kollisionen
        if id(u) in out:
            continue
        slug = _slug(u.id)
        n = nxt.get(slug, 2)
        while f"{slug}-{n}" in taken:
            n += 1
        nxt[slug] = n + 1
        taken.add(f"{slug}-{n}")
        out[id(u)] = URIRef(f"{base}einheit/{slug}-{n}")
    return out


def _ttl_art_und_ebenen(g: Graph, organogram: URIRef, doc: OrgDocument) -> None:
    """D-118: eigene Ebenen als geordnete Liste; D-119: Organisationsart aus dem Assistenten."""
    if doc.levels:
        head = BNode()
        Collection(g, head, [Literal(name) for name in doc.levels])
        g.add((organogram, ORGT.ebenen, head))
    if doc.org_art:
        g.add((organogram, ORGT.organisationsart, Literal(doc.org_art)))


def to_ttl(doc: OrgDocument) -> bytes:
    g = Graph()
    g.bind("org", ORG)
    g.bind("bundorgs", BUNDORGS)
    g.bind("orgt", ORGT)
    g.bind("vcard", VCARD)
    g.bind("skos", SKOS)
    g.bind("dcterms", DCTERMS)
    base = BASE + _slug(doc.title or "organigramm") + "/"
    organogram = URIRef(base + "organigramm")
    g.add((organogram, RDF.type, BUNDORGS.Organogram))
    g.add((organogram, RDFS.label, Literal(doc.title or "Organigramm", lang="de")))
    if doc.version:
        g.add((organogram, DCTERMS.issued, Literal(doc.version)))
    _ttl_art_und_ebenen(g, organogram, doc)
    subject = _ttl_subjects(doc, base)

    def node(u: Unit) -> URIRef:
        return subject[id(u)]

    def add_unit(u: Unit, parent: URIRef | None) -> None:
        s = node(u)
        _ttl_unit_triples(g, s, u)
        if parent is None:
            g.add((organogram, BUNDORGS.contains, s))
        else:
            g.add((s, ORG.unitOf, parent))
            g.add((parent, ORG.hasUnit, s))
        _ttl_posts(g, s, u)
        for c in u.children:
            add_unit(c, s)

    for root in doc.organisations:
        add_unit(root, None)
    by_id: dict[str, URIRef] = {}
    for u in doc.iter_units():  # Verweise auf die erste Fundstelle, wie find (D-89)
        by_id.setdefault(u.id, node(u))
    extern = _ttl_extern(doc, base, by_id, {str(v).rsplit("/", 1)[-1] for v in subject.values()})
    einheiten = set(by_id.values())
    for r in doc.relations:
        if r.origin == "abgeleitet":
            continue
        # D-96: Seiten ausserhalb des Dokuments als eigene Ressource mit Label (bisher fiel die
        # Beziehung weg); der Parser liest sie als Organisation ausserhalb (_ttl_relations)
        src = by_id.get(r.source) or extern[r.source]
        tgt = by_id.get(r.target) or extern[r.target]
        g.add((src, ORGT[r.kind], tgt))
        for res, label in ((src, r.source_label), (tgt, r.target_label)):
            # erster Name gewinnt, falls dieselbe externe ID verschieden benannt ist (D-96)
            if label and res not in einheiten and (res, RDFS.label, None) not in g:
                g.add((res, RDFS.label, Literal(label, lang="de")))
    if doc.matrix is not None:
        _ttl_matrix(g, doc.matrix, by_id, base)
    if doc.gvpl is not None:
        _ttl_gvpl(g, doc.gvpl, by_id, base)
    return g.serialize(format="turtle").encode("utf-8")


def _ttl_extern(doc: OrgDocument, base: str, by_id: dict[str, URIRef], units: set[str]) -> dict[str, URIRef]:
    """Ressource je Organisation ausserhalb des Dokuments (D-96): ``extern/<kurzname>``. Der
    Kurzname trifft weder eine Einheit noch eine andere externe ID, denn eingelesen wird die ID
    ueber den lokalen Namen (``D1`` und ``d1`` ergaeben sonst dieselbe ID wie die Einheit). Wie bei
    den Einheiten (D-89) behalten IDs, die schon ein gueltiger Kurzname sind, ihn im ersten
    Durchlauf; der Zusatz trifft so keine vorhandene ID, unabhaengig von der Reihenfolge."""
    ids: list[str] = []
    for r in doc.relations:
        if r.origin == "abgeleitet":
            continue
        for ext in (r.source, r.target):
            if ext not in by_id and ext not in ids:
                ids.append(ext)
    taken = set(units)
    out: dict[str, URIRef] = {}
    for ext in ids:  # 1. Durchlauf: ID ist schon ein freier Kurzname
        if _slug(ext) == ext and ext not in taken:
            taken.add(ext)
            out[ext] = URIRef(f"{base}extern/{ext}")
    for ext in ids:  # 2. Durchlauf: uebrige IDs mit Zusatz
        if ext in out:
            continue
        slug = name = _slug(ext)
        n = 1
        while name in taken:
            n += 1
            name = f"{slug}-{n}"
        taken.add(name)
        out[ext] = URIRef(f"{base}extern/{name}")
    return out


def _ttl_matrix(g: Graph, m: Matrix, by_id: dict[str, URIRef], base: str) -> None:
    """D-75: Zeilen und Spalten als geordnete RDF-Listen; W38 (D-83): Aufgaben je Zelle."""
    ms = URIRef(base + "matrix")
    g.add((ms, RDF.type, ORGT.Matrix))
    if m.title:
        g.add((ms, RDFS.label, Literal(m.title, lang="de")))
    if m.owner in by_id:
        g.add((ms, ORGT.verantwortlich, by_id[m.owner]))
    for pred, ids in ((ORGT.zeilen, m.rows), (ORGT.spalten, m.columns)):
        head = BNode()
        Collection(g, head, [by_id[i] for i in ids if i in by_id])
        g.add((ms, pred, head))
    for c in m.cells:  # D-83 (W38): Aufgaben je Zelle
        if c.row not in by_id or c.column not in by_id:
            continue
        cell = BNode()
        g.add((ms, ORGT.zelle, cell))
        g.add((cell, ORGT.zeile, by_id[c.row]))
        g.add((cell, ORGT.spalte, by_id[c.column]))
        if c.label:
            g.add((cell, RDFS.label, Literal(c.label, lang="de")))
        if c.responsible:
            g.add((cell, ORGT.zustaendig, Literal(c.responsible)))


def gvpl_to_json(gv: Gvpl) -> dict[str, Any]:
    """JSON-Block ``gvpl`` (D-84); gemeinsam fuer Export und Bearbeiten (D-90)."""
    return {
        "title": gv.title,
        "asOf": gv.as_of,
        "tasks": [
            {
                "id": t.id,
                "unit": t.unit,
                "description": t.description,
                "subtasks": [{"id": st.id, "description": st.description} for st in t.subtasks],
            }
            for t in gv.tasks
        ],
    }


def _ttl_gvpl(g: Graph, gv: Gvpl, by_id: dict[str, URIRef], base: str, plan: URIRef | None = None) -> None:
    """D-84: Aufgaben je Einheit mit Teilaufgaben, Reihenfolge ueber orgt:reihenfolge. Eine
    verwaiste Aufgabe (Einheit fehlt im Dokument) behaelt die ID als orgt:einheitKennung."""
    ps = plan if plan is not None else URIRef(base + "gvpl")  # D-90: bisheriger Ort beim Bearbeiten
    g.add((ps, RDF.type, ORGT.Geschaeftsverteilungsplan))
    if gv.title:
        g.add((ps, RDFS.label, Literal(gv.title, lang="de")))
    if gv.as_of:
        g.add((ps, DCTERMS.issued, Literal(gv.as_of)))
    for i, t in enumerate(gv.tasks, 1):
        a = URIRef(f"{ps}/aufgabe-{i}")
        g.add((ps, ORGT.aufgabe, a))
        g.add((a, RDF.type, ORGT.Aufgabe))
        g.add((a, ORGT.reihenfolge, Literal(i)))
        if t.id:
            g.add((a, ORGT.kennung, Literal(t.id)))
        if t.unit in by_id:
            g.add((a, ORGT.einheit, by_id[t.unit]))
        elif t.unit:
            g.add((a, ORGT.einheitKennung, Literal(t.unit)))
        g.add((a, RDFS.label, Literal(t.description, lang="de")))
        for k, st in enumerate(t.subtasks, 1):
            sn = URIRef(f"{a}/teil-{k}")
            g.add((a, ORGT.teilaufgabe, sn))
            g.add((sn, RDF.type, ORGT.Teilaufgabe))
            g.add((sn, ORGT.reihenfolge, Literal(k)))
            if st.id:
                g.add((sn, ORGT.kennung, Literal(st.id)))
            g.add((sn, RDFS.label, Literal(st.description, lang="de")))


def serialize(doc: OrgDocument, fmt: str) -> bytes:
    if fmt == "json":
        return to_json(doc)
    if fmt == "ttl":
        return to_ttl(doc)
    if fmt == "kiras":  # D-85: Geschaeftsverteilungsplan im Format von KIRAS
        return to_kiras(doc)
    raise ValueError(f"unbekanntes Format: {fmt}")
