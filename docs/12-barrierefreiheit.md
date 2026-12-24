# Barrierefreiheit (BITV 2.0 / WCAG 2.1 AA)

Stand: 2026-12-24. Dieses Dokument fasst den rechtlichen Rahmen und den
Umsetzungsstand von fox_orgtool zusammen.

## 1. Rechtlicher Rahmen (online geprüft 2026-12-24)

- **BITV 2.0** (gültig seit 25.05.2019, zuletzt geändert 24.10.2023) gilt für
  öffentliche Stellen des Bundes und setzt die EU-Richtlinie 2016/2102 um.
  Nach § 3 Abs. 2 BITV 2.0 wird Konformität **vermutet**, wenn die harmonisierte
  Norm **EN 301 549** in der im Amtsblatt der EU genannten Fassung eingehalten wird.
- Derzeit genannte Fassung: **EN 301 549 V3.2.1** (Durchführungsbeschluss (EU)
  2021/1339) → für Webinhalte verbindlich: **WCAG 2.1, Stufe AA** (50 Kriterien
  A+AA; AAA freiwillig).
- **Ausblick:** EN 301 549 **V4.1.1** wurde am 02.09.2026 von ETSI/CEN/CENELEC
  veröffentlicht und verweist für Web auf **WCAG 2.2 AA**. Die Vermutungswirkung
  entsteht erst mit der Nennung im Amtsblatt der EU (erwartet Dezember 2026).
  WCAG 2.2 ist abwärtskompatibel: Wer WCAG 2.2 AA erfüllt, erfüllt auch WCAG 2.1 AA
  (Ausnahme: 4.1.1 Parsing entfällt in 2.2). Empfehlung: neue Features direkt
  gegen WCAG 2.2 AA entwickeln.
- BITV-Zusatzpflichten über die EN 301 549 hinaus: **Erklärung zur
  Barrierefreiheit** (§ 7 BITV, jährlich aktualisiert), **Feedback-Mechanismus**,
  Hinweis auf Schlichtungsstelle nach § 16 BGG, auf der Startseite Erklärungen in
  **Deutscher Gebärdensprache und Leichter Sprache** (§ 4 BITV).
- Überwachung: Überwachungsstelle des Bundes für Barrierefreiheit von
  Informationstechnik (bei der Bundesfachstelle Barrierefreiheit); für Landes-
  und Kommunalstellen gilt das jeweilige Landesrecht.

## 2. Umsetzungsstand in fox_orgtool

| Bereich                           | Stand                                                                                                                       | Nachweis                                                                                                   |
| --------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| Web-UI: Semantik, Tastatur, Fokus | ARIA-Attribute, `role`, `tabindex`, Tastaturbedienung fest eingebaut                                                        | `app/static/index.html` (94 ARIA-/Rolle-Attribute), 50 aria-bezogene Prüfungen in `tests/ui_dom_check.mjs` |
| Kontrast                          | WCAG 2.1 AA in beiden Themes (Text ≥ 4,5:1, Non-Text ≥ 3:1)                                                                 | `tests/test_colors.py` (D-27)                                                                              |
| Formulare/Status                  | Labels, `aria-live` für Statusmeldungen                                                                                     | UI-DOM-Check                                                                                               |
| Organigramm-Karte                 | echtes SVG-DOM mit tabindex/aria, serverseitig testbar                                                                      | UI-DOM-Check                                                                                               |
| PDF-Upload                        | hochgeladene PDFs werden barrierefrei remediiert (PDF/UA: Strukturbaum, Dokumenttitel, Sprache, Lesereihenfolge, Alt-Texte) | `tests/test_pdfa.py`, `tests/test_pdfua.py` (W14, D-50)                                                    |
| PDF-Export                        | Export-PDF mit PDF/UA-Metadaten                                                                                             | `tests/test_pdfua.py`                                                                                      |
| Handbuch/Doku                     | alle Bilder mit Alt-Text; Diagramm-SVG mit `role="img"` + title/desc                                                        | `tests/test_docs.py`                                                                                       |

## 3. Offene Punkte / nicht abgedeckt

- **Kein echter Screenreader-Lauf** in CI (Prüfung nur DOM-/ARIA-basiert);
  ein manueller BITV-Test (BIK-Prüfverbund) steht noch aus.
- **Erklärung zur Barrierefreiheit + Feedback-Mechanismus** (§ 7 BITV) ist in
  der App noch nicht hinterlegt – relevant, sobald fox_orgtool von einer
  öffentlichen Stelle produktiv betrieben wird.
- DGS / Leichte Sprache auf einer Einstiegsseite: nicht Teil der App.
- **WCAG 2.2 AA:** nach Amtsblatt-Referenzierung der EN 301 549 V4.1.1 umstellen;
  bis dahin WCAG 2.1 AA als Mindeststandard (dokumentiert in
  `docs/01-anforderungen.md`).

## 4. Betriebshinweis

fox_orgtool läuft typischerweise lokal/im eigenen Netz (Runtipi) und ist damit
nicht direkt BITV-pflichtig; sobald es öffentlich erreichbar ist, gelten die
Abschnitte 1–3.
