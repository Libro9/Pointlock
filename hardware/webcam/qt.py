import logging, sys
from PyQt5 import QtGui, QtWidgets,QtCore
from hardware.qt import CameraWidget
from hardware.webcam import webcam_opencv

logger = logging.getLogger(__name__)
# logger.setLevel(logging.DEBUG)


class WebcamWidget(CameraWidget):
    """
    Qt Widget for an opencv webcam controller
    For ROI functionality, use an ImageProcessor (opencv only offers post-acquisition cropping anyway)
    """
    def __init__(self,parent = None):
        super().__init__(parent = parent)
        self.controller = webcam_opencv.WebcamController()
        self.destroyed.connect(self.controller.close)
        vbox=QtGui.QVBoxLayout() #main vbox
        ## First row: Select cam, open,running, rescan
        hbox = QtGui.QHBoxLayout()
        self.cam_chooser = QtGui.QComboBox()
        hbox.addWidget(self.cam_chooser)
        self.rescanbutton = QtGui.QPushButton("Rescan")
        self.rescanbutton.clicked.connect(self.rescan)
        hbox.addWidget(self.rescanbutton)
        self.check_open = QtGui.QCheckBox("Open")
        self.check_open.toggled.connect(self.set_open) #the "toggled" signal automatically passes the new isChecked() value to the slot
        hbox.addWidget(self.check_open)
        self.check_running = QtGui.QCheckBox("Running")
        self.check_running.toggled.connect(self.set_online)
        hbox.addWidget(self.check_running)
        vbox.addLayout(hbox)
        ## Second row: Resolution, Exposure time, Gain
        hbox = QtGui.QHBoxLayout()
        self.format_chooser = QtGui.QComboBox()
        self.format_chooser.addItems(webcam_opencv.image_format_names)
        self.format_chooser.setCurrentIndex(webcam_opencv.image_format_names.index('Native'))
        self.format_chooser.currentIndexChanged.connect(lambda indx: self.setFormat(val=self.format_chooser.currentText()))
        hbox.addWidget(self.format_chooser)
        hbox.addWidget(QtGui.QLabel('Exposure:'))
        self.exposure_spinner = QtGui.QSpinBox()
        self.exposure_spinner.setRange(-15,0)
        self.exposure_spinner.setValue(-5)
        self.exposure_spinner.setKeyboardTracking(False)
        self.exposure_spinner.valueChanged.connect(lambda val: self.setExposure(val))
        hbox.addWidget(self.exposure_spinner)
        hbox.addWidget(QtGui.QLabel('Gain:'))
        self.gain_spinner = QtGui.QSpinBox()
        self.gain_spinner.setRange(2,255)
        self.gain_spinner.setValue(128)
        self.gain_spinner.setKeyboardTracking(False)
        self.gain_spinner.valueChanged.connect(lambda val: self.setGain(val))
        hbox.addWidget(self.gain_spinner)
        vbox.addLayout(hbox)
        self.setLayout(vbox)
        self.setMaximumHeight(100)
        
        self.setWindowTitle('Webcam settings')
        
        self.rescan()
        
    def rescan(self):
        self.controller.rescan()
        self.cam_chooser.clear()
        self.cam_chooser.addItems(["Webcam #{0}".format(cam) for cam in self.controller.cams_found])
    
    def set_open(self,val):
        try:
            if val is True:
                if not self.opened:
                    self._open()     
            else:
                if self.opened:
                    self._close()
        finally:
            self.check_open.setChecked(self.opened)
        
    def set_online(self,val):
        if val is True:
            if (not self.online) and self.opened:
                self._start()
        else:
            if self.online:
                self._stop()
        self.check_running.setChecked(self.online)
    
    def _open(self,ext=None):
        #ext: externally supplied camera index
        logger.debug('Opening camera')
        if ext is not None:
            self.cam_chooser.setCurrentIndex(ext)
        indx = self.cam_chooser.currentIndex()
        self.controller.open(indx)
        if self.opened:
            self.setFormat()
            self.setExposure()
            self.setGain()
            self.cam_chooser.setEnabled(False)
    
    def _close(self):
        self.set_online(False)
        self.controller.close()
        self.cam_chooser.setEnabled(True)
        
    def _start(self):
        self.controller.start()
        self.online_changed.emit(self.online)
        
    def _stop(self):
        self.controller.stop()
        self.online_changed.emit(self.online)
    
    def setFormat(self,val=None):
        if not self.opened:
            logger.debug('Camera not opened, cannot set format.')
            return
        if val is None:
            val = self.format_chooser.currentText()
            logger.debug('setFormat: No external value supplied, taking GUI value {0}'.format(val))
        else:
            logger.debug('setFormat: Using externally supplied value {0}.'.format(val))
        format = webcam_opencv.image_formats[val]
        if format != self.controller.image_size:
            logger.debug('Setting format to {0}'.format(val))
            self.controller.set(format=val)
        self.format_changed.emit()
        self.format_chooser.setCurrentIndex(self.format_chooser.findText(val))
        
    def setExposure(self,val=None):
        if val is None:
            val=self.exposure_spinner.value()
        if val != self.controller.exposure_time:
            self.controller.set(exposure_time=val)
        self.exposure_spinner.setValue(int(val))
        
    def setGain(self,val=None):
        if val is None:
            val = self.gain_spinner.value()
        if val != self.controller.gain:
            self.controller.set(gain=val)
        self.gain_spinner.setValue(int(val))
    
    def acquire_image(self,timeout=1000):
        ret = self.controller.acquire_image(timeout)
        if ret:
            self.image_acquired.emit()
        return ret
        
    def trigger(self):
        self.controller.trigger()
        
    def wait(self,timeout=1000):
        ret = self.controller.wait(timeout)
        if ret:
            self.image_acquired.emit()
        return ret
        
    def get_config(self):
        return dict(exposure_time=self.exposure_time,
                    format=self.format,
                    opened=self.opened,
                    online=self.online,
                    gain=self.gain,
                    cam_indx=self.cam_chooser.currentIndex())
    def set_config(self,config):
        if 'cam_indx' in config:
            self.cam_chooser.setCurrentIndex(config['cam_indx'])
        if 'opened' in config:
            self.set_open(config['opened'])
        if 'format' in config:
            self.setFormat(config['format'])
        if 'exposure_time' in config:
            self.setExposure(config['exposure_time'])
        if 'gain' in config:
            self.setGain(config['gain'])
        if 'online' in config:
            self.set_online(config['online'])
        
    @property
    def online(self):
        return self.controller.online
    @property
    def opened(self):
        return self.controller.opened
    @property
    def image(self):
        return self.controller.image
    @property
    def x(self):
        return self.controller.x
    @property
    def y(self):
        return self.controller.y
    @property
    def datetime(self):
        return self.controller.datetime
    @property
    def exposure_time(self):
        return self.controller.exposure_time
    @property
    def gain(self):
        return self.controller.gain
    @property
    def format(self):
        return self.format_chooser.currentText()
        
if __name__=="__main__":
    # Standard 'boilerplate' code, common to all applications
    app = QtGui.QApplication(sys.argv)
    # Create widget
    widget=WebcamWidget()
    widget.setWindowTitle('Webcam Controller')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    # More boilerplate
    sys.exit(app.exec_())
