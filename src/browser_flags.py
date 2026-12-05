"""Extra Chromium flags for the panel's web engine.

The flags must be in the environment when the panel process starts, so
the tray process works them out and passes them in (see PanelProcess).
"""

DEFAULT_MEMORY_MB = 512

# Very low limits make the page spend its time cleaning up (high CPU use),
# so the setting does not go below this.
MIN_MEMORY_MB = 128
MAX_MEMORY_MB = 4096


def build(behaviour, environment_flags=""):
    """The value for QTWEBENGINE_CHROMIUM_FLAGS, or "" when there is none.

    Flags already set in the environment are kept. A --js-flags the user set
    there wins over the setting.
    """

    flags = (environment_flags or "").strip()

    if behaviour.get("limit_browser_memory", False) and "--js-flags" not in flags:

        try:
            megabytes = int(behaviour.get("browser_memory_mb", DEFAULT_MEMORY_MB))
        except (TypeError, ValueError):
            megabytes = DEFAULT_MEMORY_MB

        megabytes = max(MIN_MEMORY_MB, min(megabytes, MAX_MEMORY_MB))

        flags = f"{flags} --js-flags=--max-old-space-size={megabytes}".strip()

    return flags
