"""Sicherheitsfunktionen: HTTP-Security-Header und Login-Drosselung.

Bezug IT-Grundschutz: APP.3.1 (Webanwendungen) und ORP.4 (Identitaets- und Berechtigungsmanagement).
Die Werte sind bewusst konservativ gewaehlt und in docs/03-sicherheit.md dokumentiert.
"""

import threading
import time

# 'unsafe-inline' nur fuer Styles: die SVG-Boxen und Zoom-Transforms setzen Inline-Styles.
# Skripte sind strikt auf 'self' beschraenkt (kein Inline-JS, kein eval).
_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

STATIC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": _CSP,
}


class LoginThrottle:
    """Begrenzt fehlgeschlagene Logins pro Client-IP und pro (IP, Benutzer) im Speicher."""

    def __init__(self, max_per_user: int = 5, max_per_ip: int = 20, window: int = 900, lockout: int = 900):
        self.max_per_user = max_per_user
        self.max_per_ip = max_per_ip
        self.window = window
        self.lockout = lockout
        self._fails: dict[tuple[str, str], list[float]] = {}
        self._locked: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        cutoff = now - self.window
        for key in list(self._fails):
            kept = [t for t in self._fails[key] if t > cutoff]
            if kept:
                self._fails[key] = kept
            else:
                del self._fails[key]
        for key in [k for k, until in self._locked.items() if until <= now]:
            del self._locked[key]

    def is_locked(self, ip: str, username: str, now: float | None = None) -> bool:
        now = now or time.time()
        with self._lock:
            self._prune(now)
            return max(self._locked.get(("ip", ip), 0), self._locked.get((ip, username.lower()), 0)) > now

    def register_failure(self, ip: str, username: str, now: float | None = None) -> None:
        now = now or time.time()
        user_key = (ip, username.lower())
        ip_key = ("ip", ip)
        with self._lock:
            self._prune(now)
            for key, limit in ((user_key, self.max_per_user), (ip_key, self.max_per_ip)):
                attempts = self._fails.setdefault(key, [])
                attempts.append(now)
                if len(attempts) >= limit:
                    self._locked[key] = now + self.lockout
                    self._fails.pop(key, None)

    def register_success(self, ip: str, username: str) -> None:
        user_key = (ip, username.lower())
        with self._lock:
            self._fails.pop(user_key, None)
            self._locked.pop(user_key, None)
            self._locked.pop(("ip", ip), None)
