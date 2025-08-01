# src/web/main.py

import logging
import asyncio
import threading
import time
import webbrowser
import os # Importar os para os.environ.get
from typing import Dict, Any, List

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, validator # Importamos Pydantic para validación

# Importar los módulos que hemos creado
from src.core.app_state import app_state_manager
from src.camera.ffmpeg_camera import FFmpegCamera
from src.camera.stream import FFprobeError, FFprobeTimeout, StreamInformationError

# Configuración básica de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI(title="My Smart App - Viseron-like")

# Montar directorios estáticos y de plantillas
app.mount("/static", StaticFiles(directory="src/web/static"), name="static")
templates = Jinja2Templates(directory="src/web/templates")

# --- Modelos Pydantic para la configuración de la cámara ---
# Esto reemplaza los esquemas Voluptuous de Viseron para la validación de entrada API
class StreamConfig(BaseModel):
    path: str
    port: int = Field(..., gt=0) # Mayor que 0
    stream_format: str = "rtsp"
    protocol: str | None = None
    width: int = Field(0, ge=0) # 0 para auto-detección
    height: int = Field(0, ge=0) # 0 para auto-detección
    fps: int = Field(0, ge=0) # 0 para auto-detección
    codec: str = "auto"
    audio_codec: str = "auto"
    hwaccel_args: List[str] = []
    input_args: List[str] = []
    video_filters: List[str] = []
    rtsp_transport: str = "tcp"
    pix_fmt: str = "yuv420p"
    raw_command: str | None = None

class CameraConfig(BaseModel):
    name: str
    host: str
    username: str | None = None
    password: str | None = None
    global_args: List[str] = []
    ffmpeg_loglevel: str = "info"
    # Incluimos los campos del StreamConfig directamente en CameraConfig
    # o como un sub-modelo si queremos substreams
    path: str
    port: int = Field(..., gt=0)
    stream_format: str = "rtsp"
    protocol: str | None = None
    width: int = Field(0, ge=0)
    height: int = Field(0, ge=0)
    fps: int = Field(0, ge=0)
    codec: str = "auto"
    audio_codec: str = "auto"
    hwaccel_args: List[str] = []
    input_args: List[str] = []
    video_filters: List[str] = []
    rtsp_transport: str = "tcp"
    pix_fmt: str = "yuv420p"
    raw_command: str | None = None
    substream: StreamConfig | None = None # Opcional para substream

    # Viseron tiene muchas más opciones, aquí solo las básicas para el ejemplo.

# --- Rutas de la API ---

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    """
    Renderiza la página HTML principal de la aplicación.
    """
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/api/cameras")
async def get_cameras_list():
    """
    Devuelve una lista de todas las cámaras configuradas y su estado.
    """
    cameras_data = []
    for identifier, camera in app_state_manager.get_all_cameras().items():
        cameras_data.append({
            "identifier": identifier,
            "name": camera.name,
            "connected": camera.connected,
            "resolution": camera.resolution,
            "fps": camera.fps,
            "stream_url": camera.get_stream_url() # URL para el stream MJPEG del frontend
        })
    return JSONResponse(cameras_data)

@app.post("/api/cameras/add")
async def add_camera(camera_config: CameraConfig):
    """
    Añade una nueva cámara a la aplicación y la inicializa.
    """
    identifier = camera_config.name.lower().replace(" ", "_") # Generar un ID simple
    if app_state_manager.get_camera(identifier):
        raise HTTPException(status_code=400, detail=f"Cámara con nombre '{camera_config.name}' ya existe.")

    # Convertir el modelo Pydantic a un diccionario para la clase Stream
    config_dict = camera_config.dict()

    try:
        new_camera = FFmpegCamera(identifier, config_dict)
        app_state_manager.add_camera(new_camera)
        new_camera.start_camera() # Iniciar la cámara inmediatamente
        logger.info(f"Cámara '{camera_config.name}' ({identifier}) añadida e iniciada.")
        return JSONResponse({"status": "success", "message": "Cámara añadida e iniciada", "identifier": identifier})
    except (FFprobeError, FFprobeTimeout, StreamInformationError) as e:
        logger.error(f"Error al añadir/inicializar cámara '{camera_config.name}': {e}")
        raise HTTPException(status_code=500, detail=f"Error al inicializar la cámara: {e}")
    except Exception as e:
        logger.error(f"Error inesperado al añadir cámara '{camera_config.name}': {e}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {e}")


@app.post("/api/cameras/{identifier}/start")
async def start_camera_api(identifier: str):
    """Inicia una cámara específica."""
    if app_state_manager.start_camera(identifier):
        return JSONResponse({"status": "success", "message": f"Cámara '{identifier}' iniciada."})
    raise HTTPException(status_code=404, detail=f"Cámara '{identifier}' no encontrada.")

@app.post("/api/cameras/{identifier}/stop")
async def stop_camera_api(identifier: str):
    """Detiene una cámara específica."""
    if app_state_manager.stop_camera(identifier):
        return JSONResponse({"status": "success", "message": f"Cámara '{identifier}' detenida."})
    raise HTTPException(status_code=404, detail=f"Cámara '{identifier}' no encontrada.")

@app.delete("/api/cameras/{identifier}")
async def delete_camera_api(identifier: str):
    """Elimina una cámara específica."""
    if app_state_manager.remove_camera(identifier):
        return JSONResponse({"status": "success", "message": f"Cámara '{identifier}' eliminada."})
    raise HTTPException(status_code=404, detail=f"Cámara '{identifier}' no encontrada.")


@app.get("/video_feed/{identifier}")
async def video_feed(identifier: str):
    """
    Endpoint para el stream de video MJPEG de una cámara específica.
    """
    camera = app_state_manager.get_camera(identifier)
    if not camera:
        raise HTTPException(status_code=404, detail="Cámara no encontrada")

    async def generate_camera_frames():
        while True:
            frame_bytes = camera.get_latest_frame_bytes()
            if frame_bytes:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n'
                       b'Content-Length: ' + f"{len(frame_bytes)}".encode() + b'\r\n'
                       b'\r\n' + frame_bytes + b'\r\n')
            await asyncio.sleep(0.03) # Ajusta esto para controlar la tasa de frames del stream web

    return StreamingResponse(generate_camera_frames(),
                             media_type='multipart/x-mixed-replace; boundary=frame')

# --- Inicialización al inicio de la aplicación ---
@app.on_event("startup")
async def startup_event():
    logger.info("Aplicación iniciándose...")
    # Aquí puedes cargar cámaras desde un archivo de configuración si lo deseas
    # Por ahora, añadimos una cámara de ejemplo (webcam) al inicio
    # La webcam suele ser el índice 0 o -1 en OpenCV

    # Configuración para una webcam (ajusta `host`, `protocol`, `input_args` según tu OS)
    # Linux (ej. /dev/video0)
    initial_camera_config = {
        "name": "Webcam Local",
        "host": "/dev/video0", # O "0" si FFmpeg lo entiende así
        "port": 0,
        "path": "",
        "protocol": "v4l2", # Protocolo de FFmpeg para Video4Linux
        "input_args": ["-f", "v4l2"], # Argumentos de entrada para Video4Linux
        "width": 640,
        "height": 480,
        "fps": 30,
        "codec": "rawvideo", # FFmpeg decodificará a rawvideo
        "audio_codec": "none",
        "ffmpeg_loglevel": "warning",
    }
    # Para Windows, podría ser:
    # initial_camera_config = {
    #     "name": "Webcam Local",
    #     "host": "Integrated Webcam", # O el nombre de tu webcam en "ffmpeg -list_devices true -f dshow -i dummy"
    #     "port": 0,
    #     "path": "",
    #     "protocol": "dshow",
    #     "input_args": ["-f", "dshow", "-i", "video=Integrated Webcam"],
    #     "width": 640,
    #     "height": 480,
    #     "fps": 30,
    #     "codec": "rawvideo",
    #     "audio_codec": "none",
    #     "ffmpeg_loglevel": "warning",
    # }
    # Para macOS, podría ser:
    # initial_camera_config = {
    #     "name": "Webcam Local",
    #     "host": "0", # Índice del dispositivo
    #     "port": 0,
    #     "path": "",
    #     "protocol": "avfoundation",
    #     "input_args": ["-f", "avfoundation", "-i", "0"],
    #     "width": 640,
    #     "height": 480,
    #     "fps": 30,
    #     "codec": "rawvideo",
    #     "audio_codec": "none",
    #     "ffmpeg_loglevel": "warning",
    # }


    try:
        # Crea una instancia de FFmpegCamera y la añade al gestor de estado
        # El identificador se generará a partir del nombre
        identifier = initial_camera_config["name"].lower().replace(" ", "_")
        initial_camera = FFmpegCamera(identifier, initial_camera_config)
        app_state_manager.add_camera(initial_camera)
        initial_camera.start_camera() # Inicia la webcam al arrancar la app
        logger.info(f"Cámara inicial '{initial_camera.name}' ({identifier}) cargada e iniciada.")
    except Exception as e:
        logger.error(f"Fallo al cargar o iniciar la cámara inicial: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Aplicación cerrándose. Deteniendo todas las cámaras...")
    app_state_manager.stop_all_cameras()
    logger.info("Todas las cámaras detenidas. Aplicación cerrada.")

# --- Función para abrir el navegador (para la experiencia de escritorio) ---
def open_browser_after_startup():
    time.sleep(3) # Espera a que el servidor Uvicorn se inicie completamente
    port = os.environ.get('UVICORN_PORT', '8000')
    try:
        logger.info(f"Intentando abrir el navegador en http://127.0.0.1:{port}")
        webbrowser.open_new(f'http://127.0.0.1:{port}')
    except Exception as e:
        logger.error(f"No se pudo abrir el navegador automáticamente: {e}")
        logger.info(f"Por favor, abre http://127.0.0.1:{port} manualmente en tu navegador.")


if __name__ == '__main__':
    # Inicia un hilo para abrir el navegador automáticamente
    browser_thread = threading.Thread(target=open_browser_after_startup)
    browser_thread.daemon = True
    browser_thread.start()

    logger.info("Iniciando servidor FastAPI para My Smart App...")
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)