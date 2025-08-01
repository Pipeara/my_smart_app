import sys
from PyQt5.QtCore import QUrl
from PyQt5.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget
from PyQt5.QtWebEngineWidgets import QWebEngineView

class MainWindow(QMainWindow):
    def __init__(self, url: str):
        super().__init__()
        self.setWindowTitle("My Smart App - Desktop")
        self.setGeometry(100, 100, 1200, 800)

        # Crear un widget central y un layout vertical
        central_widget = QWidget()
        layout = QVBoxLayout()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

        # Crear el QWebEngineView y cargar la URL de la app FastAPI
        self.web_view = QWebEngineView()
        self.web_view.load(QUrl(url))
        layout.addWidget(self.web_view)

def main():
    app = QApplication(sys.argv)

    # URL local donde corre FastAPI (ajustar si cambia)
    url = "http://127.0.0.1:8000/"

    window = MainWindow(url)
    window.show()

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
