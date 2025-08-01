import sys
import subprocess
import threading
import time
import json
from pathlib import Path
from datetime import datetime

from PyQt5.QtWidgets import QApplication, QLabel, QWidget, QVBoxLayout
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtCore import QThread, pyqtSignal


class FFmpegStreamThread(QThread):
    frame_received = pyqtSignal(QImage)

    def __init__(self, rtsp_url, width, height):
        super().__init__()
        self.rtsp_url = rtsp_url
        self.width = width
        self.height = height
        self.running = True

    def run(self):
        command = [
            "ffmpeg",
            "-rtsp_transport", "tcp",
            "-i", self.rtsp_url,
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-"
        ]

        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        frame_size = self.width * self.height * 3

        while self.running:
            raw_frame = process.stdout.read(frame_size)
            if len(raw_frame) != frame_size:
                break
            image = QImage(raw_frame, self.width, self.height, QImage.Format_RGB888)
            self.frame_received.emit(image)

        process.terminate()

    def stop(self):
        self.running = False
        self.wait()


class CameraStreamManager(QWidget):
    def __init__(self, ke, cam_id, config, width=1280, height=960):
        super().__init__()

        self.ke = ke
        self.cam_id = cam_id
        self.config = config
        self.width = width
        self.height = height

        self.base_dir = Path("videos") / ke / cam_id
        self.stream_dir = Path("streams") / ke / cam_id
        self.info_file = self.base_dir / "camera_info.json"

        self.ffmpeg_process = None
        self.fatal_error_count = 0
        self.max_retries = int(config.get("fatal_max", 5))
        self.retry_delay = 5  # segundos

        self.rtsp_url = self.build_rtsp_url()
        self.prepare_directories()
        self.save_camera_info()

        # UI
        self.label = QLabel(self)
        self.label.setFixedSize(self.width, self.height)

        layout = QVBoxLayout()
        layout.addWidget(self.label)
        self.setLayout(layout)
        self.setWindowTitle(f"Cámara {cam_id}")

        # Hilo para mostrar stream en vivo
        self.stream_thread = FFmpegStreamThread(self.rtsp_url, self.width, self.height)
        self.stream_thread.frame_received.connect(self.update_image)

    def build_rtsp_url(self):
        user = self.config.get("username", "")
        password = self.config.get("password", "")
        ip = self.config["ip"]
        port = self.config.get("port", "554")
        path = self.config.get("path", "/stream1")

        if user and password:
            return f"rtsp://{user}:{password}@{ip}:{port}{path}"
        else:
            return f"rtsp://{ip}:{port}{path}"

    def prepare_directories(self):
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.stream_dir.mkdir(parents=True, exist_ok=True)

    def save_camera_info(self):
        info = {
            "marca": self.config.get("brand", "ONVIF-IPNC"),
            "modelo": self.config.get("model", "TH95SW-YUNNI"),
            "firmware": self.config.get("firmware", "V1.0.0.0 build 2017-08-29"),
            "serial": self.config.get("serial", "008A00B50055"),
            "hardware_id": self.config.get("hardware_id", "1419d68a-1dd2-11b2-a105-008A00B50055"),
            "resolucion": f"{self.width}x{self.height}",
            "codec": "H264"
        }
        with open(self.info_file, "w") as f:
            json.dump(info, f, indent=4)

    def get_output_filename(self):
        now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return str(self.base_dir / f"{now}.mp4")

    def build_ffmpeg_command(self):
        output_file = self.get_output_filename()
        command = [
            "ffmpeg",
            "-rtsp_transport", "tcp",
            "-i", self.rtsp_url,
            "-vcodec", "copy",
            "-acodec", "aac",
            "-f", "mp4",
            "-y",
            output_file
        ]
        return command

    def start_recording(self):
        def run_ffmpeg():
            while self.fatal_error_count <= self.max_retries:
                command = self.build_ffmpeg_command()
                print(f"[{self.cam_id}] Starting FFmpeg (recording): {' '.join(command)}")

                try:
                    self.ffmpeg_process = subprocess.Popen(
                        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE
                    )
                    stdout, stderr = self.ffmpeg_process.communicate()

                    if self.ffmpeg_process.returncode != 0:
                        print(f"[{self.cam_id}] FFmpeg exited with error:\n{stderr.decode()}")
                        self.fatal_error_count += 1
                        time.sleep(self.retry_delay)
                    else:
                        print(f"[{self.cam_id}] FFmpeg exited cleanly.")
                        break
                except Exception as e:
                    print(f"[{self.cam_id}] Exception: {e}")
                    self.fatal_error_count += 1
                    time.sleep(self.retry_delay)

        threading.Thread(target=run_ffmpeg, daemon=True).start()

    def start_stream(self):
        print(f"[{self.cam_id}] Starting live stream display")
        self.stream_thread.start()

    def update_image(self, image):
        self.label.setPixmap(QPixmap.fromImage(image))

    def stop_recording(self):
        if self.ffmpeg_process and self.ffmpeg_process.poll() is None:
            self.ffmpeg_process.terminate()
            print(f"[{self.cam_id}] FFmpeg recording terminated.")
        self.ffmpeg_process = None

    def stop_stream(self):
        print(f"[{self.cam_id}] Stopping live stream display")
        self.stream_thread.stop()

    def closeEvent(self, event):
        self.stop_stream()
        self.stop_recording()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    config = {
        "ip": "192.168.100.119",
        "port": "554",
        "username": "admin",
        "password": "888888",
        "path": "/stream1",
        "fatal_max": 3,
        "brand": "ONVIF-IPNC",
        "model": "TH95SW-YUNNI",
        "firmware": "V1.0.0.0 build 2017-08-29",
        "serial": "008A00B50055",
        "hardware_id": "1419d68a-1dd2-11b2-a105-008A00B50055"
    }

    cam_manager = CameraStreamManager("cliente1", "cam001", config)
    cam_manager.start_stream()
    cam_manager.start_recording()

    cam_manager.show()
    sys.exit(app.exec_())
