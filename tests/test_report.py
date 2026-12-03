"""UC2 Konsistenz-Report: Unit-Tests mit Fixtures + TTL-Fehlende-Eltern + Beispiel-Datensatz."""

from pathlib import Path

from conftest import EXAMPLE_JSON, EXAMPLE_TTL, MINI_TTL

from app.parsers import parse_document
from app.report import build_report

BERICHT_JSON = Path(__file__).parent / "fixtures" / "bericht.json"


def _doc(path: Path):
    return parse_document(path.name, path.read_bytes())


def test_bericht_fixture_findings() -> None:
    rep = build_report(_doc(BERICHT_JSON))
    kinds = {f.kind for f in rep.findings}
    assert "referat_ohne_leitung" in kinds  # ref2
    assert "doppelte_leitung" in kinds  # abt (2x Abteilungsleitung)
    assert "nn_markierung" in kinds  # abt position-abt2 (N.N.)
    assert "einheit_ohne_posten" in kinds  # ref2
    by_unit = {f.unit_id: [x.kind for x in rep.findings if x.unit_id == f.unit_id] for f in rep.findings}
    assert "referat_ohne_leitung" in by_unit["ref2"]
    assert "doppelte_leitung" in by_unit["abt"]
    assert "nn_markierung" in by_unit["abt"]
    # ref1 ist sauber
    assert "ref1" not in by_unit
    # ref3: zwei Leitungsrollen -> doppelte_leitung, aber kein N.N.
    assert "doppelte_leitung" in by_unit["ref3"]
    assert "nn_markierung" not in by_unit.get("ref3", [])
    # Sortierung: Warnungen vor Hinweisen
    sevs = [f.severity for f in rep.findings]
    assert sevs == sorted(sevs, key=lambda s: {"warnung": 0, "hinweis": 1}[s])
    d = rep.as_dict()
    assert d["finding_count"] == len(rep.findings)
    assert d["unit_count"] == 5
    assert d["by_kind"]["doppelte_leitung"] == 2


def test_ttl_orphan_parent_als_fehlende_eltern() -> None:
    doc = _doc(MINI_TTL)
    orphan = doc.find("organisation-orphan")
    assert orphan is not None
    assert orphan.orphan_parent.endswith("organisation-gibts-nicht")
    rep = build_report(doc)
    fehl = [f for f in rep.findings if f.kind == "fehlende_eltern"]
    assert len(fehl) == 1
    assert fehl[0].unit_id == "organisation-orphan"
    assert fehl[0].severity == "warnung"
    # mini.ttl: dep1 hat Unbesetzt -> N.N.-Hinweis
    assert any(f.kind == "nn_markierung" and f.unit_id == "organisation-dep1" for f in rep.findings)


def test_example_report_counts() -> None:
    rep = build_report(_doc(EXAMPLE_JSON))
    d = rep.as_dict()
    assert d["unit_count"] == 84
    assert d["by_kind"].get("nn_markierung") == 2  # zwei N.N. im Beispiel
    assert d["by_kind"].get("doppelte_leitung", 0) >= 0
    # jede Finding hat Pflichtfelder
    for f in rep.findings:
        assert f.unit_id and f.unit_name and f.detail and f.severity in ("warnung", "hinweis")


def test_example_ttl_report() -> None:
    rep = build_report(_doc(EXAMPLE_TTL))
    assert rep.unit_count > 50


def test_befund_traegt_kuerzel_der_einheit() -> None:
    """Design D-63: der Bericht zeigt das Kuerzel als Chip; leer, wenn die Einheit keins hat."""
    from app.models import OrgDocument, Position, Unit
    from app.report import build_report

    doc = OrgDocument(
        title="t",
        organisations=[
            Unit(
                id="r",
                name="Haus",
                is_main=True,
                children=[
                    Unit(
                        id="a",
                        name="Referat Eins",
                        alt_name="R 1",
                        type="Referat",
                        positions=[Position(role="Sachbearbeitung")],
                    ),
                    Unit(id="b", name="Referat Zwei", type="Referat", positions=[Position(role="Sachbearbeitung")]),
                ],
            )
        ],
    )
    rows = {f["unit_id"]: f for f in build_report(doc).as_dict()["findings"] if f["kind"] == "referat_ohne_leitung"}  # type: ignore[index, union-attr]
    assert rows["a"]["unit_code"] == "R 1"
    assert rows["b"]["unit_code"] == ""
