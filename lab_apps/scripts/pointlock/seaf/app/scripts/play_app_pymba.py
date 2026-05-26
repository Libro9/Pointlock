import logging,sys
from PyQt5 import QtGui, QtWidgets
import seaf,seaf.app
import hardware.pymbax.qt
logging.getLogger(seaf.__name__).setLevel(level=logging.DEBUG)
logging.getLogger(hardware.__name__).setLevel(level=logging.DEBUG)

if QtGui.QApplication.instance() is None:
    app=QtGui.QApplication(sys.argv)
else:
    app=None

w=seaf.app.App()
w.show()
#print(w.get_config())

#print('single')
#w.single()
#w.save_config_file()

#w.input.acquire_individual('A')
#w.filterer.process()

if app is not None:
    sys.exit(app.exec_())
    
