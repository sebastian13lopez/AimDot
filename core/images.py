"""Imágenes PNG propias: se copian a la carpeta de AimDot y se guardan en caché."""

from __future__ import annotations

import hashlib
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImage, QImageReader

MAX_SIDE = 1024
_MAX_BYTES = 5_000_000


class ImageError(Exception):
    """El archivo elegido no sirve como mirilla (el mensaje es para el usuario)."""


def _decode_png(data: bytes) -> QImage:
    """Comprueba formato y dimensiones antes de decodificar."""
    buffer = QBuffer()
    buffer.setData(QByteArray(data))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer)
    reader.setDecideFormatFromContent(True)
    if bytes(reader.format()) != b"png":
        raise ImageError("El archivo no es una imagen PNG válida.")
    size = reader.size()
    if size.width() > MAX_SIDE or size.height() > MAX_SIDE:
        raise ImageError(f"La imagen no puede superar {MAX_SIDE}×{MAX_SIDE} píxeles.")
    image = reader.read()
    if image.isNull():
        raise ImageError("No se pudo leer la imagen: el archivo parece dañado.")
    return image


class ImageStore:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._cache: dict[str, QImage] = {}

    def import_image(self, source: Path) -> str:
        """Copia el PNG y devuelve el nombre con el que queda guardado."""
        try:
            if source.stat().st_size > _MAX_BYTES:
                raise ImageError("La imagen supera los 5 MB.")
            data = source.read_bytes()
            image = _decode_png(data)
            name = f"{hashlib.sha256(data).hexdigest()[:16]}.png"
            self.directory.mkdir(parents=True, exist_ok=True)
            (self.directory / name).write_bytes(data)
        except OSError as error:
            raise ImageError(f"No se pudo copiar la imagen: {error}") from error
        self._cache[name] = image
        return name

    def load(self, name: str) -> QImage | None:
        """Imagen guardada, o None si falta o está dañada."""
        if not name:
            return None
        if name not in self._cache:
            try:
                self._cache[name] = _decode_png((self.directory / name).read_bytes())
            except (OSError, ImageError):
                return None
        return self._cache[name]


# ----- Capturas de pantalla para el fondo de la vista previa -----

BACKGROUND_MAX_SIDE = 8192
_BACKGROUND_MAX_BYTES = 40_000_000
_BACKGROUND_FORMATS = {b"png", b"jpeg", b"jpg", b"bmp", b"webp"}
BACKGROUND_FILTER = "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)"


class BackgroundStore:
    """Guarda una sola captura propia (en JPG) para usarla como fondo."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._cached: tuple[str, QImage] | None = None

    def import_background(self, source: Path) -> str:
        """Copia la captura y devuelve su nombre. Borra la anterior."""
        try:
            if source.stat().st_size > _BACKGROUND_MAX_BYTES:
                raise ImageError("La imagen supera los 40 MB.")
            data = source.read_bytes()
        except OSError as error:
            raise ImageError(f"No se pudo leer la imagen: {error}") from error

        buffer = QBuffer()
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        reader = QImageReader(buffer)
        reader.setDecideFormatFromContent(True)
        if bytes(reader.format()) not in _BACKGROUND_FORMATS:
            raise ImageError("Formato no admitido. Usa una captura PNG, JPG, BMP o WebP.")
        size = reader.size()
        if size.width() > BACKGROUND_MAX_SIDE or size.height() > BACKGROUND_MAX_SIDE:
            raise ImageError(f"La imagen no puede superar {BACKGROUND_MAX_SIDE}×{BACKGROUND_MAX_SIDE} píxeles.")
        image = reader.read()
        if image.isNull():
            raise ImageError("No se pudo leer la imagen: el archivo parece dañado.")
        image = image.convertToFormat(QImage.Format.Format_RGB32)  # Sin transparencia

        name = f"{hashlib.sha256(data).hexdigest()[:16]}.jpg"
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            if not image.save(str(self.directory / name), "JPG", 92):
                raise OSError("no se pudo escribir el archivo")
            for old in self.directory.glob("*.jpg"):
                if old.name != name:
                    old.unlink(missing_ok=True)
        except OSError as error:
            raise ImageError(f"No se pudo guardar la imagen: {error}") from error
        self._cached = (name, image)
        return name

    def load(self, name: str) -> QImage | None:
        if not name:
            return None
        if self._cached is None or self._cached[0] != name:
            image = QImage(str(self.directory / name))
            if image.isNull():
                return None
            self._cached = (name, image)
        return self._cached[1]
