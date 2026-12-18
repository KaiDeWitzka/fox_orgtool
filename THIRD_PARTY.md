# Fremdkomponenten

fox_orgtool liefert das Frontend komplett selbst aus (Vanilla-JS, kein CDN, keine externen
Schrift- oder Symboldienste). Die Python-Abhängigkeiten stehen mit Version und Hash in
`uv.lock`; die vollständige Stückliste je Release liegt als SBOM (`sbom.cdx.json`,
`sbom.spdx.json`) am GitHub-Release und als Artefakt der CI.

## Python-Laufzeitabhängigkeiten

| Paket                        | Lizenz                               | Zweck                                                                  |
| ---------------------------- | ------------------------------------ | ---------------------------------------------------------------------- |
| fastapi                      | MIT                                  | Web-Framework / REST-API                                               |
| uvicorn                      | MIT (BSD für Teile)                  | ASGI-Server                                                            |
| pydantic / pydantic-settings | MIT                                  | Validierung / Konfiguration                                            |
| python-multipart             | Apache-2.0                           | Datei-Upload (multipart)                                               |
| rdflib                       | BSD-3-Clause                         | TTL/RDF-Parser                                                         |
| reportlab                    | BSD-style (ReportLab License)        | PDF-Export                                                             |
| PyJWT (mit cryptography)     | MIT (cryptography: Apache-2.0 / BSD) | Prüfung der ID-Token des Anmeldedienstes                               |
| signxml (mit lxml)           | Apache-2.0 (lxml: BSD-3-Clause)      | Prüfung der SAML-Signaturen                                            |
| ldap3 (mit pyasn1)           | LGPL-3.0 (pyasn1: BSD-2-Clause)      | Anmeldung am AD/LDAP; unverändert als eigenständige Bibliothek genutzt |

## Schriften (im Image)

| Komponente                  | Lizenz                    | Zweck                                                                                              |
| --------------------------- | ------------------------- | -------------------------------------------------------------------------------------------------- |
| Inter (Variable, latin)     | SIL Open Font License 1.1 | UI-Schrift, lokal unter `app/static/fonts/` (Lizenztext `Inter-OFL.txt`)                           |
| Open Sans (Variable, latin) | SIL Open Font License 1.1 | Zweitschrift für Branding-Profile, lokal unter `app/static/fonts/` (Lizenztext `OpenSans-OFL.txt`) |

## Dev-/Test-Abhängigkeiten (nicht im Image)

pytest (MIT), pytest-cov (MIT), ruff (MIT), mypy (MIT), pip-audit (Apache-2.0), httpx (BSD-3),
sowie Node-seitig eslint (MIT), jsdom (MIT), @eslint/js (MIT), globals (MIT) — nur für
`scripts/gate.sh` und `tests/ui_dom_check.mjs`.

## Datenformat

Das JSON/TTL-Schema ist kompatibel zum Export des Open-Source-Organigramm-Tools der
Technologiestiftung Berlin (W3C ORG Ontology + bundorgs-Vokabular). Die Beispieldateien in
`examples/` sind pseudonymisiert (Basis-URI `example.org`).
