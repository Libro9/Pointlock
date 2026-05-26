import sys
from PyQt5 import QtGui, QtWidgets, QtCore
from lab_apps.app_utils import error_window
from lab_apps import CameraViewer
from hardware.EHD_407UV import EHDCamWidget


def main():
    title = 'UV Camera'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = CameraViewer(EHDCamWidget())
    app.setWindowIcon(QtGui.QIcon('aperture.png'))
    app.setWindowTitle(title)
    app.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
