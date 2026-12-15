"""D-84: Geschaeftsverteilungsplan (GVPL) im Datenmodell.

Kai, 2026-12-14: Aufgaben je Einheit nach der Datenstruktur von KIRAS (BMUV), ohne dessen Code.
Aufgaben verweisen ueber die ID auf die Einheit, der Name steht nur an der Einheit. Texte sind fiktiv.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from app.editor import check_content
from app.parsers import GVPL_MAX_SUBTASKS, GVPL_MAX_TASKS, GVPL_MAX_TEXT, parse_document
from app.pseudonym import pseudonymize_document
from app.report import build_report
from app.writer import serialize

ROOT = Path(__file__).resolve().parent.parent
BEISPIEL = json.loads((ROOT / "examples/organigramm-beispiel.json").read_text(encoding="utf-8"))

TASKS = [
    {
        "id": "a-r1",
        "unit": "org-1-11-1",
        "description": "Grundsatzfragen der Beispielverwaltung",
        "subtasks": [{"id": "a-r1.1", "description": "Leitlinien"}, {"description": "Koordinierung"}],
    },
    {"unit": "org-1-12-1-1", "description": "Haushalt des Beispielbereichs"},
]


def _raw(tasks: list[dict[str, Any]] | None = None, **gvpl: Any) -> bytes:
    data = dict(BEISPIEL)
    data["gvpl"] = {"title": "GVPL Beispiel", "asOf": "2026-12-01", "tasks": TASKS if tasks is None else tasks, **gvpl}
    return json.dumps(data, ensure_ascii=False).encode()


def test_json_wird_gelesen_mit_ids_und_reihenfolge() -> None:
    doc = parse_document("x.json", _raw())
    assert doc.gvpl is not None
    assert (doc.gvpl.title, doc.gvpl.as_of) == ("GVPL Beispiel", "2026-12-01")
    first, second = doc.gvpl.tasks
    assert first.id == "a-r1" and first.unit == "org-1-11-1"
    assert [s.description for s in first.subtasks] == ["Leitlinien", "Koordinierung"]
    assert first.subtasks[1].id == "a-r1.2"  # fehlende Teilaufgaben-ID wird ergaenzt
    assert second.id and second.id != first.id  # fehlende Aufgaben-ID wird ergaenzt
    assert doc.gvpl_issues == []


def test_ohne_gvpl_bleibt_alles_wie_bisher() -> None:
    doc = parse_document("x.json", json.dumps(BEISPIEL).encode())
    assert doc.gvpl is None and doc.gvpl_issues == []
    assert "gvpl" not in json.loads(serialize(doc, "json"))


@pytest.mark.parametrize("fmt", ["json", "ttl"])
def test_rundlauf_verlustfrei(fmt: str) -> None:
    doc = parse_document("x.json", _raw())
    again = parse_document(f"y.{fmt}", serialize(doc, fmt))
    assert again.gvpl == doc.gvpl
    assert again.gvpl_issues == []


def test_umbenennen_der_einheit_aendert_den_gvpl_nicht() -> None:
    """Kern der Entscheidung: die Aufgabe verweist auf die ID, nicht auf den Namen."""
    doc = parse_document("x.json", _raw())
    unit = doc.find("org-1-11-1")
    assert unit is not None
    unit.name = "Referat R1 neu"
    again = parse_document("y.json", serialize(doc, "json"))
    assert again.gvpl == doc.gvpl
    assert again.find(again.gvpl.tasks[0].unit).name == "Referat R1 neu"  # type: ignore[union-attr]


@pytest.mark.parametrize("fmt", ["json", "ttl"])
def test_verwaiste_aufgabe_bleibt_erhalten_und_wird_gemeldet(fmt: str) -> None:
    doc = parse_document("x.json", _raw([{"id": "a-x", "unit": "gibt-es-nicht", "description": "Alte Aufgabe"}]))
    assert [t.unit for t in doc.gvpl.tasks] == ["gibt-es-nicht"]  # type: ignore[union-attr]
    assert any("verwaist" in i for i in doc.gvpl_issues)
    again = parse_document(f"y.{fmt}", serialize(doc, fmt))
    assert [(t.id, t.unit) for t in again.gvpl.tasks] == [("a-x", "gibt-es-nicht")]  # type: ignore[union-attr]
    kinds = {(f.kind, f.severity) for f in build_report(doc).findings}
    assert ("gvpl", "warnung") in kinds


def test_aufgabe_ohne_text_oder_einheit_faellt_weg() -> None:
    doc = parse_document(
        "x.json",
        _raw(
            [
                {"unit": "org-1-11-1", "description": "  "},
                {"description": "ohne Einheit"},
                {"unit": "org-1-11-1", "description": "bleibt"},
            ]
        ),
    )
    assert [t.description for t in doc.gvpl.tasks] == ["bleibt"]  # type: ignore[union-attr]
    assert len(doc.gvpl_issues) == 2


def test_doppelte_ids_werden_ersetzt_und_gemeldet() -> None:
    tasks = [
        {
            "id": "a",
            "unit": "org-1-11-1",
            "description": "eins",
            "subtasks": [{"id": "s", "description": "x"}, {"id": "s", "description": "y"}],
        },
        {"id": "a", "unit": "org-1-11-1", "description": "zwei"},
    ]
    doc = parse_document("x.json", _raw(tasks))
    ids = [t.id for t in doc.gvpl.tasks]  # type: ignore[union-attr]
    assert ids[0] == "a" and ids[1] != "a" and len(set(ids)) == 2
    assert len({s.id for s in doc.gvpl.tasks[0].subtasks}) == 2  # type: ignore[union-attr]
    assert sum("doppelt" in i for i in doc.gvpl_issues) == 2


def test_obergrenzen() -> None:
    many = [{"unit": "org-1-11-1", "description": f"Aufgabe {i}"} for i in range(GVPL_MAX_TASKS + 3)]
    doc = parse_document("x.json", _raw(many))
    assert len(doc.gvpl.tasks) == GVPL_MAX_TASKS  # type: ignore[union-attr]
    subs = [{"description": f"t{i}"} for i in range(GVPL_MAX_SUBTASKS + 1)]
    doc = parse_document(
        "x.json", _raw([{"unit": "org-1-11-1", "description": "x" * (GVPL_MAX_TEXT + 5), "subtasks": subs}])
    )
    task = doc.gvpl.tasks[0]  # type: ignore[union-attr]
    assert len(task.description) == GVPL_MAX_TEXT and len(task.subtasks) == GVPL_MAX_SUBTASKS
    assert len(doc.gvpl_issues) == 2


def test_gvpl_kein_objekt_wird_gemeldet_statt_abzubrechen() -> None:
    data = dict(BEISPIEL)
    data["gvpl"] = ["falsch"]
    doc = parse_document("x.json", json.dumps(data).encode())
    assert doc.gvpl is None and doc.gvpl_issues
    assert check_content("x.json", json.dumps(data).encode())["warnings"] == doc.gvpl_issues


def test_pseudonymisierung_ersetzt_namen_in_aufgabentexten() -> None:
    doc = parse_document("x.json", _raw([{"unit": "org-1-11-1", "description": "Ablage für Erika Muster"}]))
    out = pseudonymize_document(doc, {"Erika Muster": "Person 1"})
    assert "Erika Muster" not in out.gvpl.tasks[0].description  # type: ignore[union-attr]
    assert "Erika Muster" in doc.gvpl.tasks[0].description  # type: ignore[union-attr] - Original bleibt


def test_api_liefert_gvpl_mit_dem_dokument(client) -> None:
    r = client.post("/api/documents", files={"files": ("gvpl.json", _raw(), "application/json")})
    assert r.status_code in (200, 201), r.text
    uuid = r.json()["created"][0]["uuid"]
    data = client.get(f"/api/documents/{uuid}").json()
    assert [t["unit"] for t in data["gvpl"]["tasks"]] == ["org-1-11-1", "org-1-12-1-1"]


def test_ttl_rundlauf_behaelt_reihenfolge_ueber_zehn() -> None:
    """Advisor W39: numerisch, nicht lexikalisch sortieren (aufgabe-10 nicht vor aufgabe-2)."""
    subs = [{"description": f"Teil {k}"} for k in range(12)]
    tasks = [{"unit": "org-1-11-1", "description": f"Aufgabe {i}", "subtasks": subs} for i in range(13)]
    doc = parse_document("x.json", _raw(tasks))
    again = parse_document("y.ttl", serialize(doc, "ttl"))
    assert [t.description for t in again.gvpl.tasks] == [f"Aufgabe {i}" for i in range(13)]  # type: ignore[union-attr]
    assert [s.description for s in again.gvpl.tasks[0].subtasks] == [f"Teil {k}" for k in range(12)]  # type: ignore[union-attr]


def test_erzeugte_id_weicht_spaeter_vorhandener_id_aus() -> None:
    tasks = [
        {
            "unit": "org-1-11-1",
            "description": "ohne ID",
            "subtasks": [{"description": "x"}, {"id": "a-2.1", "description": "y"}],
        },
        {"id": "a-1", "unit": "org-1-11-1", "description": "mit ID"},
    ]
    doc = parse_document("x.json", _raw(tasks))
    first, second = doc.gvpl.tasks  # type: ignore[union-attr]
    assert (first.id, second.id) == ("a-2", "a-1")
    assert [s.id for s in first.subtasks] == ["a-2.2", "a-2.1"]
    assert doc.gvpl_issues == []


@pytest.mark.parametrize(
    ("gvpl", "teil"),
    [
        ({"tasks": "abc"}, "muss eine Liste sein"),
        ({"tasks": [1, "x", {"unit": "org-1-11-1", "description": "ok"}]}, "kein Objekt"),
        ({"tasks": [{"unit": "org-1-11-1", "description": "ok", "subtasks": "abc"}]}, "„subtasks“"),
        ({"tasks": [{"unit": "org-1-11-1", "description": "ok", "subtasks": [7]}]}, "kein Objekt"),
    ],
)
def test_fehlerhafte_eintraege_werden_gemeldet(gvpl: dict[str, Any], teil: str) -> None:
    data = dict(BEISPIEL)
    data["gvpl"] = gvpl
    doc = parse_document("x.json", json.dumps(data).encode())
    assert any(teil in i for i in doc.gvpl_issues), doc.gvpl_issues


def test_leerzeichen_um_ids_gleich_in_json_und_ttl() -> None:
    raw = [{"id": " a ", "unit": " org-1-11-1 ", "description": "x", "subtasks": [{"id": " s ", "description": "y"}]}]
    doc = parse_document("x.json", _raw(raw))
    assert (doc.gvpl.tasks[0].id, doc.gvpl.tasks[0].unit) == ("a", "org-1-11-1")  # type: ignore[union-attr]
    assert doc.gvpl.tasks[0].subtasks[0].id == "s"  # type: ignore[union-attr]
    assert doc.gvpl_issues == []
    assert parse_document("y.ttl", serialize(doc, "ttl")).gvpl == doc.gvpl


def test_aufgabe_ohne_text_nennt_wegfallende_teilaufgaben() -> None:
    """Advisor W41: die Meldung sagt, dass auch die Teilaufgaben wegfallen."""
    doc = parse_document(
        "x.json",
        _raw([{"unit": "org-1-11-1", "description": "", "subtasks": [{"description": "a"}, {"description": "b"}]}]),
    )
    assert any("2 Teilaufgaben" in i for i in doc.gvpl_issues), doc.gvpl_issues


def test_aufgabe_ohne_text_eine_teilaufgabe_singular() -> None:
    doc = parse_document(
        "x.json", _raw([{"unit": "org-1-11-1", "description": "", "subtasks": [{"description": "a"}]}])
    )
    assert any("mit 1 Teilaufgabe weg" in i for i in doc.gvpl_issues), doc.gvpl_issues


def _dauer(fn: Any) -> float:
    import time

    t = time.perf_counter()
    fn()
    return time.perf_counter() - t


def test_doppelte_einheiten_ids_linear() -> None:
    """Die Pruefung auf doppelte Einheiten-IDs darf nicht quadratisch werden (jeder Upload).
    40 000 Einheiten: quadratisch rund 12 s, linear unter 2 s; Schwelle mit Abstand fuer CI."""
    kids = [{"id": f"u{i}", "name": "x"} for i in range(40000)] + [{"id": "u0", "name": "dup"}]
    data = {
        "organisations": [{"id": "r", "isMainOrganisation": True, "name": "R", "departments": kids}],
        "gvpl": {"tasks": [{"unit": "u0", "description": "t"}]},
    }
    raw = json.dumps(data).encode()
    out: dict[str, Any] = {}
    assert _dauer(lambda: out.update(doc=parse_document("x.json", raw))) < 6.0
    assert any("nicht eindeutig" in i for i in out["doc"].gvpl_issues)


def test_id_vergabe_linear() -> None:
    """Advisor W45: fehlende IDs durften nicht bei jeder Aufgabe bzw. Teilaufgabe von vorn
    hochzaehlen (1000 x 200 Teilaufgaben ohne ID: vorher 3,1 s). Gezaehlt werden Nachschlaege
    statt Sekunden, damit der Test auf jedem Rechner gleich ausfaellt."""
    from app.parsers import _gvpl_unique

    class Zaehler(set[str]):
        hits = 0

        def __contains__(self, item: object) -> bool:
            Zaehler.hits += 1
            return super().__contains__(item)

    seen, taken, nxt = Zaehler(), Zaehler(), {}
    ids = [_gvpl_unique("", seen, taken, "a-", nxt)[0] for _ in range(2000)]
    assert ids[0] == "a-1" and ids[-1] == "a-2000" and len(set(ids)) == 2000
    assert Zaehler.hits < 3 * 2 * 2000  # linear; ohne Zaehler je Praefix rund 4 Millionen
    tasks = [{"unit": "org-1-11-1", "description": "x", "subtasks": [{"description": "s"}] * 200} for _ in range(50)]
    gv = parse_document("x.json", _raw(tasks)).gvpl
    assert gv is not None and gv.tasks[-1].id == "a-50" and gv.tasks[-1].subtasks[-1].id == "a-50.200"
