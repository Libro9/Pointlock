import numpy as np
from PyQt5 import QtGui, QtWidgets,QtCore
from hardware.qt import SpectrometerWidget
import copy
import logging,os,sys
import pickle
from datetime import datetime
from collections import deque

logger = logging.getLogger(__name__)
# logger.setLevel(logger.debug)


class SpectrumProcessor(SpectrometerWidget):
    """
    Listens to the actual spectrometer controller. When this acquires a spectrum:
        1. Feeds spectrum into first processor unit
        2. When last processor unit emits its "changed" signal, takes the result and updates its own spectrum
        3. Then emits "spectrum_acquired" signal to notify that an spectrum has been acquired
    """
    def __init__(self,spectrometer,parent=None):
        super().__init__(parent=parent)
        self.spectrometer = spectrometer
        vbox = QtGui.QVBoxLayout()
        vbox.setSpacing(1)
        self.setLayout(vbox)
        self.processors = []
        self.addProcessor(FixedBGRmvr())
        self.addProcessor(EdgeBGRmvr())
        self.addProcessor(Divider())
        self.addProcessor(Thresholder())
        self.addProcessor(Cropper())
        self.addProcessor(RollingAverager())
        
        #If the spectrometer sends its "acquired" signal, feed the spectrum into the first processor
        self.spectrometer.spectrum_acquired.connect(lambda:self.processors[0].set_input(
            Spectrum(self.spectrometer.wavelengths,self.spectrometer.spectrum,self.spectrometer.datetime)))
        #When the last processor has finished, make this the current spectrum (set_spectrum)
        self.processors[-1].changed.connect(lambda:self.set_spectrum(self.processors[-1].output))
        
        self.setMaximumHeight(300)
        
    def addProcessor(self,processor):
        self.processors.append(processor)
        setattr(self,type(processor).__name__,processor)
        self.layout().addWidget(processor)
#        processor.layout().setMargin(1)
        if len(self.processors) >1:
            last_added = self.processors[-2]
            last_added.changed.connect(lambda:processor.set_input(last_added.output))
            last_added.changed.connect(lambda:logger.debug("%s changed" % last_added))
            logger.debug("Connected %s to %s" % (last_added,processor))
    def set_spectrum(self,input):
        if input is None:
            self.spectrum = None
            self.wavelengths = None
            self.datetime = None
        else:
            self.spectrum = input.spectrum
            self.wavelengths = input.wavelengths
            self.datetime = input.datetime
            logger.debug('SpectrumProcessor: emit spectrum_acquired')
            self.spectrum_acquired.emit()   
    def trigger(self):
        self.spectrometer.trigger()
    def wait(self,timeout):
        self.spectrometer.wait(timeout)
    def acquire_spectrum(self,timeout=1000):
        self.spectrometer.acquire_spectrum(timeout)
    def get_config(self):
        c = {type(self.processors[ii]).__name__ : self.processors[ii].get_config() for ii in range(len(self.processors))}
        try:
            c['spectrometer_config'] = self.spectrometer.get_config()
        except AttributeError:
            pass
        return c

    def set_config(self,config):
        for ii in range(len(self.processors)):
            if type(self.processors[ii]).__name__ in config:
                self.processors[ii].set_config(config[type(self.processors[ii]).__name__])
                
    @property
    def online(self):
        return self.spectrometer.online
    @property
    def averaging(self):
        return self.spectrometer.averaging
    @property
    def exposure_time(self):
        return self.spectrometer.exposure_time
        
class Spectrum:
    def __init__(self,wavelengths=None,spectrum=None,datetime=None,info=None):
        self.wavelengths = wavelengths
        self.spectrum = spectrum
        self.datetime = datetime
        self.info = info

class FixedBGRmvr(QtGui.QWidget):
    responded=QtCore.pyqtSignal()
    changed=QtCore.pyqtSignal()
    def __init__(self,parent=None):
        super().__init__(parent=parent)
        self.output = None
        self.input = None
        self.BG = None
        hbox = QtGui.QHBoxLayout()
        self.on = QtGui.QCheckBox('Constant Background removal')
        hbox.addWidget(self.on)
        self.readBG = QtGui.QPushButton('Read')
        hbox.addWidget(self.readBG)
        self.clearBG = QtGui.QPushButton('Clear')
        hbox.addWidget(self.clearBG)
        self.setLayout(hbox)
        self.readBG.clicked.connect(self.clickedRead)
        self.clearBG.clicked.connect(self.clickedClear)
        self.on.stateChanged.connect(self.respond_on)
    def respond_on(self):
        self.proc()
        self.responded.emit()
    def clickedRead(self):
        self.BG = copy.deepcopy(self.input)
        self.proc()
        self.responded.emit()
    def clickedClear(self):
        self.BG = None
        self.proc()
        self.responded.emit()
    def proc(self):
        logger.debug('Fixed BG processing')    
        if self.on.isChecked() and (self.input is not None) and (self.BG is not None) and (self.BG.spectrum.shape==self.input.spectrum.shape):
            self.output = copy.deepcopy(self.input)
            self.output.spectrum = self.input.spectrum - self.BG.spectrum
        else:
            self.output = self.input
        self.changed.emit()
    def set_input(self,input):
        logger.debug('Fixed BG remover input set')
        self.input = input
        self.proc()
    def get_config(self):
        if self.BG is not None:
            pth = os.path.join(os.path.expanduser('~'),'Saved_Backgrounds')
            if not os.path.isdir(pth):
                os.makedirs(pth)
            fname = 'spec_BG_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.bg'
            fpath=os.path.join(pth,fname)
            with open(os.path.join(pth,fpath),'wb') as file:
                pickle.dump(self.BG,file)
        else:
            fpath=None
        return dict(on=self.on.isChecked(),BGfile=fpath)
    def set_config(self,config):
        if config['BGfile'] is not None:
            with open(config['BGfile'],'rb') as file:
                self.BG = pickle.load(file)
        self.on.setChecked(config['on'])
        
def border(x):
    return x[[0,-1]]
class EdgeBGRmvr(QtGui.QWidget):
    responded=QtCore.pyqtSignal()
    changed=QtCore.pyqtSignal()
    def __init__(self,parent=None):
        QtGui.QWidget.__init__(self,parent)
        self.output = None
        self.input = None
        self.on=QtGui.QCheckBox('Edge BG remover',self)
        hbox=QtGui.QHBoxLayout()
        hbox.addWidget(self.on)
        self.setLayout(hbox)
        #signals
        self.on.stateChanged.connect(self.respond_on)
    def respond_on(self):
        self.proc()
        self.responded.emit()
    def proc(self):
        logger.debug('Edge BG processing')
        if self.on.isChecked() and (self.input is not None):
            self.output = copy.deepcopy(self.input)
            self.output.spectrum=self.input.spectrum-np.mean(border(self.input.spectrum))
        else:
            self.output=self.input
        self.changed.emit()
    def set_input(self,input):
        logger.debug('Edge BG remover input set')
        self.input=input
        self.proc()
    def get_config(self):
        return dict(on=self.on.isChecked())
    def set_config(self,config):
        self.on.setChecked(config['on'])
        
class Divider(QtGui.QWidget):
    responded=QtCore.pyqtSignal()
    changed=QtCore.pyqtSignal()
    def __init__(self,parent=None):
        super().__init__(parent=parent)
        self.output = None
        self.input = None
        self.ref = None
        hbox = QtGui.QHBoxLayout()
        self.on = QtGui.QCheckBox('Divide by reference:')
        hbox.addWidget(self.on)
        self.readref = QtGui.QPushButton('Read')
        hbox.addWidget(self.readref)
        self.clearref = QtGui.QPushButton('Clear')
        hbox.addWidget(self.clearref)
        self.setLayout(hbox)
        self.readref.clicked.connect(self.clickedRead)
        self.clearref.clicked.connect(self.clickedClear)
        self.on.stateChanged.connect(self.respond_on)
    def respond_on(self):
        self.proc()
        self.responded.emit()
    def clickedRead(self):
        self.ref = self.input
        self.proc()
        self.responded.emit()
    def clickedClear(self):
        self.ref = None
        self.proc()
        self.responded.emit()
    def proc(self):
        logger.debug('Fixed ref processing')    
        if self.on.isChecked() and (self.input is not None) and (self.ref is not None) and (self.ref.spectrum.shape==self.input.spectrum.shape):
            self.output = copy.deepcopy(self.input)
            zero_indcs = self.ref.spectrum==0
            self.ref.spectrum[zero_indcs]=1
            self.output.spectrum = self.input.spectrum / self.ref.spectrum
            self.output.spectrum[zero_indcs]=0
        else:
            self.output = self.input
        self.changed.emit()
    def set_input(self,input):
        logger.debug('Fixed ref remover input set')
        self.input = input
        self.proc()
    def get_config(self):
        if self.ref is not None:
            pth = os.path.join(os.path.expanduser('~'),'Saved_Backgrounds')
            if not os.path.isdir(pth):
                os.makedirs(pth)
            fname = 'spec_ref_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.ref'
            fpath=os.path.join(pth,fname)
            with open(os.path.join(pth,fpath),'wb') as file:
                pickle.dump(self.ref,file)
        else:
            fpath=None
        return dict(on=self.on.isChecked(),reffile=fpath)
    def set_config(self,config):
        if config['reffile'] is not None:
            with open(config['reffile'],'rb') as file:
                self.ref = pickle.load(file)
        self.on.setChecked(config['on'])
        
class Cropper(QtGui.QWidget):
    responded  = QtCore.pyqtSignal()
    changed=QtCore.pyqtSignal()
    def __init__(self,parent=None):
        super().__init__(parent=parent)
        self.output = None
        self.input = None
        hbox = QtGui.QHBoxLayout()
        self.on = QtGui.QCheckBox('Crop')
        hbox.addWidget(self.on)
        hbox.addWidget(QtGui.QLabel('Min:'))
        self.min = QtGui.QSpinBox()
        hbox.addWidget(self.min)
        hbox.addWidget(QtGui.QLabel('Max:'))
        self.max = QtGui.QSpinBox()
        hbox.addWidget(self.max)
        self.current = QtGui.QPushButton('Current') #this has to be connected from the outside, since the processor does not know anything about display axes
        self.current.setEnabled(False)
        hbox.addWidget(self.current)
        self.setLayout(hbox)
        self.min.setRange(0,100000)
        self.max.setRange(0,100000)
        self.min.valueChanged.connect(self.respond)
        self.max.valueChanged.connect(self.respond)
        self.on.stateChanged.connect(self.respond)
    def respond(self):
        self.proc()
        self.responded.emit()
    def proc(self):
        logger.debug('Cropper processing')
        if self.input is None:
            self.output = self.input
            self.changed.emit()
            return
        if self.on.isChecked():
            self.output = copy.deepcopy(self.input)
            wavelengths_logical = np.logical_and(self.input.wavelengths>=self.min.value(),self.input.wavelengths<=self.max.value()).squeeze()
            self.output.spectrum = self.input.spectrum[wavelengths_logical]
            self.output.wavelengths = self.input.wavelengths[wavelengths_logical]   
            if not len(self.output.spectrum)>1:
                self.output.wavelengths = None
                self.output.spectrum = None
        else:
            self.output = self.input
        self.changed.emit()
    def set_input(self,input):
        logger.debug('Cropper input set')
        self.input=input
        self.proc()
    def get_config(self):
        return dict(on=self.on.isChecked(),min=self.min.value(),max=self.max.value())
    def set_config(self,config):
        self.max.setValue(config['max'])
        self.min.setValue(config['min'])
        self.on.setChecked(config['on'])
    def set_lims(self,min,max):
        self.max.setValue(max)
        self.min.setValue(min)
        
class Thresholder(QtGui.QWidget):
    responded  = QtCore.pyqtSignal()
    changed=QtCore.pyqtSignal()
    def __init__(self,parent=None):
        super().__init__(parent=parent)
        self.output = None
        self.input = None
        hbox = QtGui.QHBoxLayout()
        self.on = QtGui.QCheckBox('Threshold')
        hbox.addWidget(self.on)
        self.thrValue = QtWidgets.QDoubleSpinBox()
        self.thrValue.setRange(-100000000,100000000)
        hbox.addWidget(self.thrValue)
        self.thrAsPercent = QtGui.QCheckBox('% of peak')
        hbox.addWidget(self.thrAsPercent)
        self.setLayout(hbox)
        self.on.toggled.connect(self.respond)
        self.thrAsPercent.toggled.connect(self.respond)
        self.thrValue.valueChanged.connect(self.respond)
    def respond(self):
        self.proc()
        self.responded.emit()
    def proc(self):
        logger.debug('Thresholder processing')
        if self.on.isChecked() and (self.input is not None):
            self.output = copy.deepcopy(self.input)
            if self.thrAsPercent.isChecked():
                thr = self.thrValue.value()/100 * np.max(self.input.spectrum)
            else:
                thr = self.thrValue.value()
            low_val_indices = self.output.spectrum < thr
            self.output.spectrum[low_val_indices] = 0
        else:
            self.output=self.input
        self.changed.emit()
    def set_input(self,input):
        logger.debug('Thresholder input set')
        self.input=input
        self.proc()
    def get_config(self):
        return dict(on=self.on.isChecked(),thrValue=self.thrValue.value(),thrAsPercent=self.thrAsPercent.isChecked())
    def set_config(self,config):
        self.thrValue.setValue(config['thrValue'])
        self.thrAsPercent.setChecked(config['thrAsPercent'])
        self.on.setChecked(config['on'])
        
class RollingAverager(QtGui.QWidget):
    responded  = QtCore.pyqtSignal()
    changed=QtCore.pyqtSignal()
    def __init__(self,parent=None):
        super().__init__(parent=parent)
        self.output = None
        self.input = None
        hbox = QtGui.QHBoxLayout()
        self.on = QtGui.QCheckBox('Rolling average')
        self.num = QtGui.QSpinBox()
        self.num.setRange(1,1000)
        self.num.setValue(10)
        hbox.addWidget(self.on)
        hbox.addWidget(self.num)
        self.setLayout(hbox)
        self.on.toggled.connect(self.respond)
        self.num.valueChanged.connect(self.num_changed)
        self.buffer = deque(maxlen=1)
    def respond(self):
        self.proc()
        self.responded.emit()
    def num_changed(self):
        tmp = self.buffer
        self.clear_buffer()
        for spec in tmp: self.buffer.append(spec)
    def clear_buffer(self):
        self.buffer = deque(maxlen=self.num.value())
    def proc(self):
        if self.on.isChecked() and (self.input is not None):
            self.output = copy.deepcopy(self.input)
            if not all([spec.shape == self.input.spectrum.shape for spec in self.buffer]):
                self.clear_buffer()
            self.buffer.append(self.input.spectrum)
            self.output.spectrum=np.mean(self.buffer,axis=0)
        else:
            self.output = self.input
        self.changed.emit()
    def set_input(self,input):
        logger.debug('RollingAverager input set')
        self.input=input
        self.proc()
    def get_config(self):
        return dict(on=self.on.isChecked(),num=self.num.value())
    def set_config(self,config):
        if 'on' in config:
            self.on.setChecked(config['on'])
        if 'num' in config:
            self.num.setValue(config['num'])
