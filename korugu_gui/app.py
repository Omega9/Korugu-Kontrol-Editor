"""Korugu Kontrol Editor — cross-platform KORG nanoPAD (original, X07840) configurator.

Run from the project root:
    python -m korugu_gui [--connect] [--lang en|ru]
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QActionGroup, QColor, QFont, QPainter, QPalette, QPen, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QSplitter, QStatusBar,
    QStyleFactory, QTabWidget, QVBoxLayout, QWidget,
)

from korugu import protocol as p
from korugu import ops
from korugu import containers as containers_mod
from korugu.device import DeviceError, NanoPadSession
from korugu.transport import TransportError, list_ports, open_transport, suggest_nanopad_ports

try:
    from .i18n import LANGUAGES, get_language, set_language, tr
except ImportError:  # direct script execution
    from korugu_gui.i18n import LANGUAGES, get_language, set_language, tr

APP_TITLE = "Korugu Kontrol Editor"
APP_VERSION = "0.1.0"

STYLE = """
QMainWindow, QWidget { background-color: #0b1219; color: #e8f1f8; }
QMenuBar { background-color: #0f1a24; color: #e8f1f8; }
QMenuBar::item:selected { background: #1b2f40; }
QMenu { background-color: #12202c; color: #e8f1f8; border: 1px solid #2a4053; }
QMenu::item:selected { background: #2563eb; }
QGroupBox { border: 1px solid #2a4053; border-radius: 6px; margin-top: 14px; padding-top: 8px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #8fb8dc; }
QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QListWidget {
    background-color: #07111a; border: 1px solid #2a4053; border-radius: 4px; padding: 3px 5px;
    color: #e8f1f8; selection-background-color: #2563eb;
}
QListWidget::item { padding: 4px 6px; }
QListWidget::item:selected { background: #2563eb; color: white; }
QPushButton {
    background-color: #1b2f40; border: 1px solid #3a5872; border-radius: 4px; padding: 5px 12px; color: #dce8f2;
}
QPushButton:hover { background-color: #24405a; }
QPushButton:pressed { background-color: #2c4f6e; }
QPushButton:checked { background-color: #2563eb; border-color: #60a5fa; color: white; }
QPushButton:disabled { color: #5b7085; border-color: #23364a; background-color: #101b26; }
QTabWidget::pane { border: 1px solid #2a4053; border-radius: 4px; top: -1px; }
QTabBar::tab { background: #12202c; border: 1px solid #2a4053; padding: 6px 16px; margin-right: 2px;
    border-top-left-radius: 4px; border-top-right-radius: 4px; }
QTabBar::tab:selected { background: #1b2f40; border-bottom-color: #1b2f40; color: white; }
QLabel#status { color: #8fb8dc; }
QLabel#title { font-size: 15px; font-weight: bold; color: #ffffff; }
QFrame#header { background-color: #0f1a24; border-bottom: 1px solid #2a4053; }
QStatusBar { background: #0f1a24; color: #8fb8dc; }
QCheckBox { spacing: 6px; }
"""


_NOTE_NAME_TO_OFFSET = {
    "C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6,
    "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11,
}


def _parse_note_name(text: str):
    """Parse C4 / C#4 / Db4 (C4 = 60) into a MIDI note number; return None if invalid."""
    m = re.match(r"^([A-G][#B]?)(-?\d+)$", text.strip().upper())
    if not m:
        return None
    offset = _NOTE_NAME_TO_OFFSET.get(m.group(1))
    if offset is None:
        return None
    n = (int(m.group(2)) + 1) * 12 + offset
    return n if 0 <= n <= 127 else None


# Standard MIDI CC names, shown as hints in CC drop-downs (technical names, not localized).
CC_NAMES = {
    0: "Bank Select",
    1: "Modulation",
    2: "Breath",
    4: "Foot Controller",
    5: "Portamento Time",
    6: "Data Entry",
    7: "Volume",
    8: "Balance",
    10: "Pan",
    11: "Expression",
    12: "Effect Control 1",
    13: "Effect Control 2",
    16: "General Purpose 1",
    17: "General Purpose 2",
    18: "General Purpose 3",
    19: "General Purpose 4",
    32: "Bank Select LSB",
    33: "Modulation LSB",
    34: "Breath LSB",
    36: "Foot Control LSB",
    37: "Portamento LSB",
    38: "Data Entry LSB",
    39: "Volume LSB",
    40: "Balance LSB",
    42: "Pan LSB",
    43: "Expression LSB",
    44: "Effect 1 LSB",
    45: "Effect 2 LSB",
    64: "Sustain Pedal",
    65: "Portamento On/Off",
    66: "Sostenuto",
    67: "Soft Pedal",
    68: "Legato Footswitch",
    69: "Hold 2",
    70: "Sound Variation",
    71: "Resonance",
    72: "Release Time",
    73: "Attack Time",
    74: "Brightness",
    75: "Decay Time",
    76: "Vibrato Rate",
    77: "Vibrato Depth",
    78: "Vibrato Delay",
    79: "Sound Control 10",
    80: "General Purpose 5",
    81: "General Purpose 6",
    82: "General Purpose 7",
    83: "General Purpose 8",
    84: "Portamento Ctrl",
    91: "Reverb Send",
    92: "Tremolo Depth",
    93: "Chorus Send",
    94: "Detune Depth",
    95: "Phaser Depth",
    96: "Data Increment",
    97: "Data Decrement",
    98: "NRPN LSB",
    99: "NRPN MSB",
    100: "RPN LSB",
    101: "RPN MSB",
    120: "All Sound Off",
    121: "Reset Controllers",
    122: "Local Control",
    123: "All Notes Off",
    124: "Omni Mode Off",
    125: "Omni Mode On",
    126: "Mono Mode On",
    127: "Poly Mode On",
}


class NumberCombo(QComboBox):
    """Editable drop-down for Note / CC numbers with names as hints.

    mode "note": items look like '60 (C4)'.
    mode "cc":   items look like '64 (Sustain Pedal (Damper))'; undefined CCs show just the number.
    With allow_none=True value 128 is appended as 'No Assign' (localized).
    The user can pick an item, type a number, a note name (C4, D#2) or a CC name.
    """

    valueChanged = Signal(int)

    def __init__(self, mode: str = "note", allow_none: bool = False, max_value: int = 127,
                 parent=None):
        super().__init__(parent)
        self.mode = mode
        self.allow_none = bool(allow_none)
        self.max_value = int(max_value)
        self._value = p.NO_VALUE if self.allow_none else 0
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.setMaxVisibleItems(16)
        self.setMinimumContentsLength(12)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self._fill_items()
        self.setValue(self._value)
        self._update_tooltip()
        self.currentIndexChanged.connect(self._on_index_changed)
        self.lineEdit().editingFinished.connect(self._commit_text)
        comp = self.completer()
        if comp is not None:
            comp.setFilterMode(Qt.MatchContains)
            comp.setCaseSensitivity(Qt.CaseInsensitive)

    # ----- labels & items -----

    def _label(self, v: int) -> str:
        v = int(v)
        if v == p.NO_VALUE:
            return tr("No Assign")
        if self.mode == "note" and 0 <= v <= 127:
            return "%d (%s)" % (v, p.note_name(v))
        if self.mode == "cc":
            name = CC_NAMES.get(v)
            if name:
                return "%d (%s)" % (v, name)
        return str(v)

    def _fill_items(self) -> None:
        blocker = QSignalBlocker(self)
        self.clear()
        for v in range(0, self.max_value + 1):
            self.addItem(self._label(v), v)
        if self.allow_none and self.max_value < p.NO_VALUE:
            self.addItem(self._label(p.NO_VALUE), p.NO_VALUE)
        view = self.view()
        view.setTextElideMode(Qt.ElideNone)
        view.setMinimumWidth(max(160, view.sizeHintForColumn(0) + 28))
        del blocker

    def _update_tooltip(self) -> None:
        if self.mode == "cc":
            self.setToolTip(tr("Pick a CC number from the list or type a number or CC name."))
        else:
            self.setToolTip(tr("Pick a note from the list or type a number or note name (e.g. 60 or C4)."))

    def set_mode(self, mode: str) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        self._fill_items()
        self.setValue(self._value)
        self._update_tooltip()

    # ----- value access -----

    def value(self) -> int:
        return int(self._value)

    def setValue(self, value: int) -> None:
        v = int(value)
        hi = p.NO_VALUE if self.allow_none else self.max_value
        if v < 0:
            v = 0
        if v > hi:
            v = hi
        changed = v != self._value
        self._value = v
        idx = self.findData(v)
        if idx < 0:
            idx = 0
            self._value = int(self.itemData(0))
        blocker = QSignalBlocker(self)
        self.setCurrentIndex(idx)
        self.setEditText(self._label(self._value))
        del blocker
        if changed:
            self.valueChanged.emit(self._value)

    def _parse_text(self, text: str):
        t = text.strip()
        if not t:
            return None
        if t == tr("No Assign"):
            return p.NO_VALUE if self.allow_none else None
        first = t.split(" ", 1)[0]
        try:
            v = int(first)
            if self.allow_none and v == p.NO_VALUE:
                return p.NO_VALUE
            if 0 <= v <= self.max_value:
                return v
            return None
        except ValueError:
            pass
        if self.mode == "note":
            n = _parse_note_name(t)
            if n is not None and 0 <= n <= self.max_value:
                return n
            return None
        if self.mode == "cc":
            tl = t.lower()
            matches = [v for v, name in CC_NAMES.items()
                       if v <= self.max_value and tl in name.lower()]
            if len(matches) == 1:
                return matches[0]
        return None

    # ----- user interaction -----

    def _on_index_changed(self, idx: int) -> None:
        if idx < 0:
            return
        data = self.itemData(idx)
        if data is None:
            return
        v = int(data)
        if v == self._value:
            return
        self._value = v
        self.valueChanged.emit(v)

    def _commit_text(self) -> None:
        v = self._parse_text(self.currentText())
        if v is None:
            self.setEditText(self._label(self._value))
            return
        if v == self._value:
            self.setEditText(self._label(v))
            return
        self._value = v
        idx = self.findData(v)
        blocker = QSignalBlocker(self)
        if idx >= 0:
            self.setCurrentIndex(idx)
        self.setEditText(self._label(v))
        del blocker
        self.valueChanged.emit(v)


def _spin(lo: int, hi: int, value: int = 0) -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(value)
    return s


def _combo(items: list[tuple[str, int]]) -> QComboBox:
    cb = QComboBox()
    for label, value in items:
        cb.addItem(label, value)
    return cb


def _set_combo(cb: QComboBox, value: int) -> None:
    idx = cb.findData(int(value))
    if idx >= 0:
        cb.setCurrentIndex(idx)


def _channel_items() -> list[tuple[str, int]]:
    return [(str(i + 1), i) for i in range(16)] + [(tr("Global"), 16)]


class NanoPadLineArt(QWidget):
    """Vector line-art of the KORG nanoPAD: chassis, X-Y pad and 12 trigger pads.

    Clicking a pad selects it. Nothing is sent to the device from here.
    """

    padClicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene: p.Scene | None = None
        self.selected_pad = 0
        self._pad_rects: list[QRectF] = []
        self.setFixedSize(760, 200)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setToolTip(tr("Click a pad to select it"))
        self.setCursor(Qt.PointingHandCursor)

    def set_scene(self, scene: p.Scene, selected_pad: int) -> None:
        self.scene = scene
        self.selected_pad = selected_pad
        self.update()

    @staticmethod
    def _assign_text(kind: int, cc: int) -> str:
        if kind == 1:
            return "CC%d" % cc
        if kind == 2:
            return "PB"
        return "—"

    @staticmethod
    def _note_text(n: int) -> str:
        return tr("No Assign") if n == p.NO_VALUE else p.note_name(n)

    def _layout_rects(self):
        w, h = float(self.width()), float(self.height())
        body = QRectF(10, 10, w - 20, h - 20)
        left_w = min(210.0, body.width() * 0.26)
        xy_side = max(60.0, min(body.height() - 58.0, left_w - 28.0))
        xy = QRectF(body.left() + 18.0, body.top() + 26.0, xy_side, xy_side)
        grid_left = xy.right() + 24.0
        grid_right = body.right() - 14.0
        grid_top = body.top() + 22.0
        grid_bottom = body.bottom() - 12.0
        gap = 8.0
        cols, rows = 6, 2
        cell_w = (grid_right - grid_left - gap * (cols - 1)) / cols
        cell_h = (grid_bottom - grid_top - gap * (rows - 1)) / rows
        side = max(20.0, min(cell_w, cell_h))
        total_w = cols * side + gap * (cols - 1)
        start_x = grid_left + max(0.0, (grid_right - grid_left - total_w) / 2.0)
        start_y = grid_top + max(0.0, (grid_bottom - grid_top - (rows * side + gap)) / 2.0)
        rects = []
        for r in range(rows):
            for c in range(cols):
                rects.append(QRectF(start_x + c * (side + gap), start_y + r * (side + gap), side, side))
        return body, xy, rects

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        body, xy, rects = self._layout_rects()
        self._pad_rects = rects

        painter.setPen(QPen(QColor("#4f7698"), 1.4))
        painter.setBrush(QColor("#0e1924"))
        painter.drawRoundedRect(body, 14, 14)

        brand_font = QFont("Segoe UI", 8)
        brand_font.setBold(True)
        painter.setFont(brand_font)
        painter.setPen(QColor("#8fb8dc"))
        painter.drawText(QPointF(body.left() + 14, body.top() + 16), "KORG nanoPAD")

        # X-Y pad
        painter.setPen(QPen(QColor("#4f7fa6"), 1.2))
        painter.setBrush(QColor("#0a141d"))
        painter.drawRoundedRect(xy, 8, 8)
        cx, cy = xy.center().x(), xy.center().y()
        painter.setPen(QPen(QColor("#35566f"), 1.0, Qt.DashLine))
        painter.drawLine(QPointF(xy.left() + 8, cy), QPointF(xy.right() - 8, cy))
        painter.drawLine(QPointF(cx, xy.top() + 8), QPointF(cx, xy.bottom() - 8))
        painter.setPen(QPen(QColor("#60a5fa"), 1.4))
        painter.setBrush(QColor("#1a3a55"))
        painter.drawEllipse(QPointF(cx, cy), 4.5, 4.5)

        if self.scene is not None:
            xy_text = "X: %s   Y: %s" % (
                self._assign_text(self.scene.xy.x_assign, self.scene.xy.x_cc),
                self._assign_text(self.scene.xy.y_assign, self.scene.xy.y_cc))
            painter.setFont(QFont("Segoe UI", 7))
            painter.setPen(QColor("#7fa1bd"))
            painter.drawText(QRectF(body.left() + 12, body.bottom() - 20, 240, 14),
                             int(Qt.AlignLeft | Qt.AlignVCenter), xy_text)

            num_font = QFont("Segoe UI", 7)
            name_font = QFont("Segoe UI", 9)
            name_font.setBold(True)
            for idx, rect in enumerate(rects):
                pad = self.scene.pads[idx] if idx < len(self.scene.pads) else None
                selected = idx == self.selected_pad
                if selected:
                    painter.setPen(QPen(QColor("#60a5fa"), 2.2))
                    painter.setBrush(QColor("#18364f"))
                else:
                    painter.setPen(QPen(QColor("#466a89"), 1.2))
                    painter.setBrush(QColor("#102132"))
                painter.drawRoundedRect(rect, 7, 7)
                painter.setPen(QColor("#7fa1bd"))
                painter.setFont(num_font)
                painter.drawText(QRectF(rect.left() + 4, rect.top() + 2, rect.width() - 8, 12),
                                 int(Qt.AlignLeft | Qt.AlignVCenter), str(idx + 1))
                if pad is not None:
                    n = pad.numbers[0]
                    if pad.assign_type == p.ASSIGN_NOTE:
                        label = self._note_text(n)
                    elif pad.assign_type == p.ASSIGN_CC:
                        label = "CC%d" % n if n != p.NO_VALUE else "CC —"
                    else:
                        label = "—"
                    painter.setPen(QColor("#e8f1f8"))
                    painter.setFont(name_font)
                    painter.drawText(rect, int(Qt.AlignCenter), label)
        painter.end()

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            pos = event.position()
            for idx, rect in enumerate(self._pad_rects):
                if rect.contains(pos):
                    self.padClicked.emit(idx)
                    break
        super().mousePressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, in_port: str | None = None, out_port: str | None = None):
        super().__init__()
        self.resize(1200, 800)
        self.scenes: list[p.Scene] = ops.default_scenes()
        self.global_: p.Global = ops.default_global()
        self.current_scene = 0
        self.current_pad = 0
        self.session: NanoPadSession | None = None
        self.transport = None
        self.connected = False
        self.monitor_on = False
        self._log_history: list[str] = []
        self._build_ui()
        self._refresh_ports(prefer_in=in_port, prefer_out=out_port)
        self._refresh_all_ui()
        self._update_connection_ui()
        self._log(tr("Ready. Connect the nanoPAD and click «Connect» (or open a file/backup)."))

    # ==================================================================================
    # UI construction
    # ==================================================================================

    def _build_ui(self):
        self.setWindowTitle(APP_TITLE)
        self._build_menu()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("header")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 8, 12, 8)
        hl.setSpacing(8)
        title = QLabel(APP_TITLE)
        title.setObjectName("title")
        hl.addWidget(title)
        hl.addSpacing(16)
        hl.addWidget(QLabel(tr("MIDI IN:")))
        self.in_combo = QComboBox()
        self.in_combo.setMinimumWidth(200)
        hl.addWidget(self.in_combo)
        hl.addWidget(QLabel(tr("MIDI OUT:")))
        self.out_combo = QComboBox()
        self.out_combo.setMinimumWidth(200)
        hl.addWidget(self.out_combo)
        self.refresh_btn = QPushButton(tr("Refresh"))
        self.refresh_btn.clicked.connect(self._refresh_ports)
        hl.addWidget(self.refresh_btn)
        self.connect_btn = QPushButton(tr("Connect"))
        self.connect_btn.setMinimumWidth(110)
        self.connect_btn.clicked.connect(self._toggle_connection)
        hl.addWidget(self.connect_btn)
        hl.addStretch(1)
        self.status_label = QLabel(tr("Not connected"))
        self.status_label.setMinimumWidth(220)
        self.status_label.setObjectName("status")
        hl.addWidget(self.status_label)
        root.addWidget(header)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self._build_scene_tab()
        self._build_global_tab()
        self._build_tools_tab()
        self._build_monitor_tab()
        self.tabs.currentChanged.connect(self._on_tab_changed)

        if self.statusBar() is None or not isinstance(self.statusBar(), QStatusBar):
            self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage(tr("Korugu Kontrol Editor %s — X07840 protocol") % APP_VERSION)

    def _build_menu(self):
        mb = self.menuBar()
        mb.clear()
        m = mb.addMenu(tr("File"))
        m.addAction(tr("New scene set (defaults)"), self._on_new)
        m.addSeparator()
        m.addAction(tr("Open backup JSON…"), self._on_open_backup)
        m.addAction(tr("Save backup JSON…"), self._on_save_backup)
        m.addSeparator()
        m.addAction(tr("Open .nanopad_set…"), self._on_open_set)
        m.addAction(tr("Save .nanopad_set…"), self._on_save_set)
        m.addAction(tr("Open .nanopad_glob…"), self._on_open_glob)
        m.addAction(tr("Save .nanopad_glob…"), self._on_save_glob)
        m.addSeparator()
        m.addAction(tr("Save .syx scene dump…"), self._on_save_syx_scene)
        m.addAction(tr("Save .syx global dump…"), self._on_save_syx_global)
        m.addSeparator()
        m.addAction(tr("Exit"), self.close)

        m = mb.addMenu(tr("Device"))
        m.addAction(tr("Refresh ports"), self._refresh_ports)
        m.addAction(tr("Read all from device (scenes + global)"), self._receive_all)
        m.addAction(tr("Write all to device (scenes + global)"), self._write_all)

        m = mb.addMenu(tr("View"))
        lm = m.addMenu(tr("Language"))
        self.lang_actions: dict[str, object] = {}
        group = QActionGroup(self)
        group.setExclusive(True)
        for code in LANGUAGES:
            act = lm.addAction(tr("English") if code == "en" else tr("Russian"))
            act.setCheckable(True)
            act.setChecked(get_language() == code)
            act.triggered.connect(lambda checked=False, c=code: self.set_language(c))
            group.addAction(act)
            self.lang_actions[code] = act

        m = mb.addMenu(tr("Help"))
        m.addAction(tr("About"), self._on_about)

    def _build_scene_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.scene_buttons: list[QPushButton] = []
        self.scene_button_group = QButtonGroup(self)
        self.scene_button_group.setExclusive(True)
        for i in range(p.SCENE_COUNT):
            b = QPushButton(tr("Scene %d") % (i + 1))
            b.setCheckable(True)
            b.clicked.connect(lambda checked=False, idx=i: self._select_scene(idx))
            self.scene_button_group.addButton(b, i)
            self.scene_buttons.append(b)
            top.addWidget(b)
        top.addSpacing(12)
        top.addWidget(QLabel(tr("Scene name:")))
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(p.SCENE_NAME_LEN)
        self.name_edit.setFixedWidth(180)
        self.name_edit.textEdited.connect(self._on_scene_fields_changed)
        top.addWidget(self.name_edit)
        top.addStretch(1)
        lay.addLayout(top)

        art_row = QHBoxLayout()
        art_row.addStretch(1)
        self.art = NanoPadLineArt()
        self.art.padClicked.connect(self._on_art_pad_clicked)
        art_row.addWidget(self.art)
        art_row.addStretch(1)
        lay.addLayout(art_row)

        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)

        xy_group = QGroupBox(tr("X-Y Pad and Pad-Touch (scene common parameters)"))
        g = QGridLayout(xy_group)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(6)

        self.xy_ch = _combo(_channel_items())
        self.xy_x_assign = _combo([(tr("No Assign"), 0), (tr("CC"), 1), (tr("Pitch Bend"), 2)])
        self.xy_x_cc = NumberCombo(mode="cc", allow_none=False)
        self.xy_x_pol = _combo([(tr("Normal"), 0), (tr("Reverse"), 1)])
        self.xy_y_assign = _combo([(tr("No Assign"), 0), (tr("CC"), 1), (tr("Pitch Bend"), 2)])
        self.xy_y_cc = NumberCombo(mode="cc", allow_none=False)
        self.xy_y_pol = _combo([(tr("Normal"), 0), (tr("Reverse"), 1)])
        self.xy_touch_assign = _combo([(tr("No Assign"), 0), (tr("CC"), 1)])
        self.xy_touch_cc = NumberCombo(mode="cc", allow_none=False)
        self.xy_touch_off = _spin(0, 127)
        self.xy_touch_on = _spin(0, 127)
        self.xy_touch_attack = _spin(0, 127)
        self.xy_touch_release = _spin(0, 127)

        # CC# fields span the whole width so long controller names are readable.
        rows = [
            ("pair", tr("MIDI channel:"), self.xy_ch, tr("Pad-Touch:"), self.xy_touch_assign),
            ("pair", tr("X axis:"), self.xy_x_assign, tr("X polarity:"), self.xy_x_pol),
            ("wide", tr("X CC#:"), self.xy_x_cc),
            ("pair", tr("Y axis:"), self.xy_y_assign, tr("Y polarity:"), self.xy_y_pol),
            ("wide", tr("Y CC#:"), self.xy_y_cc),
            ("pair", tr("Pad-Touch off:"), self.xy_touch_off, tr("Pad-Touch on:"), self.xy_touch_on),
            ("pair", tr("Pad-Touch attack:"), self.xy_touch_attack, tr("Pad-Touch release:"), self.xy_touch_release),
            ("wide", tr("Pad-Touch CC#:"), self.xy_touch_cc),
        ]
        for ri, row in enumerate(rows):
            if row[0] == "pair":
                _, l1, w1, l2, w2 = row
                g.addWidget(QLabel(l1), ri, 0)
                g.addWidget(w1, ri, 1)
                g.addWidget(QLabel(l2), ri, 2)
                g.addWidget(w2, ri, 3)
            else:
                _, l1, w1 = row
                g.addWidget(QLabel(l1), ri, 0)
                g.addWidget(w1, ri, 1, 1, 3)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(3, 1)
        for w in (self.xy_ch, self.xy_x_assign, self.xy_x_cc, self.xy_x_pol, self.xy_y_assign,
                  self.xy_y_cc, self.xy_y_pol, self.xy_touch_assign, self.xy_touch_cc,
                  self.xy_touch_off, self.xy_touch_on, self.xy_touch_attack, self.xy_touch_release):
            self._wire(w, self._on_scene_fields_changed)

        xy_wrap = QWidget()
        wl = QVBoxLayout(xy_wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.addWidget(xy_group)
        wl.addStretch(1)
        split.addWidget(xy_wrap)

        pad_group = QGroupBox(tr("Trigger Pad"))
        pl = QHBoxLayout(pad_group)
        self.pad_list = QListWidget()
        self.pad_list.setFixedWidth(210)
        self.pad_list.currentRowChanged.connect(self._on_pad_selected)
        pl.addWidget(self.pad_list)

        right = QWidget()
        rg = QGridLayout(right)
        rg.setContentsMargins(8, 0, 0, 0)
        rg.setHorizontalSpacing(8)
        rg.setVerticalSpacing(6)

        self.pad_ch = _combo(_channel_items())
        self.pad_assign = _combo([(tr("No Assign"), 0), (tr("CC"), 1), (tr("Note"), 2)])
        self.pad_switch = _combo([(tr("Momentary"), 0), (tr("Toggle"), 1)])
        self.pad_roll = QCheckBox(tr("Roll/Flam enable"))
        self.pad_off = _spin(0, 127)
        self.pad_on = _spin(0, 127)
        self.pad_numbers = [NumberCombo(mode="note", allow_none=True) for _ in range(8)]

        rg.addWidget(QLabel(tr("MIDI channel:")), 0, 0)
        rg.addWidget(self.pad_ch, 0, 1)
        rg.addWidget(QLabel(tr("Assign type:")), 0, 2)
        rg.addWidget(self.pad_assign, 0, 3)

        rg.addWidget(QLabel(tr("Switch type:")), 1, 0)
        rg.addWidget(self.pad_switch, 1, 1)
        rg.addWidget(self.pad_roll, 1, 2, 1, 2)

        rg.addWidget(QLabel(tr("CC off value:")), 2, 0)
        rg.addWidget(self.pad_off, 2, 1)
        rg.addWidget(QLabel(tr("CC on value:")), 2, 2)
        rg.addWidget(self.pad_on, 2, 3)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        rg.addWidget(sep, 3, 0, 1, 4)

        rg.addWidget(QLabel(tr("Note# / CC# 1..8 (128 = No Assign):")), 4, 0, 1, 4)
        for k, sp in enumerate(self.pad_numbers):
            row = 5 + k // 2
            col = 0 if k % 2 == 0 else 2
            rg.addWidget(QLabel(tr("#%d:") % (k + 1)), row, col)
            rg.addWidget(sp, row, col + 1)
        self.pad_hint = QLabel("")
        self.pad_hint.setStyleSheet("color: #8fb8dc;")
        rg.addWidget(self.pad_hint, 9, 0, 1, 4)
        rg.setColumnStretch(1, 1)
        rg.setColumnStretch(3, 1)
        rg.setRowStretch(10, 1)

        for w in (self.pad_ch, self.pad_assign, self.pad_switch):
            self._wire(w, self._on_pad_fields_changed)
        self.pad_roll.toggled.connect(self._on_pad_fields_changed)
        for w in (self.pad_off, self.pad_on, *self.pad_numbers):
            self._wire(w, self._on_pad_fields_changed)

        pl.addWidget(right, 1)
        split.addWidget(pad_group)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 6)

        btns = QHBoxLayout()
        self.read_scene_btn = QPushButton(tr("Read scene from device"))
        self.read_scene_btn.clicked.connect(lambda: self._read_slot(self.current_scene))
        btns.addWidget(self.read_scene_btn)
        self.write_scene_btn = QPushButton(tr("Write scene to device"))
        self.write_scene_btn.clicked.connect(self._write_current_scene)
        btns.addWidget(self.write_scene_btn)
        self.receive_all_btn = QPushButton(tr("Read all scenes (Scene Set)"))
        self.receive_all_btn.clicked.connect(self._receive_all)
        btns.addWidget(self.receive_all_btn)
        btns.addStretch(1)
        lay.addLayout(btns)

        self.tabs.addTab(page, tr("Scenes"))

    def _build_global_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)

        box = QGroupBox(tr("Global settings (Global Data)"))
        form = QGridLayout(box)
        self.g_ch = _spin(1, 16, 1)
        self.g_curve = _combo([(tr("Curve 1"), 0), (tr("Curve 2"), 1), (tr("Curve 3"), 2), (tr("Const"), 3)])
        self.g_const = _spin(1, 127, 127)
        form.addWidget(QLabel(tr("Global MIDI Channel (1..16):")), 0, 0)
        form.addWidget(self.g_ch, 0, 1)
        form.addWidget(QLabel(tr("Velocity Curve:")), 1, 0)
        form.addWidget(self.g_curve, 1, 1)
        form.addWidget(QLabel(tr("Const Velocity Value (1..127):")), 2, 0)
        form.addWidget(self.g_const, 2, 1)
        form.setColumnStretch(2, 1)
        self.g_ch.valueChanged.connect(self._on_global_fields_changed)
        self.g_curve.currentIndexChanged.connect(self._on_global_fields_changed)
        self.g_const.valueChanged.connect(self._on_global_fields_changed)

        lay.addWidget(box)
        note = QLabel(tr("The device returns non-zero bytes in the global dummy area (3..63); they are preserved as read."))
        note.setStyleSheet("color: #8fb8dc;")
        lay.addWidget(note)

        btns = QHBoxLayout()
        self.read_global_btn = QPushButton(tr("Read global from device"))
        self.read_global_btn.clicked.connect(self._read_global)
        btns.addWidget(self.read_global_btn)
        self.write_global_btn = QPushButton(tr("Write global to device"))
        self.write_global_btn.clicked.connect(self._write_global)
        btns.addWidget(self.write_global_btn)
        btns.addWidget(QPushButton(tr("Open .nanopad_glob…"), clicked=self._on_open_glob))
        btns.addWidget(QPushButton(tr("Save .nanopad_glob…"), clicked=self._on_save_glob))
        btns.addStretch(1)
        lay.addLayout(btns)
        lay.addStretch(1)

        self.tabs.addTab(page, tr("Global"))

    def _build_tools_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)

        box = QGroupBox(tr("Device backup"))
        grid = QGridLayout(box)
        grid.addWidget(QPushButton(tr("Read all from device"), clicked=self._receive_all), 0, 0)
        grid.addWidget(QPushButton(tr("Write all to device"), clicked=self._write_all), 0, 1)
        grid.addWidget(QPushButton(tr("Save backup JSON…"), clicked=self._on_save_backup), 1, 0)
        grid.addWidget(QPushButton(tr("Open backup JSON…"), clicked=self._on_open_backup), 1, 1)
        lay.addWidget(box)

        box2 = QGroupBox(tr("KORG Kontrol Editor files and SysEx dumps"))
        grid2 = QGridLayout(box2)
        grid2.addWidget(QPushButton(tr("Open .nanopad_set…"), clicked=self._on_open_set), 0, 0)
        grid2.addWidget(QPushButton(tr("Save .nanopad_set…"), clicked=self._on_save_set), 0, 1)
        grid2.addWidget(QPushButton(tr("Open .nanopad_glob…"), clicked=self._on_open_glob), 0, 2)
        grid2.addWidget(QPushButton(tr("Save .nanopad_glob…"), clicked=self._on_save_glob), 0, 3)
        grid2.addWidget(QPushButton(tr("Save .syx scene dump…"), clicked=self._on_save_syx_scene), 1, 0)
        grid2.addWidget(QPushButton(tr("Save .syx global dump…"), clicked=self._on_save_syx_global), 1, 1)
        lay.addWidget(box2)

        box3 = QGroupBox(tr("Current scene operations"))
        g3 = QGridLayout(box3)
        self.transpose_spin = _spin(-24, 24, 0)
        self.transpose_spin.setSuffix(tr(" semitones"))
        g3.addWidget(QLabel(tr("Transpose all pad notes:")), 0, 0)
        g3.addWidget(self.transpose_spin, 0, 1)
        g3.addWidget(QPushButton(tr("Transpose"), clicked=self._on_transpose), 0, 2)

        self.chromatic_spin = NumberCombo(mode="note", allow_none=False, max_value=116)
        self.chromatic_spin.setValue(60)
        g3.addWidget(QLabel(tr("Chromatic layout of the 12 pads starting at note:")), 1, 0)
        g3.addWidget(self.chromatic_spin, 1, 1)
        g3.addWidget(QPushButton(tr("Generate"), clicked=self._on_chromatic), 1, 2)
        self.chromatic_hint = QLabel("")
        self.chromatic_hint.setStyleSheet("color: #8fb8dc;")
        g3.addWidget(self.chromatic_hint, 1, 3)
        self.chromatic_spin.valueChanged.connect(
            lambda v: self.chromatic_hint.setText("%s (%d)" % (p.note_name(int(v)), int(v))))

        self.copy_from_combo = _combo([(tr("Scene %d") % (i + 1), i) for i in range(p.SCENE_COUNT)])
        g3.addWidget(QLabel(tr("Copy into current scene from:")), 2, 0)
        g3.addWidget(self.copy_from_combo, 2, 1)
        g3.addWidget(QPushButton(tr("Copy scene"), clicked=self._on_copy_scene), 2, 2)
        g3.addWidget(QPushButton(tr("Reset current scene to default"), clicked=self._on_reset_scene), 3, 0, 1, 3)
        lay.addWidget(box3)

        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumBlockCount(500)
        self.log_edit.setStyleSheet("font-family: Consolas, 'Courier New', monospace; font-size: 9pt;")
        if self._log_history:
            self.log_edit.setPlainText("\n".join(self._log_history))
        lay.addWidget(QLabel(tr("Operation log:")))
        lay.addWidget(self.log_edit, 1)

        self.tabs.addTab(page, tr("Tools"))

    def _build_monitor_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        top = QHBoxLayout()
        self.monitor_btn = QPushButton(tr("Start monitoring"))
        self.monitor_btn.setCheckable(True)
        self.monitor_btn.toggled.connect(self._toggle_monitor)
        top.addWidget(self.monitor_btn)
        top.addWidget(QPushButton(tr("Clear"), clicked=lambda: self.monitor_edit.clear()))
        top.addWidget(QLabel(tr("Shows incoming MIDI messages from the nanoPAD (notes, CC, SysEx).")))
        top.addStretch(1)
        lay.addLayout(top)
        self.monitor_status = QLabel("")
        self.monitor_status.setStyleSheet("color: #8fb8dc;")
        lay.addWidget(self.monitor_status)
        self.monitor_edit = QPlainTextEdit()
        self.monitor_edit.setReadOnly(True)
        self.monitor_edit.setMaximumBlockCount(2000)
        self.monitor_edit.setStyleSheet("font-family: Consolas, 'Courier New', monospace; font-size: 9pt;")
        lay.addWidget(self.monitor_edit, 1)
        self.tabs.addTab(page, tr("Monitor"))
        self._monitor_tab_index = self.tabs.count() - 1

        self._monitor_timer = QTimer(self)
        self._monitor_timer.setInterval(80)
        self._monitor_timer.timeout.connect(self._monitor_poll)
        self._monitor_start = 0.0
        self._update_monitor_status()

    # ==================================================================================
    # Helpers
    # ==================================================================================

    @staticmethod
    def _wire(widget, slot):
        if isinstance(widget, NumberCombo):
            widget.valueChanged.connect(lambda *_: slot())
        elif isinstance(widget, QComboBox):
            widget.currentIndexChanged.connect(lambda *_: slot())
        elif isinstance(widget, QSpinBox):
            widget.valueChanged.connect(lambda *_: slot())
        elif isinstance(widget, QCheckBox):
            widget.toggled.connect(lambda *_: slot())

    def _log(self, text: str) -> None:
        line = "[%s] %s" % (time.strftime("%H:%M:%S"), text)
        self._log_history.append(line)
        if len(self._log_history) > 500:
            del self._log_history[:100]
        if hasattr(self, "log_edit") and self.log_edit is not None:
            self.log_edit.appendPlainText(line)

    def _status(self, text: str) -> None:
        self.status_label.setText(text)
        self.statusBar().showMessage(text, 5000)

    def _update_connection_ui(self) -> None:
        if not hasattr(self, "connect_btn"):
            return
        self.connect_btn.setText(tr("Disconnect") if self.connected else tr("Connect"))
        if self.connected and self.session is not None:
            self.status_label.setText(tr("Connected: KORG nanoPAD, channel %d") % (self.session.channel + 1))
        else:
            self.status_label.setText(tr("Not connected"))
        self._update_monitor_status()

    def _busy(self, title: str, fn):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            return fn()
        except (TransportError, DeviceError, OSError, ValueError) as e:
            QApplication.restoreOverrideCursor()
            self._log("%s: %s" % (tr(title), e))
            QMessageBox.warning(self, tr(title), str(e))
            return None
        except Exception as e:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            self._log("%s: %r" % (tr(title), e))
            QMessageBox.critical(self, tr(title), "%s: %r" % (tr(title), e))
            return None
        finally:
            if QApplication.overrideCursor() is not None:
                QApplication.restoreOverrideCursor()

    def _confirm(self, title: str, text: str) -> bool:
        return QMessageBox.question(self, tr(title), tr(text)) == QMessageBox.Yes

    # ==================================================================================
    # Language switching
    # ==================================================================================

    def set_language(self, lang: str) -> None:
        """Switch UI language live, preserving device connection, model and selections."""
        if lang not in LANGUAGES:
            return
        old_tab = self.tabs.currentIndex() if hasattr(self, "tabs") else 0
        cur_in = self.in_combo.currentText() if hasattr(self, "in_combo") else ""
        cur_out = self.out_combo.currentText() if hasattr(self, "out_combo") else ""
        was_monitor = self.monitor_on
        if was_monitor and hasattr(self, "_monitor_timer"):
            self._monitor_timer.stop()
            self.monitor_on = False
        set_language(lang)
        self._build_ui()
        self._refresh_ports(prefer_in=cur_in, prefer_out=cur_out)
        self._refresh_all_ui()
        self._update_connection_ui()
        self.tabs.setCurrentIndex(old_tab if 0 <= old_tab < self.tabs.count() else 0)
        if was_monitor:
            self.monitor_btn.setChecked(True)
        self._log(tr("Language: %s") % lang)
        self.statusBar().showMessage(tr("Korugu Kontrol Editor %s — X07840 protocol") % APP_VERSION)

    # ==================================================================================
    # Ports and connection
    # ==================================================================================

    def _refresh_ports(self, prefer_in: str | None = None, prefer_out: str | None = None) -> None:
        try:
            ins, outs = list_ports()
        except TransportError as e:
            self._log(tr("Ports list: %s") % e)
            ins, outs = [], []
        cur_in = prefer_in or self.in_combo.currentText()
        cur_out = prefer_out or self.out_combo.currentText()
        self.in_combo.clear()
        self.out_combo.clear()
        self.in_combo.addItems(ins)
        self.out_combo.addItems(outs)
        sug_in, sug_out = suggest_nanopad_ports(ins, outs)
        for combo, cur, sug in ((self.in_combo, cur_in, sug_in), (self.out_combo, cur_out, sug_out)):
            idx = combo.findText(cur)
            if idx < 0 and sug:
                idx = combo.findText(sug)
            if idx >= 0:
                combo.setCurrentIndex(idx)

    def _toggle_connection(self) -> None:
        if self.connected:
            self._disconnect()
        else:
            self._connect()

    def _connect(self, auto_receive: bool = True) -> None:
        in_name = self.in_combo.currentText().strip()
        out_name = self.out_combo.currentText().strip()
        if not in_name or not out_name:
            QMessageBox.warning(self, tr("Connection"), tr("Select the nanoPAD MIDI IN and MIDI OUT ports."))
            return

        def work():
            t = open_transport(in_name, out_name)
            s = NanoPadSession(t)
            try:
                info = s.discover()
            except Exception:
                s.close()
                raise
            return s, info

        res = self._busy("Connection", work)
        if not res:
            return
        self.session, info = res
        self.transport = self.session.t
        self.connected = True
        self._update_connection_ui()
        self._log(tr("Connected: IN=%r OUT=%r, global channel %d, version %s") % (
            in_name, out_name, self.session.channel + 1, info.version_hex))
        if auto_receive:
            self._receive_all(confirm=False)
        if self.tabs.currentIndex() == getattr(self, "_monitor_tab_index", -2) and not self.monitor_on:
            self.monitor_btn.setChecked(True)

    def _disconnect(self) -> None:
        if self.monitor_on:
            self.monitor_btn.setChecked(False)
        if self.session is not None:
            try:
                self.session.close()
            except Exception:
                pass
        self.session = None
        self.transport = None
        self.connected = False
        self._update_connection_ui()
        self._log(tr("Disconnected."))

    def _require_session(self) -> NanoPadSession | None:
        if not self.connected or self.session is None:
            QMessageBox.information(self, tr("No connection"), tr("Connect to the nanoPAD first."))
            return None
        return self.session

    # ==================================================================================
    # Model -> UI
    # ==================================================================================

    def _refresh_all_ui(self) -> None:
        self._refresh_scene_buttons()
        self._load_scene_to_ui()
        self._load_global_to_ui()
        self._update_pad_list()
        self._update_chromatic_hint()
        self._refresh_art()

    def _refresh_art(self) -> None:
        if hasattr(self, "art") and self.art is not None:
            self.art.set_scene(self.scenes[self.current_scene], self.current_pad)

    def _on_art_pad_clicked(self, index: int) -> None:
        if not (0 <= index < p.NUM_PADS):
            return
        self.current_pad = index
        self.pad_list.setCurrentRow(index)
        self._load_pad_to_ui()
        self._refresh_art()

    def _refresh_scene_buttons(self) -> None:
        for i, b in enumerate(self.scene_buttons):
            name = self.scenes[i].name if i < len(self.scenes) else ""
            b.setText("%d · %s" % (i + 1, name or "—"))
        self.scene_buttons[self.current_scene].setChecked(True)

    def _load_scene_to_ui(self) -> None:
        sc = self.scenes[self.current_scene]
        widgets = (self.name_edit, self.xy_ch, self.xy_x_assign, self.xy_x_cc, self.xy_x_pol,
                   self.xy_y_assign, self.xy_y_cc, self.xy_y_pol, self.xy_touch_assign,
                   self.xy_touch_cc, self.xy_touch_off, self.xy_touch_on, self.xy_touch_attack,
                   self.xy_touch_release)
        for w in widgets:
            w.blockSignals(True)
        self.name_edit.setText(sc.name)
        _set_combo(self.xy_ch, sc.xy.midi_channel)
        _set_combo(self.xy_x_assign, sc.xy.x_assign)
        self.xy_x_cc.setValue(sc.xy.x_cc)
        _set_combo(self.xy_x_pol, sc.xy.x_polarity)
        _set_combo(self.xy_y_assign, sc.xy.y_assign)
        self.xy_y_cc.setValue(sc.xy.y_cc)
        _set_combo(self.xy_y_pol, sc.xy.y_polarity)
        _set_combo(self.xy_touch_assign, sc.xy.touch_assign)
        self.xy_touch_cc.setValue(sc.xy.touch_cc)
        self.xy_touch_off.setValue(sc.xy.touch_off)
        self.xy_touch_on.setValue(sc.xy.touch_on)
        self.xy_touch_attack.setValue(sc.xy.touch_attack)
        self.xy_touch_release.setValue(sc.xy.touch_release)
        for w in widgets:
            w.blockSignals(False)
        self._update_pad_list()
        self._load_pad_to_ui()

    def _update_pad_list(self) -> None:
        sc = self.scenes[self.current_scene]
        self.pad_list.blockSignals(True)
        if self.pad_list.count() != p.NUM_PADS:
            self.pad_list.clear()
            for _ in range(p.NUM_PADS):
                self.pad_list.addItem(QListWidgetItem())
        for i, pad in enumerate(sc.pads):
            self.pad_list.item(i).setText(self._pad_item_text(i, pad))
        if 0 <= self.current_pad < self.pad_list.count():
            self.pad_list.setCurrentRow(self.current_pad)
        self.pad_list.blockSignals(False)

    def _note_label(self, n: int) -> str:
        return tr("No Assign") if n == p.NO_VALUE else p.note_name(n)

    def _pad_item_text(self, index: int, pad: p.TriggerPad) -> str:
        n = pad.numbers[0]
        if pad.assign_type == p.ASSIGN_NOTE:
            extra = self._note_label(n)
        elif pad.assign_type == p.ASSIGN_CC:
            extra = tr("CC %d") % n if n != p.NO_VALUE else tr("CC —")
        else:
            extra = tr("No Assign")
        return tr("Pad %-2d  %s") % (index + 1, extra)

    def _pad_hint_text(self, pad: p.TriggerPad) -> str:
        if pad.assign_type == p.ASSIGN_NOTE:
            return tr("Note#1: %s (%d)") % (self._note_label(pad.numbers[0]), pad.numbers[0])
        labels = {0: tr("No Assign"), 1: tr("CC")}
        return tr("Assign type: %s") % labels.get(pad.assign_type, str(pad.assign_type))

    def _load_pad_to_ui(self) -> None:
        sc = self.scenes[self.current_scene]
        pad = sc.pads[self.current_pad]
        widgets = (self.pad_ch, self.pad_assign, self.pad_switch, self.pad_roll,
                   self.pad_off, self.pad_on, *self.pad_numbers)
        for w in widgets:
            w.blockSignals(True)
        _set_combo(self.pad_ch, pad.midi_channel)
        _set_combo(self.pad_assign, pad.assign_type)
        _set_combo(self.pad_switch, pad.switch_type)
        self.pad_roll.setChecked(bool(pad.roll_flam))
        self.pad_off.setValue(pad.cc_off)
        self.pad_on.setValue(pad.cc_on)
        mode = "note" if pad.assign_type == p.ASSIGN_NOTE else "cc"
        for sp in self.pad_numbers:
            sp.set_mode(mode)
        for sp, v in zip(self.pad_numbers, pad.numbers):
            sp.setValue(int(v))
        for w in widgets:
            w.blockSignals(False)
        self.pad_hint.setText(self._pad_hint_text(pad))
        self._refresh_art()

    def _load_global_to_ui(self) -> None:
        widgets = (self.g_ch, self.g_curve, self.g_const)
        for w in widgets:
            w.blockSignals(True)
        self.g_ch.setValue(self.global_.midi_channel + 1)
        _set_combo(self.g_curve, self.global_.velocity_curve)
        self.g_const.setValue(self.global_.const_velocity)
        self.g_const.setEnabled(self.global_.velocity_curve == 3)
        for w in widgets:
            w.blockSignals(False)

    def _update_chromatic_hint(self) -> None:
        v = int(self.chromatic_spin.value())
        self.chromatic_hint.setText("%s (%d)" % (self._note_label(v), v))

    # ==================================================================================
    # UI -> model
    # ==================================================================================

    def _select_scene(self, index: int) -> None:
        if index == self.current_scene:
            return
        self.current_scene = index
        self.current_pad = 0
        self._load_scene_to_ui()
        self._status(tr("Editing scene %d: %r") % (index + 1, self.scenes[index].name))

    def _on_scene_fields_changed(self, *_args) -> None:
        sc = self.scenes[self.current_scene]
        sc.name = self.name_edit.text()[:p.SCENE_NAME_LEN]
        xy = sc.xy
        xy.midi_channel = int(self.xy_ch.currentData())
        xy.x_assign = int(self.xy_x_assign.currentData())
        xy.x_cc = int(self.xy_x_cc.value())
        xy.x_polarity = int(self.xy_x_pol.currentData())
        xy.y_assign = int(self.xy_y_assign.currentData())
        xy.y_cc = int(self.xy_y_cc.value())
        xy.y_polarity = int(self.xy_y_pol.currentData())
        xy.touch_assign = int(self.xy_touch_assign.currentData())
        xy.touch_cc = int(self.xy_touch_cc.value())
        xy.touch_off = int(self.xy_touch_off.value())
        xy.touch_on = int(self.xy_touch_on.value())
        xy.touch_attack = int(self.xy_touch_attack.value())
        xy.touch_release = int(self.xy_touch_release.value())
        self._refresh_scene_buttons()
        self._refresh_art()

    def _on_pad_selected(self, row: int) -> None:
        if row < 0 or row >= p.NUM_PADS:
            return
        if row != self.current_pad:
            self.current_pad = row
            self._load_pad_to_ui()

    def _on_pad_fields_changed(self, *_args) -> None:
        sc = self.scenes[self.current_scene]
        pad = sc.pads[self.current_pad]
        pad.midi_channel = int(self.pad_ch.currentData())
        pad.assign_type = int(self.pad_assign.currentData())
        pad.switch_type = int(self.pad_switch.currentData())
        pad.roll_flam = 1 if self.pad_roll.isChecked() else 0
        pad.cc_off = int(self.pad_off.value())
        pad.cc_on = int(self.pad_on.value())
        pad.numbers = [int(sp.value()) for sp in self.pad_numbers]
        mode = "note" if pad.assign_type == p.ASSIGN_NOTE else "cc"
        for sp in self.pad_numbers:
            sp.set_mode(mode)
        item = self.pad_list.item(self.current_pad)
        if item is not None:
            item.setText(self._pad_item_text(self.current_pad, pad))
        self.pad_hint.setText(self._pad_hint_text(pad))
        self._refresh_art()

    def _on_global_fields_changed(self, *_args) -> None:
        self.global_.midi_channel = int(self.g_ch.value()) - 1
        self.global_.velocity_curve = int(self.g_curve.currentData())
        self.global_.const_velocity = int(self.g_const.value())
        self.g_const.setEnabled(self.global_.velocity_curve == 3)

    # ==================================================================================
    # Device operations
    # ==================================================================================

    def _receive_all(self, confirm: bool = True) -> None:
        s = self._require_session()
        if s is None:
            return
        if confirm and not self._confirm(
                "Read all", "Read global and all 4 scenes from the device?\nThe device will switch scenes while reading."):
            return

        def work():
            g = s.read_global()
            scenes = s.read_scene_set(restore=self.current_scene)
            return g, scenes

        res = self._busy("Reading from device", work)
        if res is None:
            return
        self.global_, self.scenes = res
        self._refresh_all_ui()
        self._log(tr("Read from device: global + 4 scenes (%s)") % ", ".join(repr(x.name) for x in self.scenes))
        self._status(tr("Data read from nanoPAD"))

    def _read_slot(self, index: int) -> None:
        s = self._require_session()
        if s is None:
            return

        def work():
            s.change_scene(index)
            return s.read_scene()

        sc = self._busy("Reading scene", work)
        if sc is None:
            return
        self.scenes[index] = sc
        self.current_scene = index
        self.current_pad = min(self.current_pad, p.NUM_PADS - 1)
        self._refresh_all_ui()
        self._log(tr("Scene %d read from device: %r") % (index + 1, sc.name))
        self._status(tr("Scene %d read") % (index + 1))

    def _write_current_scene(self) -> None:
        s = self._require_session()
        if s is None:
            return
        index = self.current_scene
        sc = self.scenes[index]
        if not self._confirm("Write scene", tr(
                "Write scene %d «%s» to the device?\n\nThe device's current scene will be replaced with the "
                "editor data, then stored into slot %d.") % (index + 1, sc.name, index)):
            return

        def work():
            s.write_scene_to_slot(sc, index)
            back = s.read_scene()
            return back.to_bytes() == sc.to_bytes()

        ok = self._busy("Writing scene", work)
        if ok is None:
            return
        self._log(tr("Scene %d written to device%s") % (
            index + 1, tr(" (read-back verification: matches)") if ok else tr(" (WARNING: read-back mismatch)")))
        self._status(tr("Scene %d written%s") % (index + 1, "" if ok else tr(" (please check)")))

    def _write_all(self) -> None:
        s = self._require_session()
        if s is None:
            return
        if not self._confirm("Write everything", "Write global and all 4 scenes to the nanoPAD?\n\n"
                             "Data in the device's internal memory (scene slots 0..3 and global) will be overwritten."):
            return

        def work():
            s.write_global(self.global_)
            s.write_scene_set(self.scenes, restore=0)

        if self._busy("Write to device", work) is None:
            return
        self.current_scene = 0
        self._refresh_all_ui()
        self._log(tr("Written to device: global and scenes 0..3."))
        self._status(tr("All settings written to nanoPAD"))

    def _read_global(self) -> None:
        s = self._require_session()
        if s is None:
            return
        g = self._busy("Read global", s.read_global)
        if g is None:
            return
        self.global_ = g
        self._load_global_to_ui()
        self._log(tr("Read global: channel %d, curve %d, const %d") % (
            g.midi_channel + 1, g.velocity_curve, g.const_velocity))
        self._status(tr("Global read"))

    def _write_global(self) -> None:
        s = self._require_session()
        if s is None:
            return
        if not self._confirm("Write global", "Write the global settings to the nanoPAD?"):
            return
        if self._busy("Writing global", lambda: s.write_global(self.global_)) is None:
            return
        self._log(tr("Global written to device."))
        self._status(tr("Global written"))

    # ==================================================================================
    # Files
    # ==================================================================================

    def _open_dialog(self, title: str, filter_key: str) -> str:
        path, _ = QFileDialog.getOpenFileName(self, tr(title), "", "%s;;%s" % (tr(filter_key), tr("All files (*)")))
        return path

    def _save_dialog(self, title: str, default_name: str, filter_key: str) -> str:
        path, _ = QFileDialog.getSaveFileName(self, tr(title), default_name,
                                               "%s;;%s" % (tr(filter_key), tr("All files (*)")))
        return path

    def _on_new(self) -> None:
        self.scenes = ops.default_scenes()
        self.global_ = ops.default_global()
        self.current_scene = 0
        self.current_pad = 0
        self._refresh_all_ui()
        self._log(tr("New default scene set loaded (in the editor)."))

    def _on_open_backup(self) -> None:
        path = self._open_dialog("Open backup file", "nanoPAD backup (*.json)")
        if not path:
            return
        try:
            scenes, g = ops.load_backup(path)
        except Exception as e:
            QMessageBox.warning(self, tr("Open backup"), str(e))
            return
        self.scenes, self.global_ = scenes, g
        self.current_scene = 0
        self._refresh_all_ui()
        self._log(tr("Backup opened: %s") % path)

    def _on_save_backup(self) -> None:
        path = self._save_dialog("Save backup file", "nanopad-backup.json", "nanoPAD backup (*.json)")
        if not path:
            return
        try:
            ops.save_backup(path, self.scenes, self.global_)
        except Exception as e:
            QMessageBox.warning(self, tr("Save backup"), str(e))
            return
        self._log(tr("Backup saved: %s") % path)

    def _on_open_set(self) -> None:
        path = self._open_dialog("Open scene set file", "KORG Kontrol Editor Scene Set (*.nanopad_set)")
        if not path:
            return
        try:
            scenes = containers_mod.load_scene_set_file(path)
        except Exception as e:
            QMessageBox.warning(self, tr("Open .nanopad_set"), str(e))
            return
        self.scenes = scenes
        self.current_scene = 0
        self._refresh_all_ui()
        self._log(tr("Scene set opened: %s") % path)

    def _on_save_set(self) -> None:
        path = self._save_dialog("Save scene set file", "nanopad_set.nanopad_set", "KORG Kontrol Editor Scene Set (*.nanopad_set)")
        if not path:
            return
        try:
            containers_mod.save_scene_set_file(path, self.scenes)
        except Exception as e:
            QMessageBox.warning(self, tr("Save .nanopad_set"), str(e))
            return
        self._log(tr("Saved: %s") % path)

    def _on_open_glob(self) -> None:
        path = self._open_dialog("Open global file", "KORG Kontrol Editor Global (*.nanopad_glob)")
        if not path:
            return
        try:
            self.global_ = containers_mod.load_global_file(path)
        except Exception as e:
            QMessageBox.warning(self, tr("Open .nanopad_glob"), str(e))
            return
        self._load_global_to_ui()
        self._log(tr("Global opened: %s") % path)

    def _on_save_glob(self) -> None:
        path = self._save_dialog("Save global file", "nanopad_glob.nanopad_glob", "KORG Kontrol Editor Global (*.nanopad_glob)")
        if not path:
            return
        try:
            containers_mod.save_global_file(path, self.global_)
        except Exception as e:
            QMessageBox.warning(self, tr("Save .nanopad_glob"), str(e))
            return
        self._log(tr("Saved: %s") % path)

    def _on_save_syx_scene(self) -> None:
        path = self._save_dialog("Save SysEx dump", "scene-dump.syx", "SysEx dump (*.syx)")
        if not path:
            return
        ch = self.session.channel if self.connected and self.session else 0
        data = p.scene_dump_message(ch, self.scenes[self.current_scene].to_bytes())
        Path(path).write_bytes(data)
        self._log(tr("Saved .syx scene dump (%d bytes): %s") % (len(data), path))

    def _on_save_syx_global(self) -> None:
        path = self._save_dialog("Save SysEx dump", "global-dump.syx", "SysEx dump (*.syx)")
        if not path:
            return
        ch = self.session.channel if self.connected and self.session else 0
        data = p.global_dump_message(ch, self.global_.to_bytes())
        Path(path).write_bytes(data)
        self._log(tr("Saved .syx global dump (%d bytes): %s") % (len(data), path))

    # ==================================================================================
    # Tools
    # ==================================================================================

    def _on_transpose(self) -> None:
        semitones = int(self.transpose_spin.value())
        if semitones == 0:
            self._status(tr("Transpose: 0 semitones — nothing changed"))
            return
        new, changed = ops.transpose_scene(self.scenes[self.current_scene], semitones)
        self.scenes[self.current_scene] = new
        self._load_scene_to_ui()
        self._log(tr("Scene %d transposed by %+d semitones (notes changed: %d)") % (
            self.current_scene + 1, semitones, changed))
        self._status(tr("Transposed by %+d semitones (changed %d notes)") % (semitones, changed))

    def _on_chromatic(self) -> None:
        start = int(self.chromatic_spin.value())
        new, changed = ops.chromatic_layout(self.scenes[self.current_scene], start)
        self.scenes[self.current_scene] = new
        self._load_scene_to_ui()
        self._log(tr("Scene %d: chromatic layout from %s (%d), pads changed: %d") % (
            self.current_scene + 1, self._note_label(start), start, changed))
        self._status(tr("Chromatic layout applied"))

    def _on_copy_scene(self) -> None:
        src = int(self.copy_from_combo.currentData())
        if src == self.current_scene:
            self._status(tr("Source and destination are the same"))
            return
        self.scenes[self.current_scene] = ops.copy_scene(self.scenes[src])
        self._refresh_scene_buttons()
        self._load_scene_to_ui()
        self._log(tr("Scene %d replaced with a copy of scene %d") % (self.current_scene + 1, src + 1))

    def _on_reset_scene(self) -> None:
        if not self._confirm("Reset scene", "Reset current scene %d to the default one?" % (self.current_scene + 1)):
            return
        self.scenes[self.current_scene] = ops.default_scenes()[self.current_scene]
        self._refresh_scene_buttons()
        self._load_scene_to_ui()
        self._log(tr("Scene %d reset to default.") % (self.current_scene + 1))

    # ==================================================================================
    # Monitor
    # ==================================================================================

    def _update_monitor_status(self) -> None:
        if not hasattr(self, "monitor_status"):
            return
        if not self.connected:
            self.monitor_status.setText(tr("Not connected — connect to the nanoPAD to start monitoring."))
        elif self.monitor_on:
            self.monitor_status.setText(tr("Listening… play pads or move the X-Y pad."))
        else:
            self.monitor_status.setText(tr("Monitoring is off — click “Start monitoring”."))

    def _on_tab_changed(self, index: int) -> None:
        if (index == getattr(self, "_monitor_tab_index", -1) and self.connected and not self.monitor_on
                and hasattr(self, "monitor_btn")):
            self.monitor_btn.setChecked(True)

    def _toggle_monitor(self, on: bool) -> None:
        self.monitor_on = bool(on)
        self.monitor_btn.setText(tr("Stop monitoring") if on else tr("Start monitoring"))
        if on:
            if not self.connected or self.transport is None:
                self.monitor_btn.setChecked(False)
                self._update_monitor_status()
                QMessageBox.information(self, tr("Monitor"), tr("Connect to the nanoPAD first."))
                return
            self._monitor_start = time.time()
            self._monitor_timer.start()
        else:
            self._monitor_timer.stop()
        self._update_monitor_status()

    def _monitor_poll(self) -> None:
        if not self.monitor_on or self.transport is None:
            return
        try:
            msgs = self.transport.poll(0.0)
        except Exception as e:  # noqa: BLE001
            self.monitor_edit.appendPlainText(tr("error: %r") % (e,))
            self.monitor_btn.setChecked(False)
            return
        for raw in msgs:
            m = p.parse_sysex(raw)
            if m is not None:
                kind = m.kind
                extra = " scene=%s" % m.scene if kind == "scene_change" else ""
            elif raw and raw[0] < 0xF0:
                status = raw[0]
                kind = {0x80: tr("Note Off"), 0x90: tr("Note On"), 0xB0: tr("Control Change"),
                        0xE0: tr("Pitch Bend")}.get(status & 0xF0, "MIDI")
                extra = " ch=%d" % ((status & 0x0F) + 1)
            else:
                kind, extra = tr("raw"), ""
            self.monitor_edit.appendPlainText("%8.3f  %-14s%s  %s" % (
                time.time() - self._monitor_start, kind, extra, raw.hex(" ")))
            self.monitor_edit.moveCursor(QTextCursor.End)

    # ==================================================================================
    # Misc
    # ==================================================================================

    def _on_about(self) -> None:
        QMessageBox.about(self, tr("About"), tr("about_text") % (APP_TITLE, APP_VERSION))

    def closeEvent(self, event):
        if getattr(self, "_monitor_timer", None) is not None:
            self._monitor_timer.stop()
        if self.session is not None:
            try:
                self.session.close()
            except Exception:
                pass
        super().closeEvent(event)


def build_app(argv: list[str] | None = None) -> QApplication:
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv or sys.argv)
    app.setOrganizationName(APP_TITLE)
    app.setApplicationName(APP_TITLE)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle(QStyleFactory.create("Fusion"))
    palette = app.palette()
    palette.setColor(QPalette.Window, QColor("#0b1219"))
    palette.setColor(QPalette.WindowText, QColor("#e8f1f8"))
    palette.setColor(QPalette.Base, QColor("#07111a"))
    palette.setColor(QPalette.AlternateBase, QColor("#12202c"))
    palette.setColor(QPalette.Text, QColor("#e8f1f8"))
    palette.setColor(QPalette.Button, QColor("#1b2f40"))
    palette.setColor(QPalette.ButtonText, QColor("#dce8f2"))
    palette.setColor(QPalette.Highlight, QColor("#3b82f6"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ToolTipBase, QColor("#0a141d"))
    palette.setColor(QPalette.ToolTipText, QColor("#e8f1f8"))
    app.setPalette(palette)
    font = QFont("Segoe UI")
    font.setPointSizeF(9.0)
    app.setFont(font)
    app.setStyleSheet(STYLE)
    return app


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=APP_TITLE)
    ap.add_argument("--in-port", default=None, help="MIDI IN port name")
    ap.add_argument("--out-port", default=None, help="MIDI OUT port name")
    ap.add_argument("--connect", action="store_true", help="connect to the nanoPAD on startup")
    ap.add_argument("--lang", choices=list(LANGUAGES), default="en", help="initial UI language")
    ap.add_argument("--tab", type=int, choices=[0, 1, 2, 3], default=0, help="initial tab index")
    ap.add_argument("--screenshot", default=None, help="save a window screenshot and exit")
    ap.add_argument("--screenshot-delay", type=int, default=1500, help="milliseconds before the screenshot")
    args = ap.parse_args(argv)

    set_language(args.lang)
    app = build_app(sys.argv)
    window = MainWindow(in_port=args.in_port, out_port=args.out_port)
    window.show()
    if args.tab:
        window.tabs.setCurrentIndex(args.tab)

    if args.connect:
        QTimer.singleShot(300, lambda: window._connect(auto_receive=True))

    if args.screenshot:
        def grab():
            window.grab().save(args.screenshot)
            print("Screenshot saved:", args.screenshot)
            window.close()
            app.quit()
        QTimer.singleShot(args.screenshot_delay, grab)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
