"""
for testing of the new seabreeze ocean optics class
based on C.Brahms' SpectrometerViewer
author: Tobias Witting
version history:
2017-03-06: TW: created this
"""
import lab_apps
from PyQt5 import QtGui, QtWidgets,QtCore
import sys
from hardware.ocean_optics import OceanOpticsSpectrometerWidget

class wc(QtGui.QWidget):
    
    def __init__(self):
        super(wc, self).__init__()
        self.initUI()

    def initUI(self):
        widget = lab_apps.SpectrometerViewer(OceanOpticsSpectrometerWidget())
        widget.setWindowTitle('OceanOpticsSeaBreeze')
        widget.show()
        widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)

def main():
    app = QtGui.QApplication(sys.argv)
    ex = wc()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()   
    
