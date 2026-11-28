#!/bin/sh
# fox_orgtool Entrypoint: legt Rechte ab, bevor die Anwendung startet.
#
# Startet der Container als root (Standard), werden
#   1. Bestandsdaten im Daten-Volume einmalig an den App-Benutzer uebergeben,
#   2. alle Capabilities aus dem Bounding-Set entfernt,
#   3. der Prozess als unprivilegierter Benutzer (UID/GID 10002) gestartet.
# Laeuft der Container bereits als Nicht-root (z. B. `user:` in Compose/Runtipi), wird direkt gestartet.
set -eu

umask 077  # neue Dateien im Daten-Volume nur fuer den App-Benutzer

APP_UID="${APP_UID:-10002}"
APP_GID="${APP_GID:-10002}"
DATA_DIR="${ORGT_DATA_DIR:-/data}"

if [ "$(id -u)" != "0" ]; then
    exec python -m app "$@"
fi

mkdir -p "$DATA_DIR"
probe_out="$(find "$DATA_DIR" \( ! -user "$APP_UID" -o ! -group "$APP_GID" \) -print -quit 2>/tmp/fox_orgtool_find.err)" || {
    echo "[fox_orgtool] WARN: Rechtepruefung in $DATA_DIR fehlgeschlagen ($(cat /tmp/fox_orgtool_find.err 2>/dev/null)) - chown wird uebersprungen" >&2
    probe_out=""
}
if [ -n "$probe_out" ]; then
    echo "[fox_orgtool] Uebernehme Dateien in $DATA_DIR fuer UID $APP_UID (einmalig nach Upgrade)"
    chown -R "$APP_UID:$APP_GID" "$DATA_DIR"
fi

export HOME=/tmp
exec setpriv --reuid="$APP_UID" --regid="$APP_GID" --clear-groups \
    --bounding-set=-all --inh-caps=-all --no-new-privs \
    python -m app "$@"
