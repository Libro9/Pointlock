import logging
from datetime import datetime
from ..mock_trace import *
from PyQt5 import QtGui, QtWidgets,QtCore
from hardware.qt import CameraWidget

logger=logging.getLogger(__name__)

class MockCameraWidget(CameraWidget):
    def __init__(self,mock,parent=None):
        super().__init__(parent)
        # GUI
        vbox=QtGui.QVBoxLayout(self)
        ## Row 1
        hbox=QtGui.QHBoxLayout()
        hbox.addWidget(QtGui.QLabel('Noise (cnts): Gauss. (std):'))
        sp=QtGui.QSpinBox()
        sp.setValue(10)
        sp.setRange(0,1e6)
        self.gaussian_noise_spinbox=sp
        hbox.addWidget(sp)
        hbox.addWidget(QtGui.QLabel('Poisson (mean):'))
        sp=QtGui.QSpinBox()
        sp.setValue(10)
        sp.setRange(0,1e6)
        self.poisson_noise_spinbox=sp
        hbox.addWidget(sp)
        vbox.addLayout(hbox)
        ## Row 2
        hbox=QtGui.QHBoxLayout()
        cb=QtGui.QCheckBox('Block anc.')
        cb.setChecked(mock.ancillae_blocked)
        self.ancillae_blocked_checkbox=cb
        cb.stateChanged.connect(mock.set_ancillae_blocked)
        hbox.addWidget(cb)
        vbox.addLayout(hbox)
        # Other
        self.image=np.array([])
        self.mock=mock
        self.online=True
        self.trigger()
        
    def trigger(self):
        mock=self.mock
        if mock.update_needed:
           mock.update()
        noise=self.gaussian_noise_spinbox.value()*np.random.standard_normal(mock.image_0.shape)
        noise+=np.random.poisson(self.poisson_noise_spinbox.value(),mock.image_0.shape)
        dtype=np.uint16
        iinfo=np.iinfo(dtype)
        image=(np.rint(mock.image_0+noise)).clip(iinfo.min,iinfo.max).astype(dtype)
        # To 'challenge' the application, we keep self.image the same object and
        # just overwrite its data, mimicing the behaviour of an efficient
        # camera
        if image.shape==self.image.shape:
            np.copyto(self.image,image)
        else:
            logger.info('mock assigning self.image')
            self.image=image
        self.datetime=datetime.now()
        
    def wait(self,timeout=0):
        return True
        
    @property
    def x(self):
        return self.mock.x
    
    @property
    def y(self):
        return self.mock.y
        
