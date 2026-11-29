"""Global keyboard shortcuts through KDE's kglobalaccel service.

Shortcuts fire while any other application has focus. Keys are set
with `busctl`, because PySide6 cannot build the typed `ai` argument
that setShortcut needs. Presses arrive as the component's
globalShortcutPressed signal.
"""

import re
import subprocess

from PySide6.QtCore import QObject, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PySide6.QtGui import QKeySequence


KGA_SERVICE = "org.kde.kglobalaccel"
KGA_PATH = "/kglobalaccel"
KGA_INTERFACE = "org.kde.KGlobalAccel"

# KDE only treats a component as active when its name matches an
# installed .desktop file (see desktop_entry.py). Other names register
# and invoke fine, but their key presses are never delivered.
COMPONENT_NAME = "hass_companion.desktop"
COMPONENT_FRIENDLY = "HASS Companion"

COMPONENT_PATH = "/component/" + re.sub(
    r"[^A-Za-z0-9_]", "_", COMPONENT_NAME
)
COMPONENT_INTERFACE = "org.kde.kglobalaccel.Component"


class _PressReceiver(QObject):

    def __init__(self, on_pressed):

        super().__init__()

        self._on_pressed = on_pressed

    @Slot(str, str, "qlonglong")
    def onPressed(self, component, action, timestamp):

        print(
            f"Shortcut pressed: component={component} action={action}",
            flush=True,
        )

        if component == COMPONENT_NAME:
            self._on_pressed(action)


class GlobalShortcuts:

    def __init__(self, on_pressed):

        self._bus = QDBusConnection.sessionBus()

        self._kga = QDBusInterface(
            KGA_SERVICE,
            KGA_PATH,
            KGA_INTERFACE,
            self._bus,
        )

        # Must stay alive: the bus holds only a reference to it.
        self._receiver = _PressReceiver(on_pressed)

        self._connected = False

    def bind(self, action_id, friendly_name, keys):
        """Register an action and bind it to keys.

        `keys` is a portable string such as "Meta+Alt+F12". An empty
        string clears the binding.
        """

        reply = self._kga.call(
            "doRegister",
            [
                COMPONENT_NAME,
                action_id,
                COMPONENT_FRIENDLY,
                friendly_name,
            ],
        )

        if reply.type() == QDBusMessage.MessageType.ErrorMessage:

            raise RuntimeError(
                f"kglobalaccel doRegister: {reply.errorMessage()}"
            )

        self._set_keys(
            action_id,
            friendly_name,
            self._keys_to_ints(keys),
        )

        self._connect_once()

    def _keys_to_ints(self, keys):

        if not keys:
            return []

        sequence = QKeySequence(keys)

        if sequence.isEmpty():
            return []

        return [int(sequence[0].toCombined())]

    def _set_keys(self, action_id, friendly_name, key_ints):

        command = [
            "busctl",
            "--user",
            "call",
            KGA_SERVICE,
            KGA_PATH,
            KGA_INTERFACE,
            "setShortcut",
            "asaiu",
            "4",
            COMPONENT_NAME,
            action_id,
            COMPONENT_FRIENDLY,
            friendly_name,
            str(len(key_ints)),
            *[str(key) for key in key_ints],
            "0",
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:

            raise RuntimeError(
                "setShortcut failed: "
                f"{result.stderr.strip()}"
            )

    def _connect_once(self):

        if self._connected:
            return

        connected = self._bus.connect(
            KGA_SERVICE,
            COMPONENT_PATH,
            COMPONENT_INTERFACE,
            "globalShortcutPressed",
            self._receiver,
            "1onPressed(QString,QString,qlonglong)",
        )

        if not connected:

            raise RuntimeError(
                "could not subscribe to globalShortcutPressed"
            )

        self._connected = True
