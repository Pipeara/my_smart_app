# src/camera/stream.py

import json
import logging
import os
import subprocess as sp
import time
from dataclasses import dataclass
from typing import Any

# Importar desde utils.helpers (eliminado escape_string)
# from src.utils.helpers import escape_string # Esta línea ha sido eliminada

# --- Constantes y Configuraciones (Simplificadas para el ejemplo) ---
# En una aplicación real, estas vendrían de un archivo `const.py` o similar.
CONFIG_HOST = "host"
CONFIG_PORT = "port"
CONFIG_PATH = "path"
CONFIG_USERNAME = "username"
CONFIG_PASSWORD = "password"
CONFIG_PROTOCOL = "protocol"
CONFIG_STREAM_FORMAT = "stream_format"
CONFIG_WIDTH = "width"
CONFIG_HEIGHT = "height"
CONFIG_FPS = "fps"
CONFIG_CODEC = "codec"
CONFIG_AUDIO_CODEC = "audio_codec"
CONFIG_HWACCEL_ARGS = "hwaccel_args"
CONFIG_INPUT_ARGS = "input_args"
CONFIG_VIDEO_FILTERS = "video_filters"
CONFIG_FFMPEG_LOGLEVEL = "ffmpeg_loglevel"
CONFIG_FFPROBE_LOGLEVEL = "ffprobe_loglevel"
CONFIG_RTSP_TRANSPORT = "rtsp_transport"
CONFIG_PIX_FMT = "pix_fmt"
CONFIG_RAW_COMMAND = "raw_command"
CONFIG_SUBSTREAM = "substream" # Para cámaras con sub-streams

DEFAULT_PROTOCOL = "rtsp"
DEFAULT_CODEC = "auto"
DEFAULT_AUDIO_CODEC = "auto"
DEFAULT_WIDTH = 0 # 0 indica que debe ser detectado por FFprobe
DEFAULT_HEIGHT = 0
DEFAULT_FPS = 0
DEFAULT_HWACCEL_ARGS = []
DEFAULT_INPUT_ARGS = []
DEFAULT_VIDEO_FILTERS = []
DEFAULT_FFMPEG_LOGLEVEL = "info"
DEFAULT_FFPROBE_LOGLEVEL = "error"
DEFAULT_RTSP_TRANSPORT = "tcp"
DEFAULT_PIX_FMT = "yuv420p"
DEFAULT_RAW_COMMAND = None

FFMPEG_PATH = "ffmpeg" # Ruta real al ejecutable de FFmpeg
FFPROBE_PATH = "ffprobe" # Ruta real al ejecutable de FFprobe

# Mapeo simplificado de formatos de stream a protocolos (como en Viseron)
STREAM_FORMAT_MAP = {
    "rtsp": {"protocol": "rtsp"},
    "http": {"protocol": "http"},
    "mjpeg": {"protocol": "http"}, # MJPEG a menudo usa HTTP
}

FFMPEG_LOGLEVELS = {
    "quiet": "quiet", "panic": "panic", "fatal": "fatal", "error": "error",
    "warning": "warning", "info": "info", "verbose": "verbose", "debug": "debug",
    "trace": "trace",
}

FFPROBE_LOGLEVELS = FFMPEG_LOGLEVELS # Suelen ser los mismos

# --- Clases de Excepción Personalizadas ---
class FFprobeError(Exception):
    """Excepción para errores de FFprobe."""

class FFprobeTimeout(Exception):
    """Excepción para timeout de FFprobe."""

class StreamInformationError(Exception):
    """Excepción cuando la información del stream es incompleta."""
    def __init__(self, width, height, fps, codec):
        self.message = (
            f"No se pudo obtener la información completa del stream. "
            f"Ancho: {width}, Alto: {height}, FPS: {fps}, Códec: {codec}"
        )
        super().__init__(self.message)

# --- FFprobe Simulator (para el ejemplo, en una app real usarías el ejecutable) ---
class FFprobeSimulator:
    """
    Simula la funcionalidad de FFprobe para obtener información del stream.
    En una aplicación real, esto ejecutaría el comando `ffprobe`.
    """
    def __init__(self, config: dict[str, Any], camera_identifier: str):
        self._logger = logging.getLogger(f"{__name__}.FFprobeSimulator.{camera_identifier}")
        self._config = config
        self._camera_identifier = camera_identifier

    def stream_information(self, stream_url: str, stream_config: dict[str, Any]) -> tuple[int, int, int, str, str | None]:
        """
        Simula la ejecución de ffprobe para obtener los detalles del stream.
        En una implementación real, esto ejecutaría un comando ffprobe -v quiet -print_format json -show_streams <stream_url>
        y parsearía la salida JSON.
        """
        self._logger.info(f"Simulando FFprobe para: {stream_url}")
        
        # Simula un pequeño retraso para la 'detección'
        time.sleep(0.1) 

        # Datos de ejemplo para la simulación.
        # En un caso real, esto provendría del análisis de la salida de FFprobe.
        simulated_width = 1280
        simulated_height = 720
        simulated_fps = 15
        simulated_codec = "h264"
        simulated_audio_codec = "aac"

        # Puedes añadir lógica para simular fallos o timeouts
        # if "invalid_url" in stream_url:
        #     raise FFprobeError("URL inválida simulada")
        # if "timeout_url" in stream_url:
        #     raise FFprobeTimeout("Timeout simulado")

        self._logger.debug(
            f"FFprobe simulado detectó: Ancho={simulated_width}, Alto={simulated_height}, "
            f"FPS={simulated_fps}, VideoCodec={simulated_codec}, AudioCodec={simulated_audio_codec}"
        )
        return simulated_width, simulated_height, simulated_fps, simulated_codec, simulated_audio_codec

# --- DataClass para la Información del Stream ---
@dataclass
class StreamInformation:
    """Contiene la información detallada de un stream de video."""
    width: int
    height: int
    fps: int
    codec: str
    audio_codec: str | None
    url: str
    config: dict[str, Any] # La configuración original de este stream

# --- Clase Principal Stream ---
class Stream:
    """
    Representa una transmisión de fotogramas de una cámara, gestionando la
    conexión con FFmpeg.
    """

    def __init__(self, config: dict[str, Any], camera_identifier: str) -> None:
        self._logger = logging.getLogger(f"{__name__}.Stream.{camera_identifier}")
        self._config = config
        self._camera_identifier = camera_identifier

        self._pipe: sp.Popen | None = None # El proceso de FFmpeg
        # Usamos el simulador de FFprobe para este ejemplo
        self._ffprobe_simulator = FFprobeSimulator(config, camera_identifier) 

        # Obtener información del stream principal
        self._mainstream = self._get_stream_information(config)
        self._substream = None
        if config.get(CONFIG_SUBSTREAM):
            self._substream = self._get_stream_information(config[CONFIG_SUBSTREAM])

        # Determinar el formato de píxeles y el tamaño de los fotogramas
        # Prioriza el substream para el procesamiento si está configurado
        self.pixel_format = (
            self._substream.config.get(CONFIG_PIX_FMT, DEFAULT_PIX_FMT)
            if self._substream
            else self._mainstream.config.get(CONFIG_PIX_FMT, DEFAULT_PIX_FMT)
        )
        self.color_plane_width = self.width
        # Para formatos como YUV420p, el tamaño de los bytes es 1.5 veces (ancho * alto)
        self.color_plane_height = int(self.height * 1.5) 
        self.frame_bytes_size = int(self.width * self.height * 1.5)

        self._logger.info(f"Stream de cámara {camera_identifier} inicializado. "
                          f"Resolución: {self.width}x{self.height} @ {self.fps} FPS. "
                          f"Formato de píxeles: {self.pixel_format}")

    @property
    def mainstream(self) -> StreamInformation:
        """Devuelve la información del stream principal."""
        return self._mainstream

    @property
    def width(self) -> int:
        """Devuelve el ancho del stream (priorizando el substream)."""
        if self._substream:
            return self._substream.width
        return self._mainstream.width

    @property
    def height(self) -> int:
        """Devuelve el alto del stream (priorizando el substream)."""
        if self._substream:
            return self._substream.height
        return self._mainstream.height

    @property
    def fps(self) -> int:
        """Devuelve los FPS del stream (priorizando el substream)."""
        if self._substream:
            return self._substream.fps
        return self._mainstream.fps

    def _get_stream_url(self, stream_config: dict[str, Any]) -> str:
        """
        Construye y devuelve la URL completa del stream RTSP/HTTP.
        """
        username = self._config.get(CONFIG_USERNAME)
        password = self._config.get(CONFIG_PASSWORD)
        auth = ""
        if username and password:
            # NOTA: Se ha eliminado la función escape_string.
            # Si la contraseña contiene caracteres especiales, la URL podría ser inválida.
            auth = f"{username}:{password}@" 

        protocol = stream_config.get(CONFIG_PROTOCOL)
        if not protocol:
            # Si el protocolo no está explícito, intenta inferirlo del stream_format
            stream_format = stream_config.get(CONFIG_STREAM_FORMAT, "rtsp")
            protocol = STREAM_FORMAT_MAP.get(stream_format, {}).get("protocol", DEFAULT_PROTOCOL)

        host = self._config.get(CONFIG_HOST)
        port = stream_config.get(CONFIG_PORT)
        path = stream_config.get(CONFIG_PATH, "")

        # Para webcam, el host puede ser un índice o ruta de dispositivo, no una IP/URL
        # En este caso, no se construye una URL con host:port/path
        if protocol in ["v4l2", "dshow", "avfoundation"]:
            # FFmpeg usa "-i <host>" directamente para estos protocolos
            # No se forma una URL tipo "protocol://host:port/path"
            return str(host) # Retorna el host directamente como la "URL" de entrada para FFmpeg

        if not host or not port:
            raise ValueError("Host y puerto son obligatorios para el stream URL.")

        return f"{protocol}://{auth}{host}:{port}{path}"

    def _get_stream_information(self, stream_config: dict[str, Any]) -> StreamInformation:
        """
        Obtiene la información detallada de un stream, usando la configuración
        o consultando FFprobe si es necesario.
        """
        stream_url = self._get_stream_url(stream_config)

        # Usar valores de configuración si están presentes y son válidos
        width = stream_config.get(CONFIG_WIDTH, DEFAULT_WIDTH)
        height = stream_config.get(CONFIG_HEIGHT, DEFAULT_HEIGHT)
        fps = stream_config.get(CONFIG_FPS, DEFAULT_FPS)
        codec = stream_config.get(CONFIG_CODEC, DEFAULT_CODEC)
        audio_codec = stream_config.get(CONFIG_AUDIO_CODEC, DEFAULT_AUDIO_CODEC)

        # Si algún valor es 'auto' o 0, significa que necesitamos usar FFprobe
        if (width == 0 or height == 0 or fps == 0 or 
            codec == DEFAULT_CODEC or audio_codec == DEFAULT_AUDIO_CODEC):
            
            self._logger.debug(f"Consultando FFprobe para información del stream: {stream_url}")
            try:
                # Llama al simulador de FFprobe
                detected_width, detected_height, detected_fps, detected_codec, detected_audio_codec = \
                    self._ffprobe_simulator.stream_information(stream_url, stream_config)

                width = width if width != 0 else detected_width
                height = height if height != 0 else detected_height
                fps = fps if fps != 0 else detected_fps
                codec = codec if codec != DEFAULT_CODEC else detected_codec
                audio_codec = audio_codec if audio_codec != DEFAULT_AUDIO_CODEC else detected_audio_codec

            except (FFprobeError, FFprobeTimeout) as e:
                self._logger.error(f"Error al obtener información del stream con FFprobe: {e}")
                raise StreamInformationError(width, height, fps, codec) from e

        if not (width and height and fps and codec):
            raise StreamInformationError(width, height, fps, codec)

        return StreamInformation(
            width=width,
            height=height,
            fps=fps,
            codec=codec,
            audio_codec=audio_codec,
            url=stream_url,
            config=stream_config
        )

    def _build_ffmpeg_command(self) -> list[str]:
        """
        Construye el comando FFmpeg para capturar el stream.
        """
        stream_info = self._substream if self._substream else self._mainstream
        
        # Argumentos globales
        command = [FFMPEG_PATH] # La ruta real al ejecutable de FFmpeg
        command.extend(self._config.get("global_args", [])) # Usar "global_args" de la config de la cámara
        command.extend(["-loglevel", FFMPEG_LOGLEVELS.get(self._config.get(CONFIG_FFMPEG_LOGLEVEL, DEFAULT_FFMPEG_LOGLEVEL), DEFAULT_FFMPEG_LOGLEVEL)])

        # Argumentos de hardware acceleration (si están configurados)
        command.extend(stream_info.config.get(CONFIG_HWACCEL_ARGS, DEFAULT_HWACCEL_ARGS))

        # Argumentos de entrada específicos del protocolo
        input_args_from_config = stream_info.config.get(CONFIG_INPUT_ARGS, DEFAULT_INPUT_ARGS)
        if stream_info.config.get(CONFIG_PROTOCOL) in ["v4l2", "dshow", "avfoundation"]:
            # Para webcam, los input_args ya deberían incluir "-f <protocol>"
            command.extend(input_args_from_config)
            command.extend(["-i", stream_info.url]) # La URL es el dispositivo o índice
        else:
            # Para RTSP/HTTP, los input_args van antes de -i
            command.extend(input_args_from_config)
            # Argumentos específicos de RTSP (si aplica)
            if stream_info.config.get(CONFIG_PROTOCOL) == "rtsp":
                command.extend(["-rtsp_transport", stream_info.config.get(CONFIG_RTSP_TRANSPORT, DEFAULT_RTSP_TRANSPORT)])
            command.extend(["-i", stream_info.url]) # La URL completa RTSP/HTTP

        # Argumentos de video y códec de salida
        command.extend(["-c:v", "rawvideo"]) # Decodificar a rawvideo
        command.extend(["-pix_fmt", self.pixel_format]) # Formato de píxeles de salida
        
        # Filtros de video (escalado, etc.)
        video_filters = stream_info.config.get(CONFIG_VIDEO_FILTERS, DEFAULT_VIDEO_FILTERS)
        # Ejemplo de filtro de escalado si la resolución de salida es diferente
        if stream_info.width != self.width or stream_info.height != self.height:
            video_filters.append(f"scale={self.width}:{self.height}")
        if video_filters:
            command.extend(["-vf", ",".join(video_filters)])

        # Deshabilitar audio si no es necesario o no está configurado
        if not stream_info.audio_codec or stream_info.audio_codec == "none":
            command.append("-an")
        else:
            # Aquí podrías añadir argumentos para el códec de audio de salida si lo necesitas
            pass

        # Salida a pipe:1 (stdout)
        command.extend(["-f", "rawvideo", "pipe:1"])

        self._logger.debug(f"Comando FFmpeg construido: {' '.join(command)}")
        return command

    def start_pipe(self) -> None:
        """
        Inicia el subproceso FFmpeg y la tubería para leer los fotogramas.
        """
        if self._pipe and self._pipe.poll() is None:
            self._logger.warning("El pipe de FFmpeg ya está activo. No se iniciará uno nuevo.")
            return

        command = self._build_ffmpeg_command()
        try:
            # En una aplicación real, probablemente usarías un LogPipe para capturar stderr
            self._pipe = sp.Popen(
                command,
                stdout=sp.PIPE,
                stderr=sp.PIPE, # Capturar stderr para logs de FFmpeg
                bufsize=0 # Sin buffering
            )
            self._logger.info(f"Pipe de FFmpeg iniciado para {self._camera_identifier}")
        except FileNotFoundError:
            self._logger.error(f"FFmpeg no encontrado en la ruta: {FFMPEG_PATH}. Asegúrate de que esté instalado y en tu PATH.")
            raise
        except Exception as e:
            self._logger.error(f"Error al iniciar el pipe de FFmpeg: {e}")
            raise

    def read(self) -> bytes | None:
        """
        Lee un fotograma de video del pipe de FFmpeg.
        """
        if not self._pipe:
            self._logger.warning("El pipe de FFmpeg no está activo para leer.")
            return None

        # Leer el número esperado de bytes para un fotograma
        try:
            # read() es bloqueante hasta que se leen los bytes o se cierra el pipe
            frame_bytes = self._pipe.stdout.read(self.frame_bytes_size)
            if not frame_bytes:
                # El pipe se cerró o no hay más datos
                self._logger.warning("No se pudieron leer bytes del pipe de FFmpeg. Posiblemente el stream ha terminado o ha fallado.")
                self.close_pipe()
                return None
            return frame_bytes
        except ValueError as e:
            self._logger.error(f"Error al leer del pipe (posiblemente pipe cerrado): {e}")
            self.close_pipe()
            return None
        except Exception as e:
            self._logger.error(f"Error inesperado al leer del pipe: {e}")
            self.close_pipe()
            return None

    def poll(self) -> int | None:
        """
        Verifica el estado del subproceso FFmpeg.
        Devuelve el código de retorno si ha terminado, None si sigue activo.
        """
        if self._pipe:
            return self._pipe.poll()
        return None

    def close_pipe(self) -> None:
        """
        Cierra el subproceso FFmpeg.
        """
        if self._pipe:
            self._logger.info(f"Cerrando pipe de FFmpeg para {self._camera_identifier}")
            self._pipe.terminate() # Intenta terminar el proceso
            try:
                self._pipe.wait(timeout=5) # Espera a que termine
            except sp.TimeoutExpired:
                self._logger.warning(f"FFmpeg no terminó en 5s, matando el proceso para {self._camera_identifier}.")
                self._pipe.kill() # Si no termina, lo mata
            self._pipe = None
