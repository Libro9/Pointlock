import lab_apps
from PyQt5 import QtGui, QtWidgets,QtCore
import sys
from hardware.basler_pypylon import BaslerWidget

class wc(QtGui.QWidget):
    
    def __init__(self):
        super(wc, self).__init__()
        self.initUI()

    def initUI(self):
        widget=lab_apps.CameraViewer(BaslerWidget())
        widget.setWindowTitle('Basler PyPylon Viewer')
        widget.show()
        widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        
def main():
    app = QtGui.QApplication(sys.argv)
    ex = wc()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()   
    
