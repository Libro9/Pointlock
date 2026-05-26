import logging,os,time,sys,traceback
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg
import spider

def run():
    if QtGui.QApplication.instance() is None:
        qapp=QtGui.QApplication(sys.argv)
    else:
        qapp=None
        
    logging.basicConfig() # necessary to get any log output
    logging.getLogger(spider.__name__).setLevel(level=logging.DEBUG)
    
    pg.set_font('Sans Serif',10)

    show_splash=True
    if show_splash:
        # Setup splash
        splash_pix=QtGui.QPixmap(os.path.join(os.path.dirname(__file__),'pics','simple-spider-splash.png'))
        splash=QtGui.QSplashScreen(splash_pix,QtCore.Qt.WindowStaysOnTopHint)
        splash.show()
        QtGui.QApplication.processEvents()
    
    app=spider.App(mock_class=spider.MockSetup)
    app.setWindowIcon(QtGui.QIcon(os.path.join(os.path.dirname(__file__),'pics','simple-spider-icon.png')))
    app.setWindowTitle('Simple SPIDER')
    app.show()
    
    def mye(type,value,tback):
        QtWidgets.QMessageBox.critical(app,'SPIDER',''.join(traceback.format_exception(type,value,tback)))
        sys.__excepthook__(type,value,tback)
    sys.excepthook=mye
    
    if show_splash:
        splash.finish(app)
    
    if qapp is not None:
        sys.exit(qapp.exec_())
    
    return app
    
if __name__=="__main__":
    app=run()
