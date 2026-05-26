import sys
from PyQt5 import QtGui, QtWidgets
from lab_apps.app_utils import error_window
from lab_apps import SpectrometerRecorder
from hardware.photon_control import PhotonControlSpectrometerWidget


def main():
    title = 'Oscillator Spectrometer'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = SpectrometerRecorder(PhotonControlSpectrometerWidget(),
                               tag='Oscillator')
    app.setWindowIcon(QtGui.QIcon('rainbow.png'))
    app.setWindowTitle(title)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
