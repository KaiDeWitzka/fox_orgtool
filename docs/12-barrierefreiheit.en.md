# Accessibility (BITV 2.0 / WCAG 2.1 AA)

Status: 2026-12-24. This document summarises the legal framework and the
implementation status of fox_orgtool.

## 1. Legal framework (checked online 2026-12-24)

- **BITV 2.0** (in force since 25 May 2019, last amended 24 Oct 2023) applies to
  federal public bodies and implements EU Directive 2016/2102. Under § 3 (2)
  BITV 2.0, conformity is **presumed** if the harmonised standard **EN 301 549**
  in the version cited in the Official Journal of the EU is met.
- Currently cited version: **EN 301 549 V3.2.1** (Implementing Decision (EU)
  2021/1339) → binding for web content: **WCAG 2.1, Level AA** (50 A+AA success
  criteria; AAA voluntary).
- **Outlook:** EN 301 549 **V4.1.1** was published on 2 Sep 2026 by
  ETSI/CEN/CENELEC and references **WCAG 2.2 AA** for web. The presumption of
  conformity only arises once it is cited in the Official Journal (expected
  December 2026). WCAG 2.2 is backwards compatible: meeting WCAG 2.2 AA also
  meets WCAG 2.1 AA (except 4.1.1 Parsing, removed in 2.2). Recommendation:
  develop new features against WCAG 2.2 AA right away.
- BITV obligations beyond EN 301 549: **accessibility statement** (§ 7 BITV,
  updated annually), **feedback mechanism**, reference to the conciliation body
  under § 16 BGG, and on the home page explanations in **German Sign Language and
  Easy Language** (§ 4 BITV).
- Monitoring: federal monitoring body for accessibility of information technology
  (at the Federal Competence Centre for Accessibility); state and municipal bodies
  are governed by state law.

## 2. Implementation status in fox_orgtool

| Area                               | Status                                                                                                                     | Evidence                                                                                              |
| ---------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Web UI: semantics, keyboard, focus | ARIA attributes, `role`, `tabindex`, keyboard operability built in                                                         | `app/static/index.html` (94 ARIA/role attributes), 50 aria-related checks in `tests/ui_dom_check.mjs` |
| Contrast                           | WCAG 2.1 AA in both themes (text ≥ 4.5:1, non-text ≥ 3:1)                                                                  | `tests/test_colors.py` (D-27)                                                                         |
| Forms/status                       | labels, `aria-live` for status messages                                                                                    | UI-DOM check                                                                                          |
| Org chart map                      | real SVG DOM with tabindex/aria, server-side testable                                                                      | UI-DOM check                                                                                          |
| PDF upload                         | uploaded PDFs are remediated to be accessible (PDF/UA: structure tree, document title, language, reading order, alt texts) | `tests/test_pdfa.py`, `tests/test_pdfua.py` (W14, D-50)                                               |
| PDF export                         | export PDF with PDF/UA metadata                                                                                            | `tests/test_pdfua.py`                                                                                 |
| Handbook/docs                      | all images with alt text; diagram SVG with `role="img"` + title/desc                                                       | `tests/test_docs.py`                                                                                  |

## 3. Open items / not covered

- **No real screen reader run** in CI (checks are DOM/ARIA based only); a manual
  BITV test (BIK test alliance) is still pending.
- **Accessibility statement + feedback mechanism** (§ 7 BITV) not yet built into
  the app – relevant as soon as fox_orgtool is operated productively by a public
  body.
- DGS / Easy Language on an entry page: not part of the app.
- **WCAG 2.2 AA:** switch once EN 301 549 V4.1.1 is cited in the Official Journal;
  until then WCAG 2.1 AA is the documented minimum (`docs/01-anforderungen.md`).

## 4. Operating note

fox_orgtool typically runs locally/on your own network (Runtipi) and is therefore
not directly subject to BITV; once it is publicly reachable, sections 1–3 apply.
