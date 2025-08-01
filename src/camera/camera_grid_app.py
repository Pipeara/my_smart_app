import sys
import subprocess
import threading
import time
import json
from pathlib import Path
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QLabel, QWidget, QVBoxLayout, QGridLayout, QScrollArea, QMainWindow
)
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
    def __init__(self, ke, cam_id, config, width=320, height=240):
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
        self.retry_delay = 5

        self.rtsp_url = self.build_rtsp_url()
        self.prepare_directories()
        self.save_camera_info()

        self.label = QLabel(self)
        self.label.setFixedSize(self.width, self.height)

        layout = QVBoxLayout()
        layout.addWidget(self.label)
        self.setLayout(layout)
        self.setWindowTitle(f"Cámara {cam_id}")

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
        return [
            "ffmpeg", "-rtsp_transport", "tcp", "-i", self.rtsp_url,
            "-vcodec", "copy", "-acodec", "aac", "-f", "mp4", "-y", output_file
        ]

    def start_recording(self):
        def run_ffmpeg():
            while self.fatal_error_count <= self.max_retries:
                command = self.build_ffmpeg_command()
                try:
                    self.ffmpeg_process = subprocess.Popen(
                        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE
                    )
                    _, stderr = self.ffmpeg_process.communicate()
                    if self.ffmpeg_process.returncode != 0:
                        self.fatal_error_count += 1
                        time.sleep(self.retry_delay)
                    else:
                        break
                except Exception:
                    self.fatal_error_count += 1
                    time.sleep(self.retry_delay)

        threading.Thread(target=run_ffmpeg, daemon=True).start()

    def start_stream(self):
        self.stream_thread.start()

    def update_image(self, image):
        self.label.setPixmap(QPixmap.fromImage(image))

    def stop_recording(self):
        if self.ffmpeg_process and self.ffmpeg_process.poll() is None:
            self.ffmpeg_process.terminate()
        self.ffmpeg_process = None

    def stop_stream(self):
        self.stream_thread.stop()

    def closeEvent(self, event):
        self.stop_stream()
        self.stop_recording()
        event.accept()


class MainWindow(QMainWindow):
    def __init__(self, cameras):
        super().__init__()
        self.setWindowTitle("Smart Monitor - Shinobi Style")
        scroll = QScrollArea()
        container = QWidget()
        self.grid = QGridLayout(container)

        row = col = 0
        for idx, (ke, cam_id, config) in enumerate(cameras):
            cam_widget = CameraStreamManager(ke, cam_id, config)
            cam_widget.start_stream()
            cam_widget.start_recording()
            self.grid.addWidget(cam_widget, row, col)
            col += 1
            if col >= 4:
                col = 0
                row += 1

        scroll.setWidget(container)
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)


if __name__ == "__main__":
    app = QApplication(sys.argv)

    config = {
        "ip": "192.168.100.119",
        "port": "554",
        "username": "admin",
        "password": "888888",
        "path": "/stream1",
        "fatal_max": 3
    }

    cameras = [
        ("cliente1", f"cam{str(i+1).zfill(3)}", config) for i in range(8)
    ]

    win = MainWindow(cameras)
    win.resize(1400, 800)
    win.show()
    sys.exit(app.exec_())