import lab_apps
from PyQt5 import QtGui, QtWidgets,QtCore
import sys
from hardware.basler_pypylon_gige import BaslerWidget

class bas(QtGui.QWidget):
    
    def __init__(self):
        super(bas, self).__init__()
        self.initUI()

    def initUI(self):
        baswidget=lab_apps.CameraViewer(BaslerWidget())
        baswidget.setWindowTitle('Basler PyPylon GigE Viewer')
        baswidget.show()
        baswidget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        
def main():
    app = QtGui.QApplication(sys.argv)
    ex = bas()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()   
    
