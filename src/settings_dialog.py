"""Settings window: Home Assistant connection and entity shortcuts."""

import json
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QCompleter,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import ha_client
import kwin_hotkeys


def _icon(theme_name, fallback):
    """A theme icon, or the Qt standard icon when the theme lacks it."""

    icon = QIcon.fromTheme(theme_name)

    if icon.isNull():
        icon = QApplication.style().standardIcon(fallback)

    return icon


class _Signals(QObject):

    loaded = Signal(object)
    failed = Signal(str)
    tested = Signal(object)


class SettingsDialog(QDialog):

    def __init__(self, config, on_save, parent=None):

        super().__init__(parent)

        self.setWindowTitle("HASS Companion Settings")
        self.setWindowIcon(QApplication.windowIcon())

        self._on_save = on_save

        # entity_id -> {"entity_id", "name", "domain"}
        self._entities = {}

        self._bindings = [dict(item) for item in config["bindings"]]

        # Row of the binding being edited, or None when adding.
        self._editing_row = None

        self._clearing = False

        self._executor = ThreadPoolExecutor(max_workers=2)
        self._signals = _Signals(self)
        self._signals.loaded.connect(self._on_loaded)
        self._signals.failed.connect(self._on_failed)
        self._signals.tested.connect(self._on_tested)

        # --- Home Assistant connection ---------------------------

        self.url_edit = QLineEdit(config["ha_url"])
        self.url_edit.setPlaceholderText(
            "https://your-home-assistant.example:8123"
        )

        self.token_edit = QLineEdit(config["token"])
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)

        self.test_button = QPushButton()
        self.test_button.setIcon(
            _icon("network-connect", QStyle.StandardPixmap.SP_DialogApplyButton)
        )
        self.test_button.setToolTip(
            "Test connection: checks the URL, then the token"
        )

        self.reload_button = QPushButton()
        self.reload_button.setIcon(
            _icon("view-refresh", QStyle.StandardPixmap.SP_BrowserReload)
        )
        self.reload_button.setToolTip("Reload entities")

        connection_box = QGroupBox("Home Assistant")
        connection_grid = QGridLayout(connection_box)
        connection_grid.addWidget(QLabel("URL"), 0, 0)
        connection_grid.addWidget(self.url_edit, 0, 1)
        connection_grid.addWidget(self.test_button, 0, 2)
        connection_grid.addWidget(QLabel("Access token"), 1, 0)
        connection_grid.addWidget(self.token_edit, 1, 1)
        connection_grid.addWidget(self.reload_button, 1, 2)
        connection_grid.setColumnStretch(1, 1)

        # --- New shortcut: 2 x 2 grid of controls ---------------

        self.category_combo = QComboBox()
        self.entity_combo = QComboBox()
        self.action_combo = QComboBox()
        self.key_edit = QKeySequenceEdit()

        for combo in (self.category_combo, self.entity_combo, self.action_combo):
            combo.setMinimumWidth(280)
            combo.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )

        self.key_edit.setMinimumWidth(280)

        # Typing filters the entity list (matches name or entity id).
        self.entity_combo.setEditable(True)
        self.entity_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.entity_combo.lineEdit().setPlaceholderText(
            "Type to filter entities"
        )
        completer = self.entity_combo.completer()
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setCompletionMode(
            QCompleter.CompletionMode.PopupCompletion
        )

        self.add_button = QPushButton("Add shortcut")
        self.cancel_edit_button = QPushButton("Cancel edit")
        self.cancel_edit_button.setVisible(False)

        add_grid = QGridLayout()
        add_grid.addWidget(QLabel("Category"), 0, 0)
        add_grid.addWidget(self.category_combo, 0, 1)
        add_grid.addWidget(QLabel("Entity"), 0, 2)
        add_grid.addWidget(self.entity_combo, 0, 3)
        add_grid.addWidget(QLabel("Action"), 1, 0)
        add_grid.addWidget(self.action_combo, 1, 1)
        add_grid.addWidget(QLabel("Shortcut"), 1, 2)
        add_grid.addWidget(self.key_edit, 1, 3)
        add_grid.setColumnStretch(1, 1)
        add_grid.setColumnStretch(3, 1)

        add_buttons = QHBoxLayout()
        add_buttons.addStretch(1)
        add_buttons.addWidget(self.cancel_edit_button)
        add_buttons.addWidget(self.add_button)

        add_box = QGroupBox("New shortcut")
        add_layout = QVBoxLayout(add_box)
        add_layout.addLayout(add_grid)
        add_layout.addLayout(add_buttons)

        # --- Shortcuts table (the main area) ---------------------

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Entity", "Action", "Shortcut"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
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
        self.table.setMinimumHeight(320)

        self.remove_button = QPushButton("Remove selected")

        bindings_box = QGroupBox(
            "Shortcuts (click one to edit it)"
        )
        bindings_layout = QVBoxLayout(bindings_box)
        bindings_layout.addWidget(self.table, 1)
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

        self.test_button.clicked.connect(self._test_connection)
        self.reload_button.clicked.connect(self._load_entities)
        self.category_combo.currentIndexChanged.connect(
            self._refresh_entities
        )
        self.add_button.clicked.connect(self._add_or_update)
        self.cancel_edit_button.clicked.connect(self._clear_form)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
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

        available = QApplication.primaryScreen().availableGeometry()

        self.resize(
            784,
            min(760, int(available.height() * 0.9)),
        )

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
    # Connection test (URL, then token)
    # --------------------------------------------------------

    def _test_connection(self):

        url = self.url_edit.text().strip()
        token = self.token_edit.text().strip()

        if not url:

            self.status.setText("Enter the Home Assistant URL first.")
            return

        self.test_button.setEnabled(False)
        self.status.setText("Testing connection…")

        def work():

            self._signals.tested.emit(
                ha_client.check_connection(url, token)
            )

        self._executor.submit(work)

    def _on_tested(self, result):

        ok, message = result

        self.test_button.setEnabled(True)

        self.status.setText(
            ("Connection OK. " if ok else "Connection failed. ") + message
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
                f"{item['name']}   ·   {item['entity_id']}",
                item["entity_id"],
            )

        self.entity_combo.setCurrentIndex(-1)
        self.entity_combo.setEditText("")

        for action, (_svc, _name, label) in ha_client.ACTIONS[domain].items():

            self.action_combo.addItem(label, action)

    # --------------------------------------------------------
    # Adding, editing, removing bindings
    # --------------------------------------------------------

    def _current_keys(self):

        return self.key_edit.keySequence().toString(
            QKeySequence.SequenceFormat.PortableText
        )

    def _add_or_update(self):

        entity_id = self.entity_combo.currentData()
        action = self.action_combo.currentData()
        keys = self._current_keys()

        if not entity_id or not action:

            self.status.setText(
                "Pick an entity from the list. Type to filter it."
            )
            return

        if not keys:

            self.status.setText("Press a key combination first.")
            return

        reason = kwin_hotkeys.reserved_reason(keys)

        if reason:

            self.status.setText(reason)
            return

        for row, existing in enumerate(self._bindings):

            if row == self._editing_row:
                continue

            if existing["keys"] == keys:

                self.status.setText(
                    f"{keys} is already used by {existing['name']}."
                )
                return

        binding = {
            "entity": entity_id,
            "action": action,
            "keys": keys,
            "name": self._entities[entity_id]["name"],
        }

        if self._editing_row is None:

            existing_count = sum(
                1 for item in self._bindings
                if item["entity"] == entity_id
            )

            if existing_count and QMessageBox.question(
                self,
                "Add another shortcut?",
                f"{self._entities[entity_id]['name']} already has "
                f"{existing_count} shortcut(s). Add another one?",
            ) != QMessageBox.StandardButton.Yes:

                return

            self._bindings.append(binding)
            message = "Added. Press Save to apply."

        else:

            self._bindings[self._editing_row] = binding
            message = "Updated. Press Save to apply."

        self._clear_form()

        self._render_table()
        self._update_dirty()

        self.status.setText(message)

    def _clear_form(self):

        self._editing_row = None

        # Guard: clearing the selection fires the selection signal again.
        self._clearing = True
        self.table.clearSelection()
        self._clearing = False

        self.entity_combo.setCurrentIndex(-1)
        self.entity_combo.setEditText("")

        if self.action_combo.count():
            self.action_combo.setCurrentIndex(0)

        self.key_edit.clear()

        self.add_button.setText("Add shortcut")
        self.cancel_edit_button.setVisible(False)

        self.status.setText("")

    def _on_selection_changed(self):

        if self._clearing:
            return

        rows = sorted(
            {index.row() for index in self.table.selectedIndexes()}
        )

        if not rows:

            # Deselecting the edited row returns the form to "add" mode.
            if self._editing_row is not None:
                self._clear_form()

            return

        if len(rows) != 1:

            return

        row = rows[0]
        binding = self._bindings[row]
        domain = binding["entity"].split(".", 1)[0]

        category_index = self.category_combo.findData(domain)

        if category_index < 0:

            self.status.setText(
                "Load entities (Reload) to edit this shortcut."
            )
            return

        self.category_combo.setCurrentIndex(category_index)

        entity_index = self.entity_combo.findData(binding["entity"])

        if entity_index >= 0:
            self.entity_combo.setCurrentIndex(entity_index)

        action_index = self.action_combo.findData(binding["action"])

        if action_index >= 0:
            self.action_combo.setCurrentIndex(action_index)

        self.key_edit.setKeySequence(
            QKeySequence(binding["keys"])
        )

        self._editing_row = row

        self.add_button.setText("Update shortcut")
        self.cancel_edit_button.setVisible(True)

        self.status.setText(
            f"Editing {binding['name']}. Change it, then press Update."
        )

    def _remove_selected(self):

        rows = sorted(
            {index.row() for index in self.table.selectedIndexes()},
            reverse=True,
        )

        for row in rows:

            del self._bindings[row]

        self._clear_form()

        self._render_table()
        self._update_dirty()

    def _render_table(self):

        self.table.blockSignals(True)

        self.table.setRowCount(len(self._bindings))

        for row, binding in enumerate(self._bindings):

            domain = binding["entity"].split(".", 1)[0]

            action_text = (
                ha_client.action_label(domain, binding["action"])
                if binding["action"] in ha_client.ACTIONS.get(domain, {})
                else binding["action"]
            )

            self.table.setItem(
                row,
                0,
                QTableWidgetItem(
                    f"{binding['name']}   ({binding['entity']})"
                ),
            )
            self.table.setItem(row, 1, QTableWidgetItem(action_text))
            self.table.setItem(
                row,
                2,
                QTableWidgetItem(binding["keys"]),
            )

        self.table.blockSignals(False)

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
