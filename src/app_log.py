"""Mirror stdout and stderr to a log file, so the app can be debugged
when started from the application menu (no terminal).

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


class _Tee:

    def __init__(self, stream, handle):

        self._stream = stream
        self._handle = handle

    def write(self, text):

        self._stream.write(text)
        self._handle.write(text)

        return len(text)

    def flush(self):

        self._stream.flush()
        self._handle.flush()


def install():

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    if LOG_PATH.exists() and LOG_PATH.stat().st_size > MAX_BYTES:
        LOG_PATH.unlink()

    handle = open(LOG_PATH, "a", buffering=1)

    sys.stdout = _Tee(sys.stdout, handle)
    sys.stderr = _Tee(sys.stderr, handle)

    print(
        f"--- started {datetime.now().isoformat(timespec='seconds')}",
        flush=True,
    )
