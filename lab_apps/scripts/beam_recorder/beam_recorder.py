import sys
from PyQt5 import QtGui, QtWidgets, QtCore
from lab_apps.app_utils import error_window
from lab_apps import BeamRecorder


def main():
    title = 'Beam Recorder'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = BeamRecorder(tag='Beam Recorder')
    app.setWindowIcon(QtGui.QIcon('recorder.png'))
    app.setWindowTitle(title)
    app.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
