"""Optional error reporting to Sentry, off unless the owner opts in.

Nothing leaves the machine unless the owner sets SENTRY_DSN and
installs the optional ``sentry`` extra. Even then the only thing
sent is the already-sanitized text web_dispatch builds for the
local error log (method, redacted path, traceback with every
recorded worker and injured person's name redacted): the SDK is
initialized with no local variables, no request body, and no
default PII, events are captured as plain messages (never as
exceptions, so no stack frames or locals attach), and a
before-send hook strips anything else the SDK might add.
"""

import os
from typing import Any

_initialized = False


def _before_send(event: dict[str, Any], _hint: dict[str, Any]) -> dict[str, Any]:
    """Keep only the sanitized message; drop everything else."""
    message = event.get("message")
    if isinstance(message, dict):
        text = str(message.get("formatted") or message.get("message") or "")
    else:
        text = str(message or "")
    return {
        "event_id": event.get("event_id"),
        "timestamp": event.get("timestamp"),
        "platform": "python",
        "level": event.get("level", "error"),
        "logger": "siteward",
        "message": {"formatted": text},
    }


def init_error_reporting() -> bool:
    """Start Sentry if SENTRY_DSN is set and the extra is installed.

    Returns True when reporting is on. With no DSN the SDK is not
    even imported, so the default install sends nothing anywhere.
    """
    global _initialized
    if _initialized:
        return True
    dsn = os.environ.get("SENTRY_DSN", "").strip(" \t")
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        return False
    sentry_sdk.init(
        dsn=dsn,
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        before_send=_before_send,
        traces_sample_rate=0.0,
    )
    _initialized = True
    return True


def capture_sanitized(text: str) -> bool:
    """Send one sanitized error text, if reporting is on."""
    if not init_error_reporting():
        return False
    import sentry_sdk

    sentry_sdk.capture_message(text, level="error")
    return True
