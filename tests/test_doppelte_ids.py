"""Fix (Advisor W42): doppelte Einheiten-IDs duerfen nichts zum Haengen bringen.

Doppelte IDs sind erlaubt (der Bericht warnt, ``doppelte_id``). ``parent_map`` konnte dann einen
Zyklus enthalten (Kind mit der ID der Wurzel, oder zwei Zweige mit vertauschten IDs), und jede
Schleife, die damit nach oben laeuft, hing: Suche, Erreichbarkeit, KIRAS-Export. Namen sind fiktiv.
"""

import json
import threading
from collections.abc import Callable
from typing import Any

import pytest

from app.kiras import kiras_data
from app.models import Gvpl, OrgDocument, Task, Unit
from app.parsers import parse_document
from app.search import reachability, search_document


def _fertig(fn: Callable[[], Any], timeout: float = 5.0) -> Any:
    out: dict[str, Any] = {}

    def run() -> None:
        out["v"] = fn()

    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(timeout)
    assert not th.is_alive(), "haengt bei doppelten IDs"
    return out["v"]


def _kind_wie_wurzel() -> OrgDocument:
    k = Unit(id="k", name="K", type="Referat")
    d1 = Unit(id="d", name="D-erst", type="Abteilung", children=[k])
    d2 = Unit(id="d", name="D-zweit", type="Abteilung")
    h2 = Unit(id="h", name="Kind wie Wurzel", type="Referat")
    root = Unit(id="h", name="Haupt", type="Bundesministerium", is_main=True, children=[d1, d2, h2])
    tasks = [Task(id=x, unit=x, description=x) for x in ("k", "d", "h")]
    return OrgDocument(title="T", organisations=[root], gvpl=Gvpl(tasks=tasks))


def _vertauscht() -> OrgDocument:
    r1 = Unit(id="a", name="Wurzel A", is_main=True, children=[Unit(id="b", name="B unter A")])
    r2 = Unit(id="b", name="Wurzel B", children=[Unit(id="a", name="A unter B")])
    return OrgDocument(title="T", organisations=[r1, r2], gvpl=Gvpl(tasks=[Task(id="1", unit="a", description="x")]))


@pytest.mark.parametrize("make", [_kind_wie_wurzel, _vertauscht])
def test_parent_map_ohne_zyklus(make: Callable[[], OrgDocument]) -> None:
    parents = make().parent_map()
    for start in parents:
        seen = {start}
        cur = start
        while cur in parents:
            cur = parents[cur]
            assert cur not in seen, f"Zyklus ueber {cur}"
            seen.add(cur)


def test_parent_map_erste_fundstelle() -> None:
    assert _kind_wie_wurzel().parent_map() == {"d": "h", "k": "d"}


@pytest.mark.parametrize("make", [_kind_wie_wurzel, _vertauscht])
def test_suche_haengt_nicht(make: Callable[[], OrgDocument]) -> None:
    out = _fertig(lambda: search_document(make(), "a"))
    assert out["hit_count"] >= 1


def test_suche_pfad_je_fundstelle() -> None:
    hits = _fertig(lambda: search_document(_kind_wie_wurzel(), "D-"))["hits"]
    assert [(h["unit_name"], h["path"]) for h in hits] == [
        ("D-erst", ["Haupt", "D-erst"]),
        ("D-zweit", ["Haupt", "D-zweit"]),
    ]
    k = _fertig(lambda: search_document(_kind_wie_wurzel(), "Wurzel"))["hits"]
    assert [h["path"] for h in k] == [["Haupt", "Kind wie Wurzel"]]


@pytest.mark.parametrize(("make", "unit"), [(_kind_wie_wurzel, "k"), (_kind_wie_wurzel, "h"), (_vertauscht, "a")])
def test_erreichbarkeit_haengt_nicht(make: Callable[[], OrgDocument], unit: str) -> None:
    out = _fertig(lambda: reachability(make(), unit))
    assert out is not None and out["deputy_chain"]


@pytest.mark.parametrize("make", [_kind_wie_wurzel, _vertauscht])
def test_kiras_export_haengt_nicht(make: Callable[[], OrgDocument]) -> None:
    out = _fertig(lambda: kiras_data(make())[0])
    assert out["units"]


def test_api_suche_und_erreichbarkeit(client) -> None:
    data = {
        "organisations": [
            {
                "id": "h",
                "isMainOrganisation": True,
                "name": "Haupt",
                "departments": [{"id": "h", "name": "Kind"}],
            }
        ]
    }
    raw = json.dumps(data).encode()
    uuid = client.post("/api/documents", files={"files": ("d.json", raw, "application/json")}).json()["created"][0][
        "uuid"
    ]
    r = _fertig(lambda: client.get(f"/api/documents/{uuid}/search", params={"q": "Kind"}))
    assert r.status_code == 200 and r.json()["hits"][0]["path"] == ["Haupt", "Kind"]
    assert _fertig(lambda: client.get(f"/api/documents/{uuid}/reachability", params={"unit": "h"})).status_code == 200
    assert _fertig(lambda: parse_document("d.json", raw)).unit_count == 2


def test_erste_fundstelle_unter_verschiedenen_eltern() -> None:
    """Advisor W43: dieselbe ID unter verschiedenen Eltern -> Eltern der ersten Fundstelle."""
    root = Unit(
        id="r",
        name="R",
        is_main=True,
        children=[
            Unit(id="a", name="A", children=[Unit(id="x", name="X unter A")]),
            Unit(id="b", name="B", children=[Unit(id="x", name="X unter B")]),
        ],
    )
    assert OrgDocument(organisations=[root]).parent_map()["x"] == "a"


def test_wurzel_id_spaeter_ohne_eltern() -> None:
    """Advisor W43: eine Wurzel-ID bekommt keinen Eltern-Eintrag, auch wenn sie spaeter noch einmal
    in einer anderen Wurzel vorkommt; die Vertretungskette bleibt in der eigenen Organisation."""
    r = Unit(
        id="r",
        name="Wurzel R",
        is_main=True,
        children=[Unit(id="a", name="A", children=[Unit(id="r", name="R innen")])],
    )
    z = Unit(id="z", name="Wurzel Z", children=[Unit(id="r", name="R unter Z")])
    doc = OrgDocument(organisations=[r, z])
    assert "r" not in doc.parent_map()
    chain = _fertig(lambda: reachability(doc, "r"))["deputy_chain"]
    assert [c["unit_name"] for c in chain] == ["Wurzel R"]
