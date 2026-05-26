import numpy as np
import logging,os,time,sys,traceback,warnings
import seaf,seaf.app,optics.ssi,seaf.app.mock_pulse
from PyQt5 import QtGui, QtWidgets,QtCore
#http://stackoverflow.com/questions/15933741/how-do-i-catch-a-numpy-warning-like-its-an-exception-not-just-for-testing
np.seterr(all='warn')
warnings.filterwarnings('error',category=np.VisibleDeprecationWarning)

if QtGui.QApplication.instance() is None:
    app=QtGui.QApplication(sys.argv)
else:
    app=None
    
QtGui.QApplication.setFont(QtGui.QFont('Sans Serif',10))

figs=[]
logging.basicConfig() # necessary to get any log output
logging.getLogger(seaf.__name__).setLevel(level=logging.DEBUG)
logging.getLogger(optics.ssi.__name__).setLevel(level=logging.DEBUG)
#logging.basicConfig(level=logging.DEBUG)
# import pyqtgraph_extensions as pgx
# logging.getLogger(pgx.__name__).setLevel(logging.DEBUG)

# Setup splash
# splash_pix=QtGui.QPixmap(os.path.join(os.path.dirname(__file__),'splash','sea-spider.png'))
# splash=QtGui.QSplashScreen(splash_pix,QtCore.Qt.WindowStaysOnTopHint)
# splash.show()
# for _ in range(10):
#     QtGui.QApplication.processEvents()
    #time.sleep(0.1)
mock_trace=seaf.mock_trace.MockTrace()
mock_pulse=seaf.app.mock_pulse.MockPulseGenerator()
mock_pulse.show()
mock_pulse.pulse_changed.connect(mock_trace.set_test_pulse)
#mock.ancillae_blocked=True
#config=mock.make_config(include_shear_cal=True)
#print(config)
w=seaf.app.App(mock=mock_trace)
# splash.finish(w)
w.show()
#print(w.get_config())
#print('single')
#time.sleep(3)
#w.single()
#w.save_config_file()
# w.sequence_length_spin_box.setValue(2)
# w.fill_sequence()
# w.save_meas()

#rec=seaf.app.offline.load('/home/dane/seaf.p')
#figs.append(rec.plot_1d())

#w.input.acquire_individual('A')
#w.filterer.process()


##
def do_singles(n=10):
    for _ in range(n):
        w.single()

# TODO:
# adjustment of box sizes from bottom and bottom right instead of top and top right? (just to make it similar too all other windows window resizing conventions)

##
def mye(type,value,tback):
    QtWidgets.QMessageBox.critical(w,'SEAF',''.join(traceback.format_exception(type,value,tback)))
    sys.__excepthook__(type,value,tback)
sys.excepthook=mye

if app is not None:
    sys.exit(app.exec_())
