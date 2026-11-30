"""Optional debug log file for the app.

Nothing is written to disk unless the user turns on "Write a debug log
file" in Settings. The file is local only; nothing is sent anywhere.

install() mirrors stdout and stderr, so output reaches the file once it
is enabled. set_enabled() opens or closes the file. Both the tray process
and the panel process call it when the setting changes.

The file lives in ~/.cache/hass-companion/app.log.
"""

import os
import sys
from datetime import datetime
from pathlib import Path


LOG_DIR = (
    Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    / "hass-companion"
)

LOG_PATH = LOG_DIR / "app.log"

MAX_BYTES = 1024 * 1024

# Open file while logging is on, else None.
_handle = None


class _Tee:

    def __init__(self, stream):

        self._stream = stream

    def write(self, text):

        self._stream.write(text)

        if _handle is not None:
            _handle.write(text)

        return len(text)

    def flush(self):

        self._stream.flush()

        if _handle is not None:
            _handle.flush()


def install():
    """Wrap stdout and stderr. Writes nothing to disk by itself."""

    if not isinstance(sys.stdout, _Tee):
        sys.stdout = _Tee(sys.stdout)
        sys.stderr = _Tee(sys.stderr)


def set_enabled(enabled):
    """Start or stop writing to app.log. Safe to call repeatedly."""

    global _handle

    if enabled and _handle is None:

        LOG_DIR.mkdir(parents=True, exist_ok=True)

        if LOG_PATH.exists() and LOG_PATH.stat().st_size > MAX_BYTES:
            LOG_PATH.unlink()

        _handle = open(LOG_PATH, "a", buffering=1)

        print(
            f"--- started {datetime.now().isoformat(timespec='seconds')}",
            flush=True,
        )

    elif not enabled and _handle is not None:

        _handle.close()
        _handle = None
