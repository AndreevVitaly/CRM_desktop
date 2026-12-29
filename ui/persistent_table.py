"""Tables whose column order is remembered between application launches."""

from PyQt6.QtCore import QEvent, QSettings
from PyQt6.QtWidgets import QHeaderView, QTableWidget as _QTableWidget
from ui.styles import get_colors


class _SeparatedHeader(QHeaderView):
    pass


class QTableWidget(_QTableWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setHorizontalHeader(_SeparatedHeader(self.horizontalHeader().orientation(), self))

    def _style_column_header(self):
        colors = get_colors()
        style = (
            "QHeaderView::section {"
            f"background-color: {colors['table_header_bg']};"
            f"color: {colors['text_muted']};"
            f"border-right: 1px solid {colors['line']};"
            f"border-bottom: 1px solid {colors['line']};"
            "padding: 6px 8px; }"
        )
        if self.horizontalHeader().styleSheet() != style:
            self.horizontalHeader().setStyleSheet(style)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and getattr(self, "_column_order_ready", False):
            self._style_column_header()

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_column_order_ready", False):
            self._style_column_header()
            return
        self._column_order_ready = True
        self._style_column_header()
        if self.property("fixedCalendarColumns"):
            return
        header = self.horizontalHeader()
        header.setSectionsMovable(True)
        # ResizeToContents keeps narrow headers (for example "Пол") at the
        # edge of a resize handle. Make every section wide enough to grab.
        header.setMinimumSectionSize(96)
        for section in range(self.columnCount()):
            mode = header.sectionResizeMode(section)
            if mode in (
                QHeaderView.ResizeMode.Fixed,
                QHeaderView.ResizeMode.Stretch,
                QHeaderView.ResizeMode.ResizeToContents,
            ):
                minimum_width = 96 if mode == QHeaderView.ResizeMode.Fixed else 120
                width = max(header.sectionSize(section), header.sectionSizeHint(section), minimum_width)
                if mode == QHeaderView.ResizeMode.Stretch:
                    width = min(max(width, 240), 360)
                header.setSectionResizeMode(section, QHeaderView.ResizeMode.Interactive)
                header.resizeSection(section, width)
        owner = self.parent()
        name = self.objectName()
        while owner is not None:
            if not name:
                name = next(
                    (key for key, value in vars(owner).items() if value is self), ""
                )
            if hasattr(owner, "user"):
                break
            owner = owner.parent()
        user_id = getattr(getattr(owner, "user", None), "id", "shared")
        owner_type = type(owner) if owner is not None else type(self)
        labels = "|".join(
            self.horizontalHeaderItem(i).text() if self.horizontalHeaderItem(i) else str(i)
            for i in range(self.columnCount())
        )
        self._column_order_key = (
            f"tables/{user_id}/{owner_type.__module__}.{owner_type.__name__}/"
            f"{name or labels}/column_order"
        )
        saved = QSettings("PULSAR", "PULSAR").value(self._column_order_key)
        try:
            order = [int(value) for value in saved] if isinstance(saved, list) else []
        except (TypeError, ValueError):
            order = []
        if sorted(order) == list(range(self.columnCount())):
            for visual, logical in enumerate(order):
                header.moveSection(header.visualIndex(logical), visual)
        saved_sizes = QSettings("PULSAR", "PULSAR").value(
            self._column_order_key.replace("/column_order", "/column_sizes")
        )
        try:
            sizes = [int(value) for value in saved_sizes] if isinstance(saved_sizes, list) else []
        except (TypeError, ValueError):
            sizes = []
        if len(sizes) == self.columnCount():
            for logical, width in enumerate(sizes):
                if width >= header.minimumSectionSize():
                    header.resizeSection(logical, width)
        header.sectionMoved.connect(self._save_column_order)
        header.sectionResized.connect(self._save_column_sizes)

    def _save_column_order(self, *_):
        header = self.horizontalHeader()
        order = [header.logicalIndex(i) for i in range(self.columnCount())]
        QSettings("PULSAR", "PULSAR").setValue(self._column_order_key, order)

    def _save_column_sizes(self, *_):
        header = self.horizontalHeader()
        sizes = [header.sectionSize(i) for i in range(self.columnCount())]
        key = self._column_order_key.replace("/column_order", "/column_sizes")
        QSettings("PULSAR", "PULSAR").setValue(key, sizes)
