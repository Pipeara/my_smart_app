# src/core/app_state.py

import logging
from typing import Dict, Any
from src.camera.abstract_camera import AbstractCamera

class AppStateManager:
    """
    Gestiona el estado global de la aplicación, incluyendo todas las cámaras activas.
    """
    _instance = None
    _cameras: Dict[str, AbstractCamera] = {}
    _logger = logging.getLogger(__name__)

    def __new__(cls):
        """Implementa el patrón Singleton para asegurar una única instancia."""
        if cls._instance is None:
            cls._instance = super(AppStateManager, cls).__new__(cls)
        return cls._instance

    def add_camera(self, camera: AbstractCamera) -> None:
        """Añade una cámara al gestor de estado."""
        if camera.identifier in self._cameras:
            self._logger.warning(f"Cámara con ID '{camera.identifier}' ya existe. Sobrescribiendo.")
            self.stop_camera(camera.identifier) # Detiene la cámara existente antes de sobrescribir

        self._cameras[camera.identifier] = camera
        self._logger.info(f"Cámara '{camera.name}' ({camera.identifier}) añadida al estado.")

    def get_camera(self, identifier: str) -> AbstractCamera | None:
        """Devuelve una cámara por su identificador."""
        return self._cameras.get(identifier)

    def get_all_cameras(self) -> Dict[str, AbstractCamera]:
        """Devuelve un diccionario de todas las cámaras activas."""
        return self._cameras

    def remove_camera(self, identifier: str) -> bool:
        """Elimina una cámara por su identificador y la detiene."""
        if identifier in self._cameras:
            camera = self._cameras.pop(identifier)
            camera.stop_camera()
            self._logger.info(f"Cámara '{camera.name}' ({identifier}) eliminada y detenida.")
            return True
        self._logger.warning(f"Intento de eliminar cámara con ID '{identifier}' que no existe.")
        return False

    def start_camera(self, identifier: str) -> bool:
        """Inicia una cámara específica."""
        camera = self.get_camera(identifier)
        if camera:
            self._logger.info(f"Iniciando cámara '{camera.name}' ({identifier})...")
            camera.start_camera()
            return True
        self._logger.warning(f"No se encontró la cámara con ID '{identifier}' para iniciar.")
        return False

    def stop_camera(self, identifier: str) -> bool:
        """Detiene una cámara específica."""
        camera = self.get_camera(identifier)
        if camera:
            self._logger.info(f"Deteniendo cámara '{camera.name}' ({identifier})...")
            camera.stop_camera()
            return True
        self._logger.warning(f"No se encontró la cámara con ID '{identifier}' para detener.")
        return False

    def stop_all_cameras(self) -> None:
        """Detiene todas las cámaras activas."""
        self._logger.info("Deteniendo todas las cámaras...")
        for identifier in list(self._cameras.keys()): # Iterar sobre una copia para permitir eliminación
            self.stop_camera(identifier)
        self._logger.info("Todas las cámaras detenidas.")

# Instancia global del gestor de estado
app_state_manager = AppStateManager()
