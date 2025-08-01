#src/camera/abstract_camera.py

import logging
from abc import ABC, abstractmethod
from typing import Any, Tuple

class AbstractCamera(ABC):
    """
    Clase base abstracta para todas las implementaciones de cámaras.
    Define la interfaz mínima que debe tener una cámara.
    """
    def __init__(self, identifier: str, config: dict[str, Any], name: str | None = None) -> None:
        self.identifier = identifier
        self.config = config
        self.name = name if name else identifier
        self._logger = logging.getLogger(f"{__name__}.{identifier}")
        self._connected = False
        self._resolution: Tuple[int, int] = (0, 0)
        self._fps: int = 0

    @property
    def connected(self) -> bool:
        """Indica si la cámara está conectada y transmitiendo."""
        return self._connected

    @connected.setter
    def connected(self, value: bool) -> None:
        self._connected = value

    @property
    def resolution(self) -> Tuple[int, int]:
        """Devuelve la resolución del stream de la cámara (ancho, alto)."""
        return self._resolution

    @resolution.setter
    def resolution(self, value: Tuple[int, int]) -> None:
        self._resolution = value

    @property
    def fps(self) -> int:
        """Devuelve los fotogramas por segundo (FPS) del stream de la cámara."""
        return self._fps

    @fps.setter
    def fps(self, value: int) -> None:
        self._fps = value

    @abstractmethod
    def start_camera(self) -> None:
        """Inicia la captura de fotogramas de la cámara."""
        pass

    @abstractmethod
    def stop_camera(self) -> None:
        """Detiene la captura de fotogramas de la cámara."""
        pass

    @abstractmethod
    def get_latest_frame_bytes(self) -> bytes | None:
        """Devuelve el último fotograma capturado como bytes JPEG."""
        pass

    @abstractmethod
    def get_stream_url(self) -> str:
        """Devuelve la URL del stream MJPEG para el frontend."""
        pass
