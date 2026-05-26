import sys
from PyQt5 import QtGui, QtWidgets, QtCore
from lab_apps.app_utils import error_window
from lab_apps import ThreeBeamRecorder


def main():
    title = 'Red Dragon Cameras'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = ThreeBeamRecorder(
        folders=['stage1_coll', 'stage1_foc', 'stretcher'],
        tags=['Stage 1 Beam', 'Stage 1 Focus', 'Stretcher'])
    app.setWindowIcon(QtGui.QIcon('recorder.png'))
    app.setWindowTitle(title)
    app.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
