import logging,os,time,sys,traceback
import pyqtgraph_extended as pg
QtGui=pg.QtGui
QtCore=pg.QtCore
import seaf,seaf.app,optics.ssi,seaf.app.mock_pulse
pg.set_font('Sans Serif',10)

def run():
    if QtGui.QApplication.instance() is None:
        qapp=QtGui.QApplication(sys.argv)
    else:
        qapp=None
        
    logging.basicConfig() # necessary to get any log output
    logging.getLogger(seaf.__name__).setLevel(level=logging.DEBUG)
    logging.getLogger(optics.ssi.__name__).setLevel(level=logging.DEBUG)
    
    #pg.set_font('Sans Serif',10)
    
    # Setup splash
    splash_pix=QtGui.QPixmap(os.path.join(os.path.dirname(__file__),'splash','sea-spider.png'))
    splash=QtGui.QSplashScreen(splash_pix,QtCore.Qt.WindowStaysOnTopHint)
    splash.show()
    QtGui.QApplication.processEvents()
    
    mock_trace=seaf.mock_trace.MockTrace()
    mock_pulse=seaf.app.mock_pulse.MockPulseGenerator()
    mock_pulse.pulse_changed.connect(mock_trace.set_test_pulse)
    mock_pulse.update()
    mock_pulse.show()
    
    app=seaf.app.App(mock=mock_trace)
    app.show()
    
    def mye(type,value,tback):
        QtWidgets.QMessageBox.critical(app,'SEAF',''.join(traceback.format_exception(type,value,tback)))
        sys.__excepthook__(type,value,tback)
    sys.excepthook=mye
    
    splash.finish(app)
    
    if qapp is not None:
        sys.exit(qapp.exec_())
    
    return app,mock_trace,mock_pulse
    
if __name__=="__main__":
    app,mock_trace,mock_pulse=run()
