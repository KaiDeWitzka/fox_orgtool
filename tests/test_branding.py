"""Branding-Profile (W25, D-69): Pruefung, Speicher, CSS, API, Logo, Exporte."""

import base64
import copy
import json
import re
from pathlib import Path

import pytest
from conftest import EXAMPLE_JSON, make_client

from app import branding
from app.branding import STANDARD, BrandingError, app_css, contrast, map_css, validate
from app.layout import make_layout
from app.parsers import parse_document
from app.pdf import render_pdf
from app.svg import render_svg

REPO = Path(__file__).resolve().parents[1]
BEISPIEL = REPO / "examples" / "branding-beispiel.json"
STYLES = (REPO / "app" / "static" / "styles.css").read_text(encoding="utf-8")


def _beispiel() -> dict:
    return json.loads(BEISPIEL.read_text(encoding="utf-8"))


# --- Pruefung -----------------------------------------------------------------------


def test_standard_und_beispiel_bestehen_alle_regeln() -> None:
    assert validate(STANDARD)["name"] == "Standard"
    assert validate(_beispiel())["name"] == "Beispielhaus"


def test_kontrast_wie_wcag() -> None:
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0
    assert round(contrast("#1f5fd1", "#ffffff"), 2) == 5.81


def test_zu_schwacher_kontrast_wird_abgelehnt_mit_grund() -> None:
    p = _beispiel()
    p["light"]["mut"] = "#9aa0a6"  # zu hell fuer gedaempften Text
    with pytest.raises(BrandingError) as err:
        validate(p)
    assert any(m.startswith("hell: mut auf ") and "nötig sind 4,50:1" in m for m in err.value.errors)
    assert any(not c["ok"] and c["fg"] == "mut" for c in err.value.checks)


def test_4_49_gilt_nicht_als_4_5() -> None:
    """Grenzfall: die Meldung rundet ab, damit ein knapp verfehltes Paar nie wie bestanden aussieht."""
    assert branding._fmt(4.499) == "4,49"


def test_linien_brauchen_3_zu_1() -> None:
    p = _beispiel()
    p["light"]["edge"] = "#c9d1d9"
    with pytest.raises(BrandingError) as err:
        validate(p)
    assert any("edge auf bg" in m and "3,00:1" in m for m in err.value.errors)


def test_palette_gegen_textfarbe() -> None:
    p = _beispiel()
    p["palette"]["dark"] = ["#f0f0f0"]  # heller Chip unter hellem Text im Dunkelmodus
    with pytest.raises(BrandingError) as err:
        validate(p)
    assert any("palette[0]" in m for m in err.value.errors)


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        (lambda p: p["light"].__setitem__("fg", "red"), "light.fg: Farbe als #rrggbb"),
        (lambda p: p["light"].__setitem__("fg", "#12345"), "light.fg: Farbe als #rrggbb"),
        (lambda p: p["light"].__setitem__("fg", "#123456;}body{x"), "light.fg: Farbe als #rrggbb"),
        (lambda p: p.__setitem__("fonts", {"body": "url(http://x)", "head": "inter"}), "fonts.body: erlaubt"),
        (lambda p: p.__setitem__("button_shape", "kreis"), "button_shape"),
        (lambda p: p.__setitem__("evil", 1), "unbekannte Felder: evil"),
        (lambda p: p["dark"].__setitem__("extra", "#000000"), "dark: unbekannte Rollen extra"),
        (lambda p: p.__setitem__("name", "a\nb"), "name: Steuerzeichen"),
        (lambda p: p.__setitem__("name", "x" * 61), "name: höchstens 60"),
        (lambda p: p.__setitem__("format", "anderes"), "format:"),
        (lambda p: p["palette"].__setitem__("light", ["#ffffff"] * 11), "höchstens 10 Farben"),
    ],
)
def test_ungueltige_profile(change, fragment) -> None:
    p = _beispiel()
    change(p)
    with pytest.raises(BrandingError) as err:
        validate(p)
    assert any(fragment in m for m in err.value.errors), err.value.errors


def test_kein_objekt() -> None:
    with pytest.raises(BrandingError):
        validate([1, 2])


# --- CSS ------------------------------------------------------------------------


def test_css_nur_aus_geprueften_werten() -> None:
    p = validate(_beispiel())
    css = app_css(p)
    assert "--accent:#1d6b4a" in css and "--primary:#172019" in css and "--btn-radius:999px" in css
    assert '"Open Sans"' in css
    # keine Profiltexte im CSS (Name/App-Name koennten sonst Regeln einschleusen)
    assert "Beispielhaus" not in css
    for value in re.findall(r":(#[^;}\s]+)", css):
        assert re.fullmatch(r"#[0-9a-f]{6}", value), value


def test_css_ohne_profil_ist_leer() -> None:
    assert "{" not in app_css(None)


def test_karte_nur_mit_option() -> None:
    p = validate(_beispiel())
    assert "--ot-accent" in app_css(p, with_map=True)
    assert "--ot-accent" not in app_css(p, with_map=False)


def test_standard_entspricht_styles_css() -> None:
    """Der Standard im Code und die Grundwerte in styles.css duerfen nicht auseinanderlaufen."""
    root = re.search(r"^:root \{(.*?)^\}", STYLES, flags=re.S | re.M)
    dark = re.search(r'^html\[data-theme="dunkel"\] \{(.*?)^\}', STYLES, flags=re.S | re.M)
    assert root and dark
    for block, mode in ((root.group(1), "light"), (dark.group(1), "dark")):
        vals = dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-f]{6});", block))
        for role, var in branding._APP_VARS.items():
            assert vals[var[2:]] == STANDARD[mode][role], (mode, role)


def test_map_css_schlaegt_die_regeln_im_svg() -> None:
    """Die Regeln im SVG haben (0,2,0); das Profil braucht mehr, sonst gewinnt die Karte."""
    css = map_css(validate(_beispiel()))
    assert ":root .ot.ot," in css and ":root .ot.ot[data-theme=dunkel]" in css
    assert "--sc0:#e1efe8" in css and "--sc4:#e1efe8" in css  # Palette wiederholt sich


# --- API ------------------------------------------------------------------------


def test_api_ablauf(tmp_path) -> None:
    with make_client(tmp_path) as c:
        r = c.get("/api/branding").json()
        assert r["active"] is False and r["profile"]["name"] == "Standard" and r["logo"] is False
        assert r["brand_map"] is True and r["brand_export"] is False
        assert all(chk["ok"] for chk in r["checks"])
        assert c.get("/branding.css").text.startswith("/* fox_orgtool: kein Branding-Profil")

        bad = _beispiel()
        bad["light"]["fg"] = "#cccccc"
        chk = c.post("/api/branding/check", content=json.dumps(bad)).json()
        assert chk["ok"] is False and chk["errors"]
        resp = c.put("/api/branding", content=json.dumps(bad))
        assert resp.status_code == 422 and resp.json()["detail"]["errors"]
        assert c.get("/api/branding").json()["active"] is False  # nichts gespeichert

        assert c.post("/api/branding/check", content=json.dumps(_beispiel())).json()["ok"] is True
        r = c.put("/api/branding", content=json.dumps(_beispiel()))
        assert r.status_code == 200 and r.json()["active"] is True
        css = c.get("/branding.css")
        assert css.headers["content-type"].startswith("text/css") and "--accent:#1d6b4a" in css.text
        saved = tmp_path / "data" / "branding" / "profile.json"
        assert saved.is_file() and (saved.stat().st_mode & 0o777) == 0o600

        c.patch("/api/settings", json={"brand_map": False})
        assert "--ot-accent" not in c.get("/branding.css").text

        assert c.delete("/api/branding").json()["active"] is False
        assert not saved.exists()


def test_api_kaputtes_und_zu_grosses_json(tmp_path) -> None:
    with make_client(tmp_path) as c:
        r = c.put("/api/branding", content="{kein json")
        assert r.status_code == 422 and "kein gueltiges JSON" in r.json()["detail"]["errors"][0]
        assert c.put("/api/branding", content="x" * (64 * 1024 + 1)).status_code == 413


def test_beschaedigtes_profil_faellt_auf_standard(tmp_path) -> None:
    with make_client(tmp_path) as c:
        d = tmp_path / "data" / "branding"
        d.mkdir(parents=True)
        (d / "profile.json").write_text('{"name": "x", "light": {"fg": "#fff"}}', encoding="utf-8")
        assert c.get("/api/branding").json()["active"] is False
        assert "{" not in c.get("/branding.css").text


def _basic(user: str, pw: str) -> dict[str, str]:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def test_nur_admin_darf_aendern_css_und_logo_oeffentlich(tmp_path) -> None:
    from fastapi.testclient import TestClient

    from app.config import effective_settings
    from app.users import hash_password, save_users
    from app.web import create_app

    store = {}
    for name, (pw, role) in {"adm": ("pw-a", "admin"), "vie": ("pw-v", "view")}.items():
        salt, digest = hash_password(pw)
        store[name] = {"salt": salt, "hash": digest, "role": role}
    save_users(str(tmp_path / "data"), store)
    with TestClient(create_app(effective_settings(data_dir=str(tmp_path / "data"), auth_enabled=True))) as c:
        body = json.dumps(_beispiel())
        assert c.put("/api/branding", content=body, headers=_basic("vie", "pw-v")).status_code == 403
        assert c.post("/api/branding/check", content=body, headers=_basic("vie", "pw-v")).status_code == 403
        assert c.delete("/api/branding", headers=_basic("vie", "pw-v")).status_code == 403
        assert c.get("/api/branding", headers=_basic("vie", "pw-v")).status_code == 200
        assert c.get("/api/branding").status_code == 401  # Profil-API nur angemeldet
        assert c.put("/api/branding", content=body, headers=_basic("adm", "pw-a")).status_code == 200
        # Farben und Logo auch auf der Anmeldeseite (ohne Login)
        assert "--accent:#1d6b4a" in c.get("/branding.css").text
        assert c.get("/branding/logo").status_code == 404


SVG_LOGO = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><script>alert(1)</script></svg>'
PNG_LOGO = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_logo_hochladen_und_sicher_ausliefern(tmp_path) -> None:
    with make_client(tmp_path) as c:
        r = c.put("/api/branding/logo", files={"file": ("logo.svg", SVG_LOGO, "image/svg+xml")})
        assert r.status_code == 200 and r.json()["logo"] is True
        got = c.get("/branding/logo")
        assert got.status_code == 200 and got.headers["content-type"] == "image/svg+xml"
        # hochgeladenes SVG: auch direkt aufgerufen laeuft kein Skript
        assert "sandbox" in got.headers["content-security-policy"]
        assert got.headers["x-content-type-options"] == "nosniff"
        # PNG ersetzt SVG
        assert c.put("/api/branding/logo", files={"file": ("l.png", PNG_LOGO, "image/png")}).status_code == 200
        assert c.get("/branding/logo").headers["content-type"] == "image/png"
        assert not (tmp_path / "data" / "branding" / "logo.svg").exists()
        assert c.delete("/api/branding/logo").json()["logo"] is False
        assert c.get("/branding/logo").status_code == 404


@pytest.mark.parametrize(
    ("raw", "fragment"),
    [
        (b"GIF89a....", "nur PNG oder SVG"),
        (b"", "leer"),
        (b"\x89PNG\r\n\x1a\n" + b"0" * (512 * 1024), "höchstens 512 KB"),
    ],
)
def test_logo_abgelehnt(tmp_path, raw, fragment) -> None:
    with make_client(tmp_path) as c:
        r = c.put("/api/branding/logo", files={"file": ("x.bin", raw, "application/octet-stream")})
        assert r.status_code == 422 and any(fragment in e for e in r.json()["detail"]["errors"])


# --- Exporte --------------------------------------------------------------------


def _doc():
    return parse_document(EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes())


def test_svg_export_nur_auf_wunsch_im_profil(tmp_path) -> None:
    with make_client(tmp_path) as c:
        files = [("files", (EXAMPLE_JSON.name, EXAMPLE_JSON.read_bytes(), "application/json"))]
        uuid = c.post("/api/documents", files=files).json()["created"][0]["uuid"]
        assert "--ot-accent:#1d6b4a" not in c.get(f"/api/documents/{uuid}/svg?brand=1").text  # ohne Profil neutral
        c.put("/api/branding", content=json.dumps(_beispiel()))
        assert "--ot-accent:#1d6b4a" not in c.get(f"/api/documents/{uuid}/svg").text
        branded = c.get(f"/api/documents/{uuid}/svg?brand=1").text
        assert "--ot-accent:#1d6b4a" in branded and branded.count("<style>") == 1
        pdf = c.get(f"/api/documents/{uuid}/pdf?brand=1")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def _rgb(hexcol: str) -> bytes:
    """reportlab schreibt Fuellfarben als 'r g b rg' mit Dezimalwerten."""

    def num(v: float) -> str:
        s = f"{v:.6g}"
        return s[1:] if s.startswith("0.") else s  # reportlab: ".113725" statt "0.113725"

    r, g, b = (int(hexcol[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return f"{num(r)} {num(g)} {num(b)} rg".encode()


def _content(pdf: bytes) -> bytes:
    from io import BytesIO

    import pikepdf

    with pikepdf.open(BytesIO(pdf)) as p:
        return b"".join(page.Contents.read_bytes() for page in p.pages)


def test_pdf_hauptorganisation_in_akzentfarbe_nur_mit_profil() -> None:
    doc = _doc()
    p = validate(_beispiel())
    accent = _rgb(p["light"]["accent"])
    assert accent not in _content(render_pdf(doc))
    assert accent in _content(render_pdf(doc, brand=p))
    # nach dem Aufruf ist der Druck wieder neutral (kein Durchsickern in den naechsten Export)
    assert accent not in _content(render_pdf(doc))


def test_svg_render_ohne_brand_unveraendert() -> None:
    doc = _doc()
    lay = make_layout(doc, "tree")
    assert render_svg(doc, lay) == render_svg(doc, lay, brand_css="")


def test_profil_ist_kopie_sicher() -> None:
    """validate veraendert die Eingabe nicht (Import-Vorschau und Speichern nutzen dieselben Daten)."""
    p = _beispiel()
    before = copy.deepcopy(p)
    validate(p)
    assert p == before
