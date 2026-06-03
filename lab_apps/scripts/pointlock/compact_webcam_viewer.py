import sys
from PyQt5 import QtGui, QtCore, QtWidgets

from lab_apps.CameraViewer import CameraViewer
from hardware.webcam import WebcamWidget


class CompactCameraViewer(QtWidgets.QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Camera Viewer")

        # Camera backend
        self.camera_widget = WebcamWidget()

        # Full viewer object
        self.viewer = CameraViewer(self.camera_widget)

        # ------------------------------------------------------------------
        # Extract internal widgets from CameraViewer
        # ------------------------------------------------------------------

        # Main image display
        self.image_view = self.viewer.viewer

        # Popup settings widgets
        self.camera_settings = self.camera_widget
        self.image_processing = self.viewer.image_processor

        # Optional save/record widget if present
        self.save_widget = getattr(self.viewer, 'save_widget', None)

        # ------------------------------------------------------------------
        # Buttons
        # ------------------------------------------------------------------

        self.button_camera = QtWidgets.QPushButton("Camera")
        self.button_processing = QtWidgets.QPushButton("Image Processing")

        self.button_camera.clicked.connect(
            self.camera_settings.show
        )

        self.button_processing.clicked.connect(
            self.image_processing.show
        )

        if self.save_widget is not None:
            self.button_save = QtWidgets.QPushButton("Saving")
            self.button_save.clicked.connect(
                self.save_widget.show
            )

        # ------------------------------------------------------------------
        # Layout
        # ------------------------------------------------------------------

        layout = QtWidgets.QVBoxLayout()

        # Large image viewer
        layout.addWidget(self.image_view)

        # Small button row underneath
        button_layout = QtWidgets.QHBoxLayout()

        button_layout.addWidget(self.button_camera)
        button_layout.addWidget(self.button_processing)

        if self.save_widget is not None:
            button_layout.addWidget(self.button_save)

        button_layout.addStretch()

        layout.addLayout(button_layout)

        self.setLayout(layout)

        # ------------------------------------------------------------------
        # Window sizing
        # ------------------------------------------------------------------

        self.resize(1200, 900)

        # Hide embedded controls from original viewer
        self.viewer.hide()

        # Make popups separate windows
        self.camera_settings.setWindowTitle("Camera Settings")
        self.image_processing.setWindowTitle("Image Processing")

        if self.save_widget is not None:
            self.save_widget.setWindowTitle("Saving")


if __name__ == "__main__":

    if QtGui.QApplication.instance() is None:
        app = QtGui.QApplication(sys.argv)
    else:
        app = QtGui.QApplication.instance()

    font = QtGui.QFont("Tahoma", 8)
    app.setFont(font)

    window = CompactCameraViewer()

    window.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    window.show()

    sys.exit(app.exec())