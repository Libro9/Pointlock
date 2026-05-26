import logging,os,time,sys,traceback
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg
import spider
from hardware.ocean_optics import adc1000usb
use_tcube=True

def run():
    if QtGui.QApplication.instance() is None:
        qapp=QtGui.QApplication(sys.argv)
    else:
        qapp=None
        
    logging.basicConfig() # necessary to get any log output
    logging.getLogger(spider.__name__).setLevel(level=logging.DEBUG)
    logging.getLogger(adc1000usb.__name__).setLevel(level=logging.DEBUG)
    
    pg.set_font('Sans Serif',10)
    
    # Setup splash
    splash_pix=QtGui.QPixmap(os.path.join(os.path.dirname(__file__),'splash','simple-spider.png'))
    splash=QtGui.QSplashScreen(splash_pix,QtCore.Qt.WindowStaysOnTopHint)
    splash.show()
    QtGui.QApplication.processEvents()
    
    # Protect initialization of app
    try:
        if use_tcube:
            from hardware.thorlabs.qt import TCubeWidget
            actuator = TCubeWidget()
            actuator.setWindowTitle('TCube')
            # Prevent user from closing it - it is closed by the SPIDER app's closeEvent.
            actuator.setWindowFlags(QtCore.Qt.CustomizeWindowHint|QtCore.Qt.WindowTitleHint)
            actuator.show()
        else:
            actuator=None
        app=spider.App(adc1000usb.ADC1000USBWidget,os.path.join(os.path.expanduser('~'),'APE_SPIDER_ADC1000USB'),actuator=actuator)
        app.setWindowTitle('ADC1000USB SPIDER')
        app.show()
    except Exception as e:
        splash.close()
        QtWidgets.QMessageBox.critical(None,'ADC1000USB SPIDER',str(e))
        raise
    
    # Close splash screen
    splash.finish(app)
        
    # Change exception hook to display exceptions in a dialog box
    def mye(type,value,tback):
        QtWidgets.QMessageBox.critical(app,'SPIDER',''.join(traceback.format_exception(type,value,tback)))
        sys.__excepthook__(type,value,tback)
    sys.excepthook=mye
    
    if qapp is not None:
        sys.exit(qapp.exec_())

    return app
    
if __name__=="__main__":
    app=run()
