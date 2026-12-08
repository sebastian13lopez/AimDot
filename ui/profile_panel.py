"""Panel de perfiles: lista, gestión y compartir."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.controller import AppController, ProfileError
from core.profiles import Profile
from overlay.renderer import render_crosshair
from core.sharing import (
    PREFIX,
    ShareError,
    decode_code,
    encode_code,
    export_file,
    import_file,
    safe_filename,
    uses_image,
)

_IMAGE_NOTE = "La imagen PNG propia no se incluye: quien lo importe tendrá que elegir la suya."


class ProfilePanel(QWidget):
    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._refreshing = False

        title = QLabel("PERFILES")
        title.setObjectName("cardTitle")
        self.list = QListWidget()
        self.list.setIconSize(QSize(28, 28))

        self.new_button = QPushButton("Nuevo")
        self.duplicate_button = QPushButton("Duplicar")
        self.rename_button = QPushButton("Renombrar")
        self.delete_button = QPushButton("Eliminar")
        self.delete_button.setObjectName("danger")

        share_menu = QMenu(self)
        share_menu.addAction("Copiar código AIMDOT-…", self._copy_code)
        share_menu.addAction("Exportar a archivo .json…", self._export_file)
        self.share_button = QPushButton("Compartir")
        self.share_button.setMenu(share_menu)

        import_menu = QMenu(self)
        import_menu.addAction("Pegar código AIMDOT-…", self._import_code)
        import_menu.addAction("Desde archivo .json…", self._import_file)
        self.import_button = QPushButton("Importar")
        self.import_button.setMenu(import_menu)

        grid = QGridLayout()
        grid.addWidget(self.new_button, 0, 0)
        grid.addWidget(self.duplicate_button, 0, 1)
        grid.addWidget(self.rename_button, 1, 0)
        grid.addWidget(self.delete_button, 1, 1)
        grid.addWidget(self.share_button, 2, 0)
        grid.addWidget(self.import_button, 2, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(title)
        layout.addWidget(self.list, 1)
        layout.addLayout(grid)

        self.list.currentRowChanged.connect(self._on_row_changed)
        self.list.itemDoubleClicked.connect(lambda _item: self._rename())
        self.new_button.clicked.connect(self._new)
        self.duplicate_button.clicked.connect(
            lambda: self._run(self._controller.duplicate_profile, self._controller.active_index)
        )
        self.rename_button.clicked.connect(self._rename)
        self.delete_button.clicked.connect(self._delete)
        controller.profiles_changed.connect(self.refresh)
        controller.active_crosshair_changed.connect(self._update_active_icon)
        self.refresh()

    def refresh(self) -> None:
        """Vuelve a dibujar la lista a partir del estado del controlador."""
        self._refreshing = True
        try:
            self.list.clear()
            for profile in self._controller.profiles:
                item = QListWidgetItem(self._thumbnail(profile), profile.name)
                self.list.addItem(item)
            self.list.setCurrentRow(self._controller.active_index)
        finally:
            self._refreshing = False
        self.delete_button.setEnabled(len(self._controller.profiles) > 1)

    def _thumbnail(self, profile: Profile) -> QIcon:
        """Miniatura de la mirilla del perfil, centrada en un cuadro de 28 px."""
        settings = profile.crosshair
        image = render_crosshair(settings, self._controller.images.load(settings.image_name))
        side = 28 * 2
        canvas = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
        canvas.fill(Qt.GlobalColor.transparent)
        if image.width() > side:
            image = image.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        painter = QPainter(canvas)
        painter.setOpacity(settings.opacity)
        painter.drawImage((side - image.width()) // 2, (side - image.height()) // 2, image)
        painter.end()
        pixmap = QPixmap.fromImage(canvas)
        pixmap.setDevicePixelRatio(2)
        return QIcon(pixmap)

    def _update_active_icon(self, _settings: object) -> None:
        item = self.list.item(self._controller.active_index)
        if item is not None:
            item.setIcon(self._thumbnail(self._controller.config.active_profile))

    # ----- Acciones -----

    def _on_row_changed(self, row: int) -> None:
        if not self._refreshing and row >= 0:
            self._controller.select_profile(row)

    def _active(self) -> Profile:
        return self._controller.profiles[self._controller.active_index]

    def _run(self, action, *args) -> bool:  # noqa: ANN001
        """Ejecuta una operación y muestra el error si no está permitida."""
        try:
            action(*args)
        except (ProfileError, ShareError) as error:
            QMessageBox.warning(self, "AimDot", str(error))
            return False
        return True

    def _ask_name(self, title: str, current: str) -> str | None:
        name, ok = QInputDialog.getText(self, title, "Nombre del perfil:", QLineEdit.EchoMode.Normal, current)
        return name if ok else None

    def _new(self) -> None:
        name = self._ask_name("Nuevo perfil", "Nuevo perfil")
        if name is not None:
            self._run(self._controller.create_profile, name)

    def _rename(self) -> None:
        index = self._controller.active_index
        name = self._ask_name("Renombrar perfil", self._active().name)
        if name is not None:
            self._run(self._controller.rename_profile, index, name)

    def _delete(self) -> None:
        index = self._controller.active_index
        answer = QMessageBox.question(
            self,
            "Eliminar perfil",
            f"¿Eliminar el perfil «{self._active().name}»? No se puede deshacer.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._run(self._controller.delete_profile, index)

    def _copy_code(self) -> None:
        profile = self._active()
        code = encode_code(profile)
        QApplication.clipboard().setText(code)
        box = QMessageBox(self)
        box.setWindowTitle("Compartir perfil")
        box.setText(f"Código de «{profile.name}» copiado al portapapeles:")
        box.setInformativeText(code + (f"\n\n{_IMAGE_NOTE}" if uses_image(profile) else ""))
        box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.exec()

    def _export_file(self) -> None:
        profile = self._active()
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar perfil", f"{safe_filename(profile.name)}.json", "Perfil de AimDot (*.json)"
        )
        if path and self._run(export_file, profile, Path(path)) and uses_image(profile):
            QMessageBox.information(self, "AimDot", _IMAGE_NOTE)

    def _import_code(self) -> None:
        clipboard = QApplication.clipboard().text().strip()
        suggested = clipboard if clipboard.upper().startswith(PREFIX) else ""
        code, ok = QInputDialog.getText(
            self, "Importar perfil", "Pega el código AIMDOT-…:", QLineEdit.EchoMode.Normal, suggested
        )
        if ok:
            self._run(lambda: self._controller.add_profile(decode_code(code)))

    def _import_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar perfil", "", "Perfil de AimDot (*.json *.txt)"
        )
        if path:
            self._run(lambda: self._controller.add_profile(import_file(Path(path))))
