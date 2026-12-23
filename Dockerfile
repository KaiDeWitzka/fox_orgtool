# Zweistufiger Build auf uv-Basis: Build-Stage installiert die gepinnten Pakete aus uv.lock,
# Runtime-Stage uebernimmt nur das venv + den App-Code. Basis-Images per Digest gepinnt.
FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS build

COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /build
COPY pyproject.toml uv.lock ./
# --frozen: nur exakt die in uv.lock festgelegten Pakete (Version + Hash) werden installiert.
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS runtime

ARG VERSION=dev
LABEL org.opencontainers.image.title="fox_orgtool" \
      org.opencontainers.image.description="Internes Werkzeug: Organigramme aus JSON/TTL publizieren (SVG, PDF, Berichte, REST-API)" \
      org.opencontainers.image.source="https://github.com/KaiDeWitzka/fox_orgtool" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${VERSION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# pip des Basis-Images wird im selben Schritt entfernt (D-72): Die App laeuft aus dem venv, das uv
# ohne pip anlegt; pip bringt eigene Kopien von msgpack, urllib3 und setuptools mit (Trivy: HIGH).
# Das ensurepip-Buendel (enthaelt dieselben Kopien) faellt mit weg, wie in fox_netmap.
# Systempakete: kein apt-get upgrade (der Digest-Pin des Basis-Images waere wertlos,
# Aktualitaet kommt ueber Dependabot-Digest-Updates und den Trivy-Scan). Ausnahme: Pakete mit
# gefixtem CVE werden explizit genannt, damit apt die gefixte Version installiert
# (libzstd1: CVE-2026-124851 HIGH, Fix 1.5.7+dfsg-1+deb13u1; libssl3t64/openssl/openssl-provider-legacy:
# CVE-2026-107494 + CVE-2026-124709 HIGH, Fix 3.5.10-1~deb13u1, Basis-Image traegt noch 3.5.9;
# libc6/libc-bin: CVE-2026-136270 HIGH, Fix 2.41-12+deb13u6, Basis-Image traegt noch deb13u5;
# login.defs/passwd (shadow-utils): CVE-2026-150246 HIGH, Fix 1:4.17.5-0+deb13u1, Basis-Image traegt
# noch 1:4.17.4-2).
RUN apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 update \
    && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 install -y --no-install-recommends \
       libc6 \
       libc-bin \
       libzstd1 \
       libssl3t64 \
       openssl \
       openssl-provider-legacy \
       login.defs \
       passwd \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall -y --root-user-action=ignore pip \
    && rm -rf /usr/local/lib/python3*/ensurepip /usr/local/bin/pip /usr/local/bin/pip3* \
    && ! python -c "import pip" 2>/dev/null

# Unprivilegierter App-Benutzer (feste IDs, damit Bind-Mounts vorhersehbar sind)
RUN groupadd --system --gid 10002 orgtool \
    && useradd --system --uid 10002 --gid 10002 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin orgtool

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"

COPY --from=build /build/.venv /app/.venv
COPY app ./app
# Pseudonyme Beispiele (example.org) fuer "Beispiel ansehen" in der Oberflaeche
COPY examples/organigramm-beispiel.json examples/kommune-beispiel.json examples/unternehmen-beispiel.json examples/vhs-beispiel.json ./examples/
COPY docker/entrypoint.sh /usr/local/bin/fox-entrypoint
RUN chmod 0755 /usr/local/bin/fox-entrypoint \
    && mkdir -p /data && chown 10002:10002 /data

ENV ORGT_DATA_DIR=/data
VOLUME ["/data"]
EXPOSE 8477

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-m", "app", "health"]

# Startet als root nur, um Volume-Rechte zu korrigieren; der Entrypoint wechselt sofort auf UID 10002.
ENTRYPOINT ["fox-entrypoint"]
CMD ["web"]
