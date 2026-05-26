import sys
from PyQt5 import QtGui, QtWidgets
from lab_apps.app_utils import error_window
from lab_apps import SpectrometerViewer
from hardware.ocean_optics import OceanOpticsSpectrometerWidget


def main():
    title = 'Ocean Optics Spectrometer Viewer'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = SpectrometerViewer(OceanOpticsSpectrometerWidget())
    app.setWindowIcon(QtGui.QIcon('rainbow.png'))
    app.setWindowTitle(title)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
