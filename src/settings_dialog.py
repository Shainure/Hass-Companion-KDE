"""Settings window: Home Assistant connection and entity shortcuts."""

from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import ha_client


class _LoadSignals(QObject):

    loaded = Signal(object)
    failed = Signal(str)


class SettingsDialog(QDialog):

    def __init__(self, config, on_save, parent=None):

        super().__init__(parent)

        self.setWindowTitle("HASS Companion Settings")
        self.setWindowIcon(QApplication.windowIcon())

        self._config = config
        self._on_save = on_save

        # One row per entity: (entity_id, name, key edit).
        self._rows = []

        self._executor = ThreadPoolExecutor(max_workers=1)
        self._signals = _LoadSignals(self)
        self._signals.loaded.connect(self._populate)
        self._signals.failed.connect(self._show_error)

        self.url_edit = QLineEdit(config["ha_url"])

        self.token_edit = QLineEdit(config["token"])
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)

        form = QFormLayout()
        form.addRow("Home Assistant URL", self.url_edit)
        form.addRow("Long-lived access token", self.token_edit)

        self.load_button = QPushButton("Load entities")
        self.load_button.clicked.connect(self._load_entities)

        self.status = QLabel(
            "Load entities to choose shortcuts for them."
        )
        self.status.setWordWrap(True)

        top_row = QHBoxLayout()
        top_row.addWidget(self.status, 1)
        top_row.addWidget(self.load_button)

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter by name or entity")
        self.filter_edit.textChanged.connect(self._apply_filter)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(
            ["Entity", "Shortcut"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(top_row)
        layout.addWidget(self.filter_edit)
        layout.addWidget(self.table, 1)
        layout.addWidget(buttons)

        self.resize(680, 520)

    # --------------------------------------------------------
    # Loading entities (in a worker thread, off the UI thread)
    # --------------------------------------------------------

    def _load_entities(self):

        url = self.url_edit.text().strip()
        token = self.token_edit.text().strip()

        if not url or not token:

            self.status.setText("Enter the URL and a token first.")
            return

        self.load_button.setEnabled(False)
        self.status.setText("Loading entities…")

        def work():

            try:

                entities = ha_client.list_entities(url, token)

            except ha_client.HAError as exc:

                self._signals.failed.emit(str(exc))
                return

            self._signals.loaded.emit(entities)

        self._executor.submit(work)

    def _populate(self, entities):

        self.load_button.setEnabled(True)

        shortcuts = self._config["shortcuts"]

        self.table.setRowCount(len(entities))
        self._rows = []

        for row, (entity_id, name) in enumerate(entities):

            name_item = QTableWidgetItem(
                f"{name}   ({entity_id})"
            )
            name_item.setToolTip(entity_id)
            name_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
            )

            self.table.setItem(row, 0, name_item)

            key_edit = QKeySequenceEdit()

            existing = shortcuts.get(entity_id, {}).get("keys", "")

            if existing:
                key_edit.setKeySequence(
                    QKeySequence(existing)
                )

            self.table.setCellWidget(row, 1, key_edit)

            self._rows.append((entity_id, name, key_edit))

        self._apply_filter(self.filter_edit.text())

        self.status.setText(
            f"{len(entities)} entities loaded. "
            "Press a key combo to set it, Backspace to clear it."
        )

    def _apply_filter(self, text):

        needle = text.strip().lower()

        for row, (entity_id, name, _key_edit) in enumerate(self._rows):

            visible = (
                not needle
                or needle in name.lower()
                or needle in entity_id.lower()
            )

            self.table.setRowHidden(row, not visible)

    def _show_error(self, message):

        self.load_button.setEnabled(True)
        self.status.setText(f"Could not load entities: {message}")

    # --------------------------------------------------------
    # Saving
    # --------------------------------------------------------

    def _save(self):

        shortcuts = self._config["shortcuts"]

        for entity_id, name, key_edit in self._rows:

            keys = key_edit.keySequence().toString(
                QKeySequence.SequenceFormat.PortableText
            )

            if keys:

                shortcuts[entity_id] = {
                    "keys": keys,
                    "name": name,
                }

            else:

                shortcuts.pop(entity_id, None)

        self._config["ha_url"] = self.url_edit.text().strip()
        self._config["token"] = self.token_edit.text().strip()

        self._on_save(self._config)

        self.accept()

    def closeEvent(self, event):

        self._executor.shutdown(wait=False, cancel_futures=True)

        super().closeEvent(event)
