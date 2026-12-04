"""Branding-Profile (W25, D-69): Farben, Schriften, Name und Logo der Oberflaeche.

Ein Profil ist eine JSON-Datei im Daten-Volume (``{data_dir}/branding/profile.json``), nie im
Repo: Hausfarben, Logos und lizenzpflichtige Schriften gehoeren dem jeweiligen Haus. Jede
Farbe hat eine Rolle; beim Speichern wird jede Rolle gegen ihren Hintergrund geprueft
(WCAG 2.1 AA: Text 4,5:1, Linien und Fokus 3:1). Ein Profil, das eine Regel verfehlt, wird
nicht gespeichert.

Die CSS-Ausgabe entsteht nur aus geprueften Hex-Werten und festen Schriftnamen, nie aus
freiem Text des Profils (kein CSS- oder HTML-Einschleusen ueber das Profil).
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# Rollen je Modus. Reihenfolge = Reihenfolge in Pruefliste und Vorlage.
ROLES: tuple[str, ...] = (
    "bg",  # Arbeitsflaeche
    "surface",  # Flaechen: Kopfzeile, Panels, Karten
    "side",  # Seitenleiste
    "fg",  # Text
    "mut",  # gedaempfter Text
    "line",  # feine Raender (dekorativ)
    "hover",  # Hover-Flaeche
    "accent",  # Auswahl, Links, Hauptorganisation
    "accent_fg",  # Text auf Akzent
    "acc_soft",  # weiche Akzentflaeche (gewaehlter Eintrag)
    "primary",  # Hauptknopf
    "primary_fg",  # Text auf dem Hauptknopf
    "ok",
    "bad",  # Fehler, Warnung
    "warn_bg",
    "warn_fg",
    "edge",  # Linien in der Karte (Strukturgrafik)
    "focus",  # Tastatur-Fokus
)

ROLE_LABELS: dict[str, tuple[str, str]] = {
    "bg": ("Hintergrund", "Background"),
    "surface": ("Fläche", "Surface"),
    "side": ("Seitenleiste", "Sidebar"),
    "fg": ("Text", "Text"),
    "mut": ("Text gedämpft", "Muted text"),
    "line": ("Rand", "Border"),
    "hover": ("Hover", "Hover"),
    "accent": ("Akzent", "Accent"),
    "accent_fg": ("Text auf Akzent", "Text on accent"),
    "acc_soft": ("Akzent weich", "Soft accent"),
    "primary": ("Hauptknopf", "Primary button"),
    "primary_fg": ("Text auf Hauptknopf", "Text on primary button"),
    "ok": ("Erfolg", "Success"),
    "bad": ("Fehler", "Error"),
    "warn_bg": ("Hinweis-Fläche", "Notice background"),
    "warn_fg": ("Hinweis-Text", "Notice text"),
    "edge": ("Linien in der Karte", "Lines in the map"),
    "focus": ("Fokus", "Focus"),
}

# (Vordergrund, Hintergrund, Mindestkontrast). 4,5 = Text, 3,0 = Grafik/Fokus (WCAG 1.4.11)
CHECKS: tuple[tuple[str, str, float], ...] = (
    ("fg", "bg", 4.5),
    ("fg", "surface", 4.5),
    ("fg", "side", 4.5),
    ("fg", "hover", 4.5),
    ("fg", "acc_soft", 4.5),
    ("mut", "bg", 4.5),
    ("mut", "surface", 4.5),
    ("mut", "side", 4.5),
    ("accent", "bg", 4.5),
    ("accent", "surface", 4.5),
    ("accent", "side", 4.5),
    ("accent", "acc_soft", 4.5),
    ("accent_fg", "accent", 4.5),
    ("primary_fg", "primary", 4.5),
    ("ok", "surface", 4.5),
    ("bad", "surface", 4.5),
    ("bad", "bg", 4.5),
    ("warn_fg", "warn_bg", 4.5),
    ("edge", "bg", 3.0),
    ("edge", "surface", 3.0),
    ("focus", "bg", 3.0),
    ("focus", "surface", 3.0),
    ("focus", "side", 3.0),
)

# Schriften, die das Image mitbringt (lokal, SIL OFL). Fremde Schriften laedt die App nie.
FONTS: dict[str, str] = {
    "inter": '"Inter", system-ui, -apple-system, "Segoe UI", sans-serif',
    "open-sans": '"Open Sans", system-ui, -apple-system, "Segoe UI", sans-serif',
    "system": 'system-ui, -apple-system, "Segoe UI", sans-serif',
}
BUTTON_SHAPES = {"rounded": "10px", "pill": "999px"}
MAX_PALETTE = 10
MAX_NAME = 60
MAX_PROFILE_BYTES = 64 * 1024
MAX_LOGO_BYTES = 512 * 1024
LOGO_TYPES = {"svg": "image/svg+xml", "png": "image/png"}

# Standard = die Grundwerte aus app/static/styles.css (D-62) und app/svg.py (D-63).
# Test test_standard_entspricht_styles_css haelt beides deckungsgleich.
STANDARD: dict[str, Any] = {
    "format": "fox_orgtool-branding",
    "version": 1,
    "name": "Standard",
    "app_name": "fox_orgtool",
    "fonts": {"body": "inter", "head": "inter"},
    "button_shape": "rounded",
    "light": {
        "bg": "#f4f6f8",
        "surface": "#ffffff",
        "side": "#fbfbfc",
        "fg": "#14181f",
        "mut": "#5b6472",
        "line": "#e3e6eb",
        "hover": "#eef1f4",
        "accent": "#1f5fd1",
        "accent_fg": "#ffffff",
        "acc_soft": "#e8f0fd",
        "primary": "#1f5fd1",
        "primary_fg": "#ffffff",
        "ok": "#1a7f37",
        "bad": "#b42318",
        "warn_bg": "#fdf1dc",
        "warn_fg": "#8a4a06",
        "edge": "#848e9c",
        "focus": "#1f5fd1",
    },
    "dark": {
        "bg": "#0e1116",
        "surface": "#161a21",
        "side": "#11151b",
        "fg": "#e6e9ee",
        "mut": "#9aa3b2",
        "line": "#262c36",
        "hover": "#1d222b",
        "accent": "#8db4ff",
        "accent_fg": "#0b1220",
        "acc_soft": "#1b2740",
        "primary": "#8db4ff",
        "primary_fg": "#0b1220",
        "ok": "#3fb950",
        "bad": "#f85149",
        "warn_bg": "#3a2a10",
        "warn_fg": "#f5b451",
        "edge": "#5d6778",
        "focus": "#8db4ff",
    },
    "palette": {"light": [], "dark": []},  # leer = Standardpalette der Farbschemata
}


class BrandingError(ValueError):
    """Profil ungueltig; ``errors`` sind deutsche Meldungen fuer die Oberflaeche."""

    def __init__(self, errors: list[str], checks: list[dict[str, Any]] | None = None) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors
        self.checks = checks or []


def _lum(h: str) -> float:
    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    """Kontrastverhaeltnis nach WCAG 2.1 (1..21)."""
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _fmt(ratio: float) -> str:
    # abrunden, damit 4,49 nie als 4,5 erscheint
    return f"{int(ratio * 100) / 100:.2f}".replace(".", ",")


def run_checks(profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Alle Kontrastregeln fuer hell und dunkel, inkl. Palette gegen den Text."""
    out: list[dict[str, Any]] = []
    for mode in ("light", "dark"):
        roles = profile[mode]
        for fg, bg, need in CHECKS:
            r = contrast(roles[fg], roles[bg])
            out.append({"mode": mode, "fg": fg, "bg": bg, "need": need, "ratio": round(r, 2), "ok": r >= need})
        for i, col in enumerate(profile.get("palette", {}).get(mode, [])):
            r = contrast(roles["fg"], col)
            out.append(
                {"mode": mode, "fg": "fg", "bg": f"palette[{i}]", "need": 4.5, "ratio": round(r, 2), "ok": r >= 4.5}
            )
    return out


def _check_text(value: Any, field: str, errors: list[str], limit: int = MAX_NAME) -> str:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{field}: Text erwartet")
        return ""
    text = str(value).strip()
    if len(text) > limit:
        errors.append(f"{field}: höchstens {limit} Zeichen")
    if any(ord(ch) < 32 for ch in text):
        errors.append(f"{field}: Steuerzeichen sind nicht erlaubt")
    return text


def _check_meta(data: dict[str, Any], out: dict[str, Any], errors: list[str]) -> None:
    if data.get("format", STANDARD["format"]) != STANDARD["format"]:
        errors.append("format: erwartet 'fox_orgtool-branding'")
    if data.get("version", 1) != 1:
        errors.append("version: nur Version 1 wird unterstützt")
    unknown = sorted(set(data) - set(STANDARD))
    if unknown:
        errors.append("unbekannte Felder: " + ", ".join(unknown))
    out["name"] = _check_text(data.get("name"), "name", errors)
    out["app_name"] = _check_text(data.get("app_name", STANDARD["app_name"]), "app_name", errors, 40)


def _check_fonts(data: dict[str, Any], out: dict[str, Any], errors: list[str]) -> None:
    fonts = data.get("fonts", STANDARD["fonts"])
    if not isinstance(fonts, dict) or set(fonts) - {"body", "head"}:
        errors.append("fonts: erwartet {body, head}")
        fonts = STANDARD["fonts"]
    out["fonts"] = {}
    for key in ("body", "head"):
        val = fonts.get(key, STANDARD["fonts"][key])
        if val not in FONTS:
            errors.append(f"fonts.{key}: erlaubt sind {', '.join(FONTS)}")
            val = "inter"
        out["fonts"][key] = val
    shape = data.get("button_shape", STANDARD["button_shape"])
    if shape not in BUTTON_SHAPES:
        errors.append("button_shape: erlaubt sind rounded, pill")
        shape = "rounded"
    out["button_shape"] = shape


def _check_roles(data: dict[str, Any], out: dict[str, Any], errors: list[str]) -> None:
    for mode in ("light", "dark"):
        roles = data.get(mode)
        if not isinstance(roles, dict):
            errors.append(f"{mode}: Objekt mit Farbrollen erwartet")
            roles = {}
        extra = sorted(set(roles) - set(ROLES))
        if extra:
            errors.append(f"{mode}: unbekannte Rollen " + ", ".join(extra))
        out[mode] = {}
        for role in ROLES:
            val = roles.get(role)
            if not isinstance(val, str) or not HEX.match(val):
                errors.append(f"{mode}.{role}: Farbe als #rrggbb erwartet")
                val = STANDARD[mode][role]
            out[mode][role] = val.lower()


def _check_palette(data: dict[str, Any], out: dict[str, Any], errors: list[str]) -> None:
    palette = data.get("palette", {"light": [], "dark": []})
    out["palette"] = {"light": [], "dark": []}
    if not isinstance(palette, dict) or set(palette) - {"light", "dark"}:
        errors.append("palette: erwartet {light: [...], dark: [...]}")
        return
    for mode in ("light", "dark"):
        cols = palette.get(mode, [])
        if not isinstance(cols, list) or len(cols) > MAX_PALETTE:
            errors.append(f"palette.{mode}: Liste mit höchstens {MAX_PALETTE} Farben erwartet")
            continue
        for i, col in enumerate(cols):
            if not isinstance(col, str) or not HEX.match(col):
                errors.append(f"palette.{mode}[{i}]: Farbe als #rrggbb erwartet")
                continue
            out["palette"][mode].append(col.lower())


def validate(data: Any) -> dict[str, Any]:
    """Prueft ein Profil und gibt es normalisiert zurueck (Hex klein). Wirft BrandingError."""
    if not isinstance(data, dict):
        raise BrandingError(["Profil muss ein JSON-Objekt sein"])
    errors: list[str] = []
    out: dict[str, Any] = {"format": STANDARD["format"], "version": 1}
    _check_meta(data, out, errors)
    _check_fonts(data, out, errors)
    _check_roles(data, out, errors)
    _check_palette(data, out, errors)
    if errors:
        raise BrandingError(errors)
    checks = run_checks(out)
    failed = [c for c in checks if not c["ok"]]
    if failed:
        msgs = [
            f"{'hell' if c['mode'] == 'light' else 'dunkel'}: {c['fg']} auf {c['bg']} hat {_fmt(c['ratio'])}:1, "
            f"nötig sind {_fmt(c['need'])}:1"
            for c in failed
        ]
        raise BrandingError(msgs, checks)
    return out


# --- Speicher im Daten-Volume ------------------------------------------------------


def _dir(data_dir: str) -> Path:
    return Path(data_dir) / "branding"


def _atomic_write(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load(data_dir: str) -> dict[str, Any] | None:
    """Gespeichertes Profil oder None. Ein beschaedigtes Profil gilt als nicht vorhanden."""
    path = _dir(data_dir) / "profile.json"
    if not path.is_file():
        return None
    try:
        return validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def save(data_dir: str, profile: dict[str, Any]) -> None:
    raw = json.dumps(profile, ensure_ascii=False, indent=2).encode("utf-8")
    _atomic_write(_dir(data_dir) / "profile.json", raw)


def reset(data_dir: str) -> None:
    (_dir(data_dir) / "profile.json").unlink(missing_ok=True)


def logo_path(data_dir: str) -> tuple[Path, str] | None:
    for ext, ctype in LOGO_TYPES.items():
        p = _dir(data_dir) / f"logo.{ext}"
        if p.is_file():
            return p, ctype
    return None


def _looks_like_svg(raw: bytes) -> bool:
    head = raw[:2048].lstrip().lower()
    return head.startswith(b"<?xml") or head.startswith(b"<svg") or b"<svg" in head


def save_logo(data_dir: str, raw: bytes) -> str:
    """Speichert ein Logo (PNG oder SVG, nach Inhalt erkannt). Gibt den Typ zurueck."""
    if not raw:
        raise BrandingError(["Logo: Datei ist leer"])
    if len(raw) > MAX_LOGO_BYTES:
        raise BrandingError([f"Logo: höchstens {MAX_LOGO_BYTES // 1024} KB"])
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif _looks_like_svg(raw):
        ext = "svg"
    else:
        raise BrandingError(["Logo: nur PNG oder SVG"])
    remove_logo(data_dir)
    _atomic_write(_dir(data_dir) / f"logo.{ext}", raw)
    return ext


def remove_logo(data_dir: str) -> None:
    for ext in LOGO_TYPES:
        (_dir(data_dir) / f"logo.{ext}").unlink(missing_ok=True)


# --- CSS ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Css:
    light: str
    dark: str


_APP_VARS = {
    "bg": "--bg",
    "surface": "--surface",
    "side": "--side",
    "fg": "--fg",
    "mut": "--mut",
    "line": "--line",
    "hover": "--hover",
    "accent": "--accent",
    "accent_fg": "--accent-fg",
    "acc_soft": "--acc-soft",
    "primary": "--primary",
    "primary_fg": "--primary-fg",
    "ok": "--ok",
    "bad": "--bad",
    "warn_bg": "--warn-bg",
    "warn_fg": "--warn-fg",
    "focus": "--focus",
}


def _decls(pairs: dict[str, str]) -> str:
    return ";".join(f"{k}:{v}" for k, v in pairs.items())


def _app_vars(roles: dict[str, str]) -> str:
    pairs = {var: roles[role] for role, var in _APP_VARS.items()}
    # abgeleitete Werte, die das Profil nicht eigens fuehrt
    pairs["--card"] = roles["surface"]
    pairs["--line-strong"] = roles["edge"]
    pairs["--drop"] = roles["acc_soft"]
    pairs["--match"] = roles["ok"]
    return _decls(pairs)


def _map_vars(roles: dict[str, str], palette: list[str]) -> str:
    pairs = {
        "--ot-bg": roles["bg"],
        "--ot-fg": roles["fg"],
        "--ot-card": roles["surface"],
        "--ot-line": roles["line"],
        "--ot-mut": roles["mut"],
        "--ot-accent": roles["accent"],
        "--ot-on-acc": roles["accent_fg"],
        "--ot-chip": roles["hover"],
        "--ot-edge": roles["edge"],
        "--ot-ring": roles["acc_soft"],
        "--ot-match": roles["ok"],
    }
    for i in range(MAX_PALETTE if palette else 0):
        pairs[f"--sc{i}"] = palette[i % len(palette)]
    return _decls(pairs)


def map_css(profile: dict[str, Any]) -> str:
    """Variablen der SVG-Karte (Klasse .ot). Hoehere Spezifitaet als die Regeln im SVG selbst,
    damit das Profil in der Seite und im exportierten SVG gewinnt."""
    pal = profile.get("palette", {})
    light = _map_vars(profile["light"], pal.get("light", []))
    dark = _map_vars(profile["dark"], pal.get("dark", []))
    return (
        f":root .ot.ot,.ot.ot[data-theme=hell]{{{light}}}"
        f":root .ot.ot[data-theme=dunkel],svg.ot.ot[data-theme=dunkel]{{{dark}}}"
        f"@media (prefers-color-scheme: dark){{:root .ot.ot:not([data-theme=hell]){{{dark}}}}}"
    )


def app_css(profile: dict[str, Any] | None, with_map: bool = True) -> str:
    """Stylesheet /branding.css. Ohne Profil leer (Standard aus styles.css gilt)."""
    if profile is None:
        return "/* fox_orgtool: kein Branding-Profil, es gilt der Standard */\n"
    light = _app_vars(profile["light"])
    dark = _app_vars(profile["dark"])
    body = FONTS[profile["fonts"]["body"]]
    head = FONTS[profile["fonts"]["head"]]
    radius = BUTTON_SHAPES[profile["button_shape"]]
    parts = [
        "/* fox_orgtool: Branding-Profil (D-69) */",
        f":root{{{light};--btn-radius:{radius}}}",
        f'html[data-theme="dunkel"]{{{dark}}}',
        f'@media (prefers-color-scheme: dark){{html[data-theme="auto"]{{{dark}}}}}',
        f"body{{font-family:{body}}}",
        f"h1,h2,h3,.brand-name{{font-family:{head}}}",
    ]
    if with_map:
        parts.append(map_css(profile))
        parts.append(f":root .ot.ot{{font-family:{body}}}")
    return "\n".join(parts) + "\n"


def public_view(profile: dict[str, Any] | None) -> dict[str, Any]:
    """Antwort fuer GET /api/branding: aktives Profil (oder Standard) plus Pruefergebnis."""
    active = profile or validate(STANDARD)
    return {
        "active": profile is not None,
        "profile": active,
        "checks": run_checks(active),
        "roles": {r: {"de": ROLE_LABELS[r][0], "en": ROLE_LABELS[r][1]} for r in ROLES},
    }
