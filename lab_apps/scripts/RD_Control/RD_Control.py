import sys
from lab_apps.app_utils import error_window
from PyQt5 import QtGui, QtWidgets
from hardware.red_dragon import pump_control


def main():
    title = 'Red Dragon Controller'
    qtapp = QtGui.QApplication(sys.argv)
    sys.excepthook = error_window(title)
    app = pump_control.RedDragonPumpController()
    app.setWindowIcon(QtGui.QIcon('RD_Control.png'))
    app.setWindowTitle(title)
    app.show()
    qtapp.exec()


if __name__ == '__main__':
    main()
