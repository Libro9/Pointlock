import sys
from PyQt5 import QtGui, QtWidgets
from lab_apps.app_utils import error_window
from lab_apps.xfrog import ScanningPtychoXFROG
from hardware.RGBphotonics import RGBSpectrometerWidget
from hardware.thorlabs import TCubeWidget


def main():
    title = 'XFROG'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = ScanningPtychoXFROG(RGBSpectrometerWidget(), TCubeWidget())
    app.setWindowIcon(QtGui.QIcon('frog.png'))
    app.setWindowTitle(title)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
