import logging,sys,argparse,traceback,os
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg
import seaf,seaf.app,hardware

def run():
    # Create QApplication if necessary (i.e. if not running in an IDE)
    if QtGui.QApplication.instance() is None:
        app=QtGui.QApplication(sys.argv)
    else:
        app=None
        
    pg.set_font('Sans Serif',10)
        
    # Setup splash
    splash_pix=QtGui.QPixmap(os.path.join(os.path.dirname(__file__),'splash','sea-spider.png'))
    splash=QtGui.QSplashScreen(splash_pix,QtCore.Qt.WindowStaysOnTopHint)
    splash.show()
    QtGui.QApplication.processEvents()
    
    # Process command line arguments
    parser = argparse.ArgumentParser(description="SEA-F-SPIDER. In addition to the following command line arguments, the program also accepts the standard Qt arguments described at http://doc.qt.io/qt-4.8/qapplication.html.")
    parser.add_argument('--log',choices=['DEBUG','INFO'],help='Debug level')# # when self.online changes state
    # QApplication constructor removes sys.argv entries that it processes
    args=parser.parse_args()
    if args.log is not None:
        # Set log level based on command line arguments
        logging_level=getattr(logging,args.log)
        logging.basicConfig()
        logging.getLogger(seaf.__name__).setLevel(level=logging_level)
        logging.getLogger(hardware.__name__).setLevel(level=logging_level)

    w=seaf.app.App()
    splash.finish(w)
    w.show()
    
    # Show exceptions in a dialog box
    def mye(type,value,tback):
        QtWidgets.QMessageBox.critical(w,'SEA-F-SPIDER',''.join(traceback.format_exception(type,value,tback)))
        sys.__excepthook__(type,value,tback)
    sys.excepthook=mye
    
    
    if app is not None:
        sys.exit(app.exec_())
        
    return w
  
if __name__=="__main__":
    sys.argv+=['--log','DEBUG']
    w=run()


    
