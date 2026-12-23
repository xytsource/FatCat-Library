import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QMessageBox


class Actions:
    def selected_ids(self):
        return [
            item.data(Qt.ItemDataRole.UserRole)
            for item in sorted(self.shelf.selectedItems(), key=self.shelf.row)
        ]

    def selection_count(self):
        n = len(self.shelf.selectedIndexes())
        if n > 1:
            self.count.setText(self.t("selected").format(n))
        else:
            total = self.shelf.count()
            self.count.setText(f"{total} {self.t('book' if total == 1 else 'books')}")

    def record(self, kind, values):
        self.undo_log.append((kind, values))
        self.undo_log = self.undo_log[-20:]

    def undo(self):
        if not self.undo_log:
            return
        kind, data = self.undo_log[-1]
        try:
            if kind == "move":
                with self.lib.db:
                    self.lib.db.executemany(
                        "UPDATE books SET collection=?,color=? WHERE id=?", data
                    )
            elif kind == "order":
                self.lib.set_sequence(data)
            elif kind == "metadata":
                self.lib.update(data[0], **data[1])
            else:
                self.lib.recycle(data, kind == "recover")
        except (sqlite3.Error, ValueError):
            self.alert(self.t("failed"))
            return
        self.undo_log.pop()
        self.refresh()
        self.status.setText(self.t("undone"))

    def move_books(self, ids, cid):
        if ids:
            self.record("move", self.lib.relocate(ids, cid))
            self.refresh()
            self.status.setText(self.t("can_undo"))

    def move(self, bid, cid):
        self.move_books([bid], cid)

    def recycle_books(self, ids, remove=True):
        if not ids:
            return
        self.lib.recycle(ids, remove)
        self.record("trash" if remove else "recover", ids)
        self.refresh()
        self.status.setText(self.t("can_undo"))

    def rearrange(self, ids, target):
        if self.order != "manual" or target in ids or not ids:
            return
        old = self.lib.sequence()
        selected = set(ids)
        seq = [bid for bid in old if bid not in selected]
        index = seq.index(target) if target in seq else len(seq)
        seq[index:index] = [bid for bid in old if bid in selected]
        if old != seq:
            self.lib.set_sequence(seq)
            self.record("order", old)
            pos = self.shelf.verticalScrollBar().value()
            self.refresh()
            self.shelf.doItemsLayout()
            self.shelf.verticalScrollBar().setValue(pos)

    def show_trash(self):
        self.select_scope("trash")

    def purge(self, ids):
        if self.job or not ids:
            self.status.setText(self.t("busy"))
            return
        if (
            QMessageBox.question(
                self,
                self.t("purge"),
                self.t("confirm_purge").format(len(ids)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.undo_log.clear()
        try:
            for bid in ids:
                if self.lib.db.execute(
                    "SELECT 1 FROM trash WHERE book=?", (bid,)
                ).fetchone():
                    self.lib.delete(bid)
        except (ValueError, sqlite3.Error, OSError):
            self.alert(self.t("failed"))
        self.cache.clear()
        self.refresh()

    def group_menu(self, ids, pos):
        menu = QMenu(self)
        if self.scope == "trash":
            menu.addAction(self.t("recover"), lambda: self.recycle_books(ids, False))
            menu.addSeparator()
            menu.addAction(self.t("purge"), lambda: self.purge(ids))
        else:
            move = menu.addMenu(self.t("move"))
            move.addAction(self.t("no_collection"), lambda: self.move_books(ids, None))
            for c in self.lib.collections():
                move.addAction(
                    c["name"].replace("&", "&&"),
                    lambda checked=False, cid=c["id"]: self.move_books(ids, cid),
                )
            menu.addSeparator()
            menu.addAction(self.t("to_trash"), lambda: self.recycle_books(ids))
        menu.exec(self.shelf.viewport().mapToGlobal(pos))
        menu.deleteLater()
