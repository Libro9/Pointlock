import sys
import os
from pathlib import Path


#ROOT = Path(__file__).resolve().parents[3]
#sys.path.insert(0, str(ROOT))


from PyQt5 import QtGui, QtWidgets
from lab_apps.app_utils import error_window
from lab_apps import BeamStabiliser
from hardware.webcam import WebcamWidget
from hardware.picomotor import (
    NewFocus8742MirrorWidget, NewFocus8742Mirror, NewFocus8742)


def main():
    title = 'Pointlock'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    base_controller = NewFocus8742()
    mirror = NewFocus8742Mirror(base_controller)
    mirror_widget = NewFocus8742MirrorWidget(mirror)
    app = BeamStabiliser(
        mirror_widget,
        WebcamWidget(),
        tag='Pointlock')
    app.setWindowIcon(QtGui.QIcon('crosshair.png'))
    app.setWindowTitle(title)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
