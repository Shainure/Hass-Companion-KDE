"""Settings window: Home Assistant connection and entity shortcuts."""

import json
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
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


class _Signals(QObject):

    loaded = Signal(object)
    failed = Signal(str)


class SettingsDialog(QDialog):

    def __init__(self, config, on_save, parent=None):

        super().__init__(parent)

        self.setWindowTitle("HASS Companion Settings")
        self.setWindowIcon(QApplication.windowIcon())

        self._on_save = on_save

        # entity_id -> {"entity_id", "name", "domain"}
        self._entities = {}

        self._bindings = [dict(item) for item in config["bindings"]]

        self._executor = ThreadPoolExecutor(max_workers=1)
        self._signals = _Signals(self)
        self._signals.loaded.connect(self._on_loaded)
        self._signals.failed.connect(self._on_failed)

        # --- Home Assistant connection ---------------------------

        self.url_edit = QLineEdit(config["ha_url"])
        self.url_edit.setPlaceholderText(
            "https://your-home-assistant.example:8123"
        )

        self.token_edit = QLineEdit(config["token"])
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)

        self.reload_button = QPushButton("Reload entities")

        connection_form = QFormLayout()
        connection_form.addRow("Home Assistant URL", self.url_edit)
        connection_form.addRow("Long-lived access token", self.token_edit)

        connection_box = QGroupBox("Home Assistant")
        connection_layout = QVBoxLayout(connection_box)
        connection_layout.addLayout(connection_form)
        connection_layout.addWidget(
            self.reload_button,
            alignment=Qt.AlignmentFlag.AlignRight,
        )

        # --- Add a binding ---------------------------------------

        self.category_combo = QComboBox()
        self.entity_combo = QComboBox()
        self.action_combo = QComboBox()

        self.key_edit = QKeySequenceEdit()

        self.add_button = QPushButton("Add shortcut")

        add_form = QFormLayout()
        add_form.addRow("Category", self.category_combo)
        add_form.addRow("Entity", self.entity_combo)
        add_form.addRow("Action", self.action_combo)
        add_form.addRow("Shortcut", self.key_edit)

        add_box = QGroupBox("New shortcut")
        add_layout = QVBoxLayout(add_box)
        add_layout.addLayout(add_form)
        add_layout.addWidget(
            self.add_button,
            alignment=Qt.AlignmentFlag.AlignRight,
        )

        # --- Bindings table --------------------------------------

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Entity", "Action", "Shortcut"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )

        self.remove_button = QPushButton("Remove selected")

        bindings_box = QGroupBox("Shortcuts")
        bindings_layout = QVBoxLayout(bindings_box)
        bindings_layout.addWidget(self.table)
        bindings_layout.addWidget(
            self.remove_button,
            alignment=Qt.AlignmentFlag.AlignRight,
        )

        # --- Status and buttons ----------------------------------

        self.status = QLabel("")
        self.status.setWordWrap(True)

        self.save_button = QPushButton("Save")
        self.cancel_button = QPushButton("Cancel")

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)

        layout = QVBoxLayout(self)
        layout.addWidget(connection_box)
        layout.addWidget(add_box)
        layout.addWidget(bindings_box, 1)
        layout.addWidget(self.status)
        layout.addLayout(buttons)

        # --- Wiring ----------------------------------------------

        self.reload_button.clicked.connect(self._load_entities)
        self.category_combo.currentIndexChanged.connect(
            self._refresh_entities
        )
        self.add_button.clicked.connect(self._add_binding)
        self.remove_button.clicked.connect(self._remove_selected)
        self.save_button.clicked.connect(self._save)
        self.cancel_button.clicked.connect(self.reject)
        self.url_edit.textChanged.connect(self._update_dirty)
        self.token_edit.textChanged.connect(self._update_dirty)

        self._saved_state = self._state_json()

        self._render_table()
        self._update_dirty()

        # Load entities straight away when the connection is set up.
        if self.url_edit.text().strip() and self.token_edit.text().strip():
            self._load_entities()

        self.resize(720, 640)

    # --------------------------------------------------------
    # Dirty tracking: Save is enabled only when something changed
    # --------------------------------------------------------

    def _state(self):

        return {
            "ha_url": self.url_edit.text().strip(),
            "token": self.token_edit.text().strip(),
            "bindings": self._bindings,
        }

    def _state_json(self):

        return json.dumps(self._state(), sort_keys=True)

    def _update_dirty(self, *_args):

        self.save_button.setEnabled(
            self._state_json() != self._saved_state
        )

    # --------------------------------------------------------
    # Loading entities (worker thread, never the UI thread)
    # --------------------------------------------------------

    def _load_entities(self):

        url = self.url_edit.text().strip()
        token = self.token_edit.text().strip()

        if not url or not token:

            self.status.setText(
                "Enter the Home Assistant URL and a token to load entities."
            )
            return

        self.reload_button.setEnabled(False)
        self.status.setText("Loading entities…")

        def work():

            try:

                entities = ha_client.list_entities(url, token)

            except ha_client.HAError as exc:

                self._signals.failed.emit(str(exc))
                return

            self._signals.loaded.emit(entities)

        self._executor.submit(work)

    def _on_loaded(self, entities):

        self.reload_button.setEnabled(True)

        self._entities = {
            item["entity_id"]: item for item in entities
        }

        previous = self.category_combo.currentData()

        self.category_combo.blockSignals(True)
        self.category_combo.clear()

        for domain in ha_client.CATEGORIES:

            if any(item["domain"] == domain for item in entities):

                self.category_combo.addItem(
                    ha_client.CATEGORIES[domain],
                    domain,
                )

        index = self.category_combo.findData(previous)

        if index >= 0:
            self.category_combo.setCurrentIndex(index)

        self.category_combo.blockSignals(False)

        self._refresh_entities()

        self.status.setText(
            f"{len(entities)} entities loaded."
        )

    def _on_failed(self, message):

        self.reload_button.setEnabled(True)

        self.status.setText(
            f"Could not load entities: {message}"
        )

    # --------------------------------------------------------
    # Category -> entity and action lists
    # --------------------------------------------------------

    def _refresh_entities(self, *_args):

        domain = self.category_combo.currentData()

        self.entity_combo.clear()
        self.action_combo.clear()

        if domain is None:
            return

        matching = sorted(
            (
                item for item in self._entities.values()
                if item["domain"] == domain
            ),
            key=lambda item: item["name"].lower(),
        )

        for item in matching:

            self.entity_combo.addItem(
                item["name"],
                item["entity_id"],
            )

        for action, (_svc, _name, label) in ha_client.ACTIONS[domain].items():

            self.action_combo.addItem(label, action)

    # --------------------------------------------------------
    # Bindings
    # --------------------------------------------------------

    def _add_binding(self):

        entity_id = self.entity_combo.currentData()
        action = self.action_combo.currentData()
        keys = self.key_edit.keySequence().toString(
            QKeySequence.SequenceFormat.PortableText
        )

        if not entity_id or not action:

            self.status.setText("Choose a category, entity and action.")
            return

        if not keys:

            self.status.setText("Press a key combination first.")
            return

        for existing in self._bindings:

            if (
                existing["entity"] == entity_id
                and existing["action"] == action
            ):

                self.status.setText(
                    "This entity already has that action bound."
                )
                return

            if existing["keys"] == keys:

                self.status.setText(
                    f"{keys} is already used by {existing['name']}."
                )
                return

        self._bindings.append({
            "entity": entity_id,
            "action": action,
            "keys": keys,
            "name": self._entities[entity_id]["name"],
        })

        self.key_edit.clear()

        self._render_table()
        self._update_dirty()

        self.status.setText(
            "Added. Press Save to apply."
        )

    def _remove_selected(self):

        rows = sorted(
            {index.row() for index in self.table.selectedIndexes()},
            reverse=True,
        )

        for row in rows:

            del self._bindings[row]

        self._render_table()
        self._update_dirty()

    def _render_table(self):

        self.table.setRowCount(len(self._bindings))

        for row, binding in enumerate(self._bindings):

            domain = binding["entity"].split(".", 1)[0]

            action_text = (
                ha_client.action_label(domain, binding["action"])
                if binding["action"] in ha_client.ACTIONS.get(domain, {})
                else binding["action"]
            )

            entity_item = QTableWidgetItem(
                f"{binding['name']}   ({binding['entity']})"
            )

            self.table.setItem(row, 0, entity_item)
            self.table.setItem(row, 1, QTableWidgetItem(action_text))
            self.table.setItem(row, 2, QTableWidgetItem(binding["keys"]))

    # --------------------------------------------------------
    # Save keeps the dialog open; Cancel closes it
    # --------------------------------------------------------

    def _save(self):

        state = self._state()

        try:

            self._on_save(json.loads(json.dumps(state)))

        except Exception as exc:

            self.status.setText(f"Could not save: {exc}")
            return

        self._saved_state = self._state_json()

        self._update_dirty()

        self.status.setText("Saved.")

    def closeEvent(self, event):

        self._executor.shutdown(wait=False, cancel_futures=True)

        super().closeEvent(event)
