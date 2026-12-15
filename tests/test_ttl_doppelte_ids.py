"""Fix (Advisor W43): TTL-Export bei doppelten Einheiten-IDs.

Der Writer bildet das Subjekt einer Einheit aus ihrer ID und brach mit ``ValueError("ID doppelt")``
ab, sobald ein Subjekt zweimal vorkam: bei doppelten IDs und bei verschiedenen IDs mit gleichem
Kurznamen (``a b`` und ``a_b``). Die API antwortete mit 500. Jetzt bekommt jede Fundstelle ein
eigenes Subjekt (``x``, ``x-2`` ...); Verweise gehen auf die erste Fundstelle wie ``find``.
Namen sind fiktiv.
"""

import json
from typing import Any

import pytest

from app.models import Gvpl, OrgDocument, Relation, Task, Unit
from app.parsers import parse_document
from app.writer import serialize


def _tree(doc: OrgDocument) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []

    def walk(u: Unit, depth: int) -> None:
        out.append((depth, u.name))
        for c in u.children:
            walk(c, depth + 1)

    for r in doc.organisations:
        walk(r, 0)
    return out


def _kind_wie_wurzel() -> OrgDocument:
    k = Unit(id="k", name="K", type="Referat")
    root = Unit(
        id="h",
        name="Haupt",
        type="Bundesministerium",
        is_main=True,
        children=[
            Unit(id="d", name="D-erst", type="Abteilung", children=[k]),
            Unit(id="d", name="D-zweit", type="Abteilung"),
            Unit(id="h", name="Kind wie Wurzel", type="Referat"),
        ],
    )
    return OrgDocument(title="T", organisations=[root])


def _vertauscht() -> OrgDocument:
    r1 = Unit(id="a", name="Wurzel A", is_main=True, children=[Unit(id="b", name="B unter A")])
    r2 = Unit(id="b", name="Wurzel B", children=[Unit(id="a", name="A unter B")])
    return OrgDocument(title="T", organisations=[r1, r2])


def _kurzname_gleich() -> OrgDocument:
    root = Unit(id="r", name="R", is_main=True, children=[Unit(id="a b", name="Leer"), Unit(id="a_b", name="Strich")])
    return OrgDocument(title="T", organisations=[root])


@pytest.mark.parametrize("make", [_kind_wie_wurzel, _vertauscht, _kurzname_gleich])
def test_ttl_export_und_rundlauf(make: Any) -> None:
    doc = make()
    back = parse_document("x.ttl", serialize(doc, "ttl"))
    assert _tree(back) == _tree(doc)  # jede Einheit bleibt, an ihrem Platz, mit ihrem Namen
    ids = [u.id for u in back.iter_units()]
    assert len(ids) == len(set(ids))  # im TTL eindeutig


def test_eindeutiger_zusatz_trifft_keine_vorhandene_id() -> None:
    root = Unit(
        id="r",
        name="R",
        is_main=True,
        children=[Unit(id="x", name="X1"), Unit(id="x", name="X2"), Unit(id="x-2", name="Echtes X-2")],
    )
    doc = OrgDocument(
        title="T",
        organisations=[root],
        relations=[Relation(kind="betreut", source="r", target="x-2")],
        gvpl=Gvpl(tasks=[Task(id="1", unit="x-2", description="gehoert zu Echtes X-2")]),
    )
    back = parse_document("x.ttl", serialize(doc, "ttl"))
    names = {u.id: u.name for u in back.iter_units()}
    assert names["x-2"] == "Echtes X-2"  # die echte ID behaelt ihr Subjekt
    assert back.gvpl.tasks[0].unit == "x-2"  # type: ignore[union-attr]
    assert [(r.source, r.target) for r in back.relations if r.origin != "abgeleitet"] == [("r", "x-2")]


def test_verweise_auf_erste_fundstelle() -> None:
    doc = _kind_wie_wurzel()
    doc.gvpl = Gvpl(tasks=[Task(id="1", unit="d", description="T")])
    doc.relations = [Relation(kind="betreut", source="k", target="d")]
    back = parse_document("x.ttl", serialize(doc, "ttl"))
    first = back.find(back.gvpl.tasks[0].unit)  # type: ignore[union-attr]
    assert first is not None and first.name == "D-erst"
    rel = next(r for r in back.relations if r.origin != "abgeleitet")
    assert back.find(rel.target).name == "D-erst"  # type: ignore[union-attr]


@pytest.mark.parametrize("pseudo", ["0", "1"])
def test_api_ttl_export_bei_doppelten_ids(client, pseudo: str) -> None:
    data = {
        "organisations": [
            {"id": "h", "isMainOrganisation": True, "name": "Haupt", "departments": [{"id": "h", "name": "Kind"}]}
        ]
    }
    raw = json.dumps(data).encode()
    uuid = client.post("/api/documents", files={"files": ("d.json", raw, "application/json")}).json()["created"][0][
        "uuid"
    ]
    r = client.get(f"/api/documents/{uuid}/export", params={"format": "ttl", "pseudo": pseudo})
    assert r.status_code == 200, r.text
    assert [n for _, n in _tree(parse_document("x.ttl", r.content))] == ["Haupt", "Kind"]


def test_ttl_upload_mit_doppelten_ids_export_und_pseudo(client) -> None:
    """Gespeichertes TTL mit wirklich doppelten IDs (zwei Namensraeume, gleicher lokaler Name):
    Export als TTL mit und ohne pseudo=1 liefert 200, Namen und Struktur bleiben."""
    root = Unit(
        id="h",
        name="Haupt",
        is_main=True,
        children=[Unit(id="d", name="D-erst"), Unit(id="dzwei", name="D-zweit")],
    )
    from rdflib import Graph, URIRef

    g = Graph().parse(data=serialize(OrgDocument(title="T", organisations=[root]), "ttl"), format="turtle")
    old = next(x for x in g.all_nodes() if isinstance(x, URIRef) and str(x).endswith("/einheit/dzwei"))
    new = URIRef("https://example.org/zweit/d")
    for t in list(g):
        if old in t:
            g.remove(t)
            g.add(tuple(new if x == old else x for x in t))  # type: ignore[arg-type]
    ttl = g.serialize(format="turtle").encode()
    doc = parse_document("d.ttl", ttl)
    assert sorted(u.id for u in doc.iter_units()) == ["d", "d", "h"]  # wirklich doppelt
    uuid = client.post("/api/documents", files={"files": ("d.ttl", ttl, "text/turtle")}).json()["created"][0]["uuid"]
    for pseudo in ("0", "1"):
        r = client.get(f"/api/documents/{uuid}/export", params={"format": "ttl", "pseudo": pseudo})
        assert r.status_code == 200, r.text
        assert sorted(n for _, n in _tree(parse_document("x.ttl", r.content))) == ["D-erst", "D-zweit", "Haupt"]


def test_viele_wiederholungen_linear() -> None:
    """Viele Wiederholungen derselben ID duerfen nicht quadratisch werden (jeder mit Upload-Recht)."""
    import time

    from app.writer import _ttl_subjects

    root = Unit(id="r", name="r", children=[Unit(id="x", name=str(i)) for i in range(20000)])
    t = time.perf_counter()
    subjects = _ttl_subjects(OrgDocument(organisations=[root]), "b/")
    assert time.perf_counter() - t < 2.0
    assert len(set(subjects.values())) == 20001
