import sys
from PyQt5 import QtGui, QtWidgets
#from lab_apps.app_utils import error_window
from stabilisation.py import TwoPointStabiliser
#from lab_apps.stabilisation import TwoPointStabiliser
from hardware.webcam import WebcamWidget
from hardware.picomotor import (NewFocus8742MirrorWidget, NewFocus8742Mirror, NewFocus8742)


def main():
    title = 'Two-point Stabiliser'
    qtapp = QtGui.QApplication(sys.argv)
    #sys.excepthook = error_window(title)
    base_controller = NewFocus8742()
    mirrors = [NewFocus8742Mirror(base_controller) for i in range(2)]
    mirror_widgets = [NewFocus8742MirrorWidget(mirror) for mirror in mirrors]
    app = TwoPointStabiliser(
        [WebcamWidget(), WebcamWidget()])
    app.setWindowIcon(QtGui.QIcon('crosshair.png'))
    app.setWindowTitle(title)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
