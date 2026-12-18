"""D-97: Organigramm und Bericht als Text exportieren, als Wiki-Text (MediaWiki/BlueSpice) und
als Markdown.

Kai, 2026-12-18: "Beides" (Organigramm und Bericht), Zielsystem BlueSpice (Wiki des Bundes,
MediaWiki-basiert). Geprueft wird mit echten Parsern: mwparserfromhell fuer Wiki-Text,
markdown-it fuer Markdown. Namen sind fiktiv.
"""

import json
from pathlib import Path
from typing import Any

import mwparserfromhell
import pytest
from markdown_it import MarkdownIt
from test_freigabe import _basic, _client_with_users

from app.parsers import parse_document
from app.textexport import TEXT_FORMATS, render_organigramm, render_report

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
# Text, der in Wiki und Markdown Formatierung, Links, Vorlagen oder HTML ausloesen wuerde
BOESE = "[[Hauptseite]] {{Vorlage}} '''fett''' <b>x</b> | ~~~~ __NOTOC__ *Stern* _u_ [L](http://example.org) # = -"


def _pos(role: str, person: str, **extra: str) -> dict[str, Any]:
    return {"positionType": role, "person": {"name": person} if person else {}, **extra}


def _raw(**over: Any) -> bytes:
    return json.dumps(_data(**over), ensure_ascii=False).encode()


def _doc(**over: Any) -> Any:
    return parse_document("o.json", _raw(**over))


def _data(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "document": {"title": "Ministerium für Beispiele", "version": "2026-12"},
        "organisations": [
            {
                "id": "min",
                "name": "Ministerium für Beispiele",
                "type": "Ministerium",
                "positions": [_pos("Minister", "Erika Muster")],
                "departments": [
                    {
                        "id": "z",
                        "name": "Zentralabteilung",
                        "altName": "Z",
                        "type": "Abteilung",
                        "contact": {"phone": "+49 30 0000-0", "email": "z@example.org"},
                        "positions": [_pos("Abteilungsleitung", "Max Beispiel", deputy="Eva Probe")],
                        "departments": [
                            {
                                "id": "z1",
                                "name": "Referat Personal",
                                "altName": "Z 1",
                                "type": "Referat",
                                "positions": [_pos("Referatsleitung", "", positionStatus="unbesetzt")],
                            },
                        ],
                    }
                ],
            }
        ],
        "relations": [{"type": "fachaufsicht", "from": "z", "to": "z1"}],
    }
    data.update(over)
    return data


def _md_html(text: str) -> str:
    return MarkdownIt("commonmark", {"html": True}).enable("table").render(text)


# --- Organigramm -----------------------------------------------------------------------------------


def test_formate() -> None:
    assert set(TEXT_FORMATS) == {"wiki", "md"}


def test_wiki_gliederung_als_verschachtelte_liste() -> None:
    text = render_organigramm(_doc(), "wiki", status="freigegeben")
    lines = text.splitlines()
    assert lines[0] == "= Ministerium für Beispiele ="
    assert "Version: 2026-12" in text and "Freigegeben" in text
    # Ebene 1 -> "*", Ebene 2 -> "**", Posten eine Stufe tiefer als ihre Einheit
    assert any(ln.startswith("* ") and "Ministerium für Beispiele" in ln for ln in lines)
    assert any(ln.startswith("** ") and "Zentralabteilung" in ln and "(Z)" in ln for ln in lines)
    assert any(
        ln.startswith("*** ") and "Abteilungsleitung: Max Beispiel" in ln and "Vertretung: Eva Probe" in ln
        for ln in lines
    )
    assert any(ln.startswith("*** ") and "Referat Personal" in ln for ln in lines)
    assert any(ln.startswith("**** ") and "Referatsleitung" in ln and "unbesetzt" in ln for ln in lines)
    assert "== Beziehungen ==" in text and "Fachaufsicht" in text
    wiki = mwparserfromhell.parse(text)
    assert not wiki.filter_templates() and not wiki.filter_wikilinks() and not wiki.filter_external_links()


def test_markdown_gliederung_rendert_als_liste() -> None:
    text = render_organigramm(_doc(), "md")
    assert text.startswith("# Ministerium für Beispiele\n")
    html = _md_html(text)
    assert html.count("<ul>") >= 3 and "Referat Personal" in html and "<h2>Gliederung</h2>" in html
    assert "Zentralabteilung" in html and "Fachaufsicht" in html


def test_kontakt_nur_auf_wunsch() -> None:
    for fmt in TEXT_FORMATS:
        assert "z@example.org" not in render_organigramm(_doc(), fmt)
        assert "z@example.org" in render_organigramm(_doc(), fmt, details=True)


def test_boeser_text_bleibt_text_im_wiki() -> None:
    """Namen und Rollen duerfen im Wiki keine Links, Vorlagen, Signaturen oder HTML erzeugen."""
    doc = _doc(organisations=[{"id": "x", "name": BOESE, "type": "Referat", "positions": [_pos(BOESE, BOESE)]}])
    text = render_organigramm(doc, "wiki")
    wiki = mwparserfromhell.parse(text)
    assert not wiki.filter_templates() and not wiki.filter_wikilinks() and not wiki.filter_external_links()
    html_tags = [str(t) for t in wiki.filter_tags(recursive=True) if not t.wiki_markup]
    assert not html_tags, html_tags
    # Fett nur um den Namen der Einheit, nicht aus dem Text heraus
    bold = [t for t in wiki.filter_tags(recursive=True) if t.wiki_markup == "'''"]
    assert len(bold) == 1
    assert "~~~~" not in text and "__NOTOC__" not in text and text.count("'''") == 2  # nur Fett um den Namen
    # Liste bleibt eine Liste: keine Zeile beginnt mit Text des Namens
    for ln in text.splitlines():
        assert not ln.startswith(("[", "{", "#", "=", "-", "|", "~")) or ln.startswith(
            ("= ", "== ", "{|", "|}", "|-", "| ", "! ")
        )


def test_boeser_text_bleibt_text_im_markdown() -> None:
    doc = _doc(organisations=[{"id": "x", "name": BOESE, "type": "Referat", "positions": [_pos(BOESE, BOESE)]}])
    html = _md_html(render_organigramm(doc, "md"))
    assert "<b>" not in html and "<a " not in html and "<em>" not in html and "<h1>" in html
    assert html.count("<strong>") == 1 and "&lt;b&gt;" in html and "[[Hauptseite]]" in html
    assert html.count("<li>") == 3 and "<table>" not in html  # Einheit, Posten, Beziehung; "|" macht keine Tabelle


def test_matrix_als_tabelle() -> None:
    raw = (EXAMPLES / "matrix-beispiel.json").read_bytes()
    doc = parse_document("m.json", raw)
    wiki = render_organigramm(doc, "wiki")
    assert '{| class="wikitable"' in wiki and "Datenplattform bereitstellen" in wiki and "Person 6" in wiki
    assert not [t for t in mwparserfromhell.parse(wiki).filter_tags(recursive=True) if not t.wiki_markup]
    html = _md_html(render_organigramm(doc, "md"))
    assert "<table>" in html and "Datenplattform bereitstellen" in html


def test_gvpl_als_abschnitt() -> None:
    doc = parse_document("g.json", (EXAMPLES / "gvpl-beispiel.json").read_bytes())
    assert doc.gvpl is not None and doc.gvpl.tasks
    first = doc.gvpl.tasks[0]
    unit = doc.find(first.unit)
    assert unit is not None
    for fmt in TEXT_FORMATS:
        text = render_organigramm(doc, fmt)
        assert "Geschäftsverteilungsplan" in text and unit.name in text
        assert first.description[:20].replace("|", "") in text.replace("\\", "")
        if first.subtasks:
            assert first.subtasks[0].description[:15] in text.replace("\\", "")


# --- Bericht ---------------------------------------------------------------------------------------


def test_bericht_mit_kennzahlen_und_befunden() -> None:
    doc = _doc()
    for fmt in TEXT_FORMATS:
        text = render_report(doc, fmt, status="entwurf")
        assert "Bericht" in text and "Kennzahlen" in text and "Einheiten gesamt" in text
        assert "Vakanzquote" in text and "Befunde" in text and "Entwurf" in text
    wiki = render_report(doc, "wiki")
    assert '{| class="wikitable"' in wiki
    assert "<table>" in _md_html(render_report(doc, "md"))


# --- API -------------------------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path: Path) -> Any:
    return _client_with_users(tmp_path, {"ed": ("editor-pass-1", "editor"), "viewer": ("viewer-pass-1", "view")})


def _upload(client: Any) -> str:
    r = client.post(
        "/api/documents", files={"files": ("o.json", _raw(), "application/json")}, headers=_basic("ed", "editor-pass-1")
    )
    return str(r.json()["created"][0]["uuid"])


def test_api_export_und_download_namen(client: Any) -> None:
    uuid = _upload(client)
    auth = _basic("viewer", "viewer-pass-1")
    for fmt, ext, media in (("wiki", ".wiki", "text/plain"), ("md", ".md", "text/markdown")):
        r = client.get(f"/api/documents/{uuid}/export?format={fmt}", headers=auth)
        assert r.status_code == 200 and r.headers["content-type"].startswith(media)
        assert "charset=utf-8" in r.headers["content-type"]
        assert ext in r.headers["content-disposition"] and r.text.strip()
        b = client.get(f"/api/documents/{uuid}/report/export?format={fmt}", headers=auth)
        assert b.status_code == 200 and b.headers["content-type"].startswith(media)
        assert "bericht" in b.headers["content-disposition"] and "Kennzahlen" in b.text
    assert client.get(f"/api/documents/{uuid}/report/export?format=pdf", headers=auth).status_code == 400
    assert client.get(f"/api/v1/documents/{uuid}/export?format=wiki", headers=auth).status_code == 200
    assert client.get(f"/api/v1/documents/{uuid}/report/export?format=md", headers=auth).status_code == 200


def test_api_pseudonymisiert_ohne_klarnamen(client: Any) -> None:
    uuid = _upload(client)
    auth = _basic("viewer", "viewer-pass-1")
    doc = client.get(f"/api/documents/{uuid}", headers=auth).json()
    names = {p["person_name"] for u in _iter(doc["organisations"]) for p in u["positions"] if p.get("person_name")}
    assert names
    for path in ("export", "report/export"):
        for fmt in TEXT_FORMATS:
            plain = client.get(f"/api/documents/{uuid}/{path}?format={fmt}&details=1", headers=auth).text
            pseudo = client.get(f"/api/documents/{uuid}/{path}?format={fmt}&details=1&pseudo=1", headers=auth)
            assert "pseudonymisiert" in pseudo.headers["content-disposition"]
            leaked = [n for n in names if n in pseudo.text]
            assert not leaked, (path, fmt, leaked)
            if path == "export":
                assert any(n in plain for n in names)


def _iter(units: list[dict[str, Any]]) -> Any:
    for u in units:
        yield u
        yield from _iter(u.get("children") or [])
