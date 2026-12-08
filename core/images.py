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
