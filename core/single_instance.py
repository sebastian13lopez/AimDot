"""Instancia única: si AimDot ya está abierto, la segunda copia lo muestra y sale.

Evita dos mirillas superpuestas y que los atajos choquen entre sí. La clave
depende de la carpeta de configuración, así que cada configuración tiene su
propia instancia.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

_TIMEOUT_MS = 500


def instance_key(config_dir: Path) -> str:
    digest = hashlib.sha256(str(config_dir).lower().encode("utf-8")).hexdigest()[:16]
    return f"AimDot-{digest}"


class SingleInstance(QObject):
    activated = Signal()  # Otra copia pidió mostrar la ventana

    def __init__(self, key: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._key = key
        self._server: QLocalServer | None = None

    def notify_running(self) -> bool:
        """True si ya había una copia abierta (y se le pidió mostrarse)."""
        socket = QLocalSocket()
        socket.connectToServer(self._key)
        if not socket.waitForConnected(_TIMEOUT_MS):
            return False
        socket.write(b"show")
        socket.waitForBytesWritten(_TIMEOUT_MS)
        socket.disconnectFromServer()
        return True

    def listen(self) -> None:
        self._server = QLocalServer(self)
        if not self._server.listen(self._key):
            QLocalServer.removeServer(self._key)  # Restos de un cierre forzado
            self._server.listen(self._key)
        self._server.newConnection.connect(self._on_connection)

    def _on_connection(self) -> None:
        assert self._server is not None
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.disconnected.connect(socket.deleteLater)
            socket.disconnectFromServer()
        self.activated.emit()
