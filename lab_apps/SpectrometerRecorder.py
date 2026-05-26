import sys,logging,os
from PyQt5 import QtGui, QtWidgets,QtCore
import scipy.io
import pickle
import numpy as np
import yaml
from datetime import datetime
from shutil import copyfile
import pyqtgraph_extended as pg
from lab_apps.gui_elements import SpectrumLogViewer,ContinuousButton,ReferenceControls,wrap_in_panel,SpectrumParameterDisplay
from lab_apps.spectrum_processing import SpectrumProcessor
from lab_apps.data_logging import LoggerWidget

class SpectrometerRecorder(QtGui.QWidget):
    def __init__(self,spectrometer_widget,tag=None,base_path=None,parent=None):
        super().__init__(parent = parent)
        self.base_path = (os.path.join(os.path.expanduser('~'),'Documents','SpectrometerRecorder') if base_path is None else base_path)
        self.tag = ('test' if tag is None else tag)
        self.path = os.path.join(os.path.expanduser('~'),'Documents','SpectrometerRecorder',self.tag)
        self.path_ref = os.path.join(self.path,'references')
        self.path_config = os.path.join(self.path,'config')
        self.spectrometer_widget = spectrometer_widget
        self.continuous_button = ContinuousButton(self.spectrometer_widget.acquire_spectrum,lambda:self.spectrometer_widget.online)
        self.viewer = SpectrumLogViewer()
        self.processor = SpectrumProcessor(self.spectrometer_widget)
        self.logger_widget = LoggerWidget(path=self.path,tag=self.tag,threshold=True)
        self.reference_controls = ReferenceControls(show=False)
        self.parameter_display = SpectrumParameterDisplay()
        self.push_save_config = QtGui.QPushButton('Save config')
        
        hbox = QtGui.QHBoxLayout()
        wrapped_viewer = wrap_in_panel(self.viewer)
        hbox.addWidget(wrapped_viewer)
        vbox = QtGui.QVBoxLayout()
        vbox.addWidget(wrap_in_panel(self.spectrometer_widget,'Spectrometer'))
        vbox.addWidget(wrap_in_panel(self.processor,'Processing'))
        vbox.addWidget(wrap_in_panel(self.logger_widget,'Logging'))
        vbox.addWidget(wrap_in_panel(self.reference_controls,'Reference'))
        vbox.addWidget(wrap_in_panel(self.parameter_display,'Spectrum Parameters'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(wrap_in_panel(self.continuous_button))
        hbox2.addWidget(wrap_in_panel(self.push_save_config))
        vbox.addLayout(hbox2)
        hbox.addLayout(vbox)
        self.setLayout(hbox)
        hbox.setStretchFactor(vbox,1)
        hbox.setStretchFactor(wrapped_viewer,3)
        
        self.reference_controls.setButton.clicked.connect(self.ref_set)
        self.reference_controls.clearButton.clicked.connect(self.ref_clear)
        self.reference_controls.loadButton.clicked.connect(self.ref_load)
        self.reference_controls.saveButton.clicked.connect(self.ref_save)
        
        self.push_save_config.clicked.connect(self.save_config_file)
        
        self.current = dict(wavelengths=None,spectrum=None,datetimestr=None)
        self.reference = dict(wavelengths=None,spectrum=None,datetimestr=None,path=None)
        self.processor.spectrum_acquired.connect(self.update)
        
        self.logger_widget.logTimer.timeout.connect(self.acq_log)
        self.logger_widget.logNowButton.clicked.connect(self.log_current)
        self.logger_widget.active_changed.connect(self.log_active_changed)
        self.log_active_changed()
        self.load_config_file()
        
    def update(self):
        self.current['wavelengths'] = self.processor.wavelengths
        self.current['spectrum'] =self.processor.spectrum
        self.current['datetimestr'] = self.processor.datetime.strftime('%Y%m%d_%H%M%S_%f')
        self.viewer.set_spectrum(**self.current)
        self.parameter_display.set_input(**self.current)
        
    def acquire(self):
        self.spectrometer_widget.acquire_spectrum()
    
    ##Logging
    def acq_log(self):
        old_datetime = self.current['datetimestr']
        self.acquire()
        if self.current['datetimestr'] != old_datetime:
            self.log_current()
        
    def log_current(self):
        if self.current['spectrum'] is None:
            return
        if self.logger_widget.threshold_type.currentText() == 'Peak':
            threshold_val = self.current['spectrum'].max()
        elif self.logger_widget.threshold_type.currentText() == 'Sum':
            threshold_val = self.current['spectrum'].sum()
        else:
            raise Exception('Unknown logging threshold method {0}'.format(self.logger_widget.threshold_type.currentText()))
        if threshold_val >= self.logger_widget.threshold_val.value():
            self.logger_widget.log(self.current.copy())
            
    def log_active_changed(self):
        dict_of_arrays = self.logger_widget.get_dictOfArrays()
        if dict_of_arrays is None:
            self.viewer.set_log(None)
        else:
            self.viewer.set_log(dict_of_arrays['wavelengths'][0],dict_of_arrays['spectrum'],dict_of_arrays['datetime'])
        
    ##Callbacks for reference widget buttons
    def ref_set(self):
        self.reference = self.current.copy()
        self.save_ref_to_file()
        self.viewer.set_reference(**self.reference)
        
    def ref_clear(self):
        self.reference = dict(wavelengths=None,spectrum=None,datetimestr=None,path=None)
        self.viewer.set_reference(**self.reference)
        
    def ref_load(self):
        path = QtGui.QFileDialog.getOpenFileName(directory=self.path)
        if path:
            self.load_ref_from_file(path)
    
    def ref_save(self):
        path = QtGui.QFileDialog.getSaveFileName(directory=self.path)
        if path:
            self.save_ref_to_file(path)

    ##Reference handling
    def save_ref_to_file(self,path=None):
        if path is None:
            #Saves reference upon setting to standard location (log path/references)
            if not os.path.isdir(self.path_ref):
                os.makedirs(self.path_ref)
            savepath = os.path.join(self.path_ref,'ref_'+self.reference['datetimestr'])
            self.reference['path'] = savepath
            scipy.io.savemat(savepath,self.reference,do_compression=True)
        elif path:
            #Saves in custom path
            self.reference['path'] = path
            scipy.io.savemat(path,self.reference,do_compression=True)
        
    def load_ref_from_file(self,path=None):
        if path is None:
            #Loads latest entry from standard path (/logpath/references/) 
            if not os.path.isdir(self.path_ref):
                self.reference = {'x':None,'y':None,'image':None,'datetimestr':None,'path':None}
                return
            contents = os.listdir(self.path_ref)
            if contents:  
                files = [c for c in contents if c.endswith('.mat')]
                timestamps = [datetime.strptime(f[4:-4],'%Y%m%d_%H%M%S_%f') for f in files] #remove ref_ and .mat from filename and convert to datetime object
                timestamps = sorted(timestamps)
                path_latest = os.path.join(self.path_ref,'ref_'+timestamps[-1].strftime('%Y%m%d_%H%M%S_%f')+'.mat')
                fload = scipy.io.loadmat(path_latest)
                self.reference = {'wavelengths':fload['wavelengths'].squeeze(),'spectrum':fload['spectrum'].squeeze(),'datetimestr':fload['datetimestr'][0],'path':path_latest}
            else:
                self.ref_clear()
            self.viewer.set_reference(**self.reference)
        elif path:
            #Loads user-specified file
            fload = scipy.io.loadmat(path)
            self.reference = {'wavelengths':fload['wavelengths'].squeeze(),'spectrum':fload['spectrum'].squeeze(),'datetimestr':fload['datetimestr'][0],'path':path}
            self.viewer.set_reference(**self.reference)
            
    ##Config handling
    def get_config(self):
        return dict(spectrometer=self.spectrometer_widget.get_config(),
                    logger=self.logger_widget.get_config(),
                    processor=self.processor.get_config(),
                    viewer=self.viewer.get_config(),
                    parameter_display=self.parameter_display.get_config(),
                    ref_file=self.reference['path'])
    
    def set_config(self,config):
        self.spectrometer_widget.set_config(config.pop('spectrometer',{}))
        self.logger_widget.set_config(config.pop('logger',{}))
        self.processor.set_config(config.pop('processor',{}))
        self.viewer.set_config(config.pop('viewer',{}))
        self.parameter_display.set_config(config.pop('parameter_display',{}))
        ref_file = config.pop('ref_file',None)
        if ref_file is not None:
            self.load_ref_from_file(ref_file)
        if len(config)>0:
            logger.warning('Found unused config keys: {0}'.format(config.keys()))
        
    def save_config_file(self):
        if not os.path.isdir(self.path_config):
            os.makedirs(self.path_config)
        contents = os.listdir(self.path_config)
        files = [c for c in contents if c.endswith('config.yml')]
        if files:
            copyfile(os.path.join(self.path_config,files[0]),os.path.join(self.path_config,'config.yml.backup'))
        with open(os.path.join(self.path_config,'config.yml'),'w') as file:
            yaml.dump(self.get_config(),file,default_flow_style=False)
            
    def load_config_file(self):
        if not os.path.isdir(self.path_config):
            return
        contents = os.listdir(self.path_config)
        files = [c for c in contents if c.endswith('config.yml')]
        if files:
            with open(os.path.join(self.path_config,'config.yml'),'r') as file:
                config = yaml.load(file)
                if config is not None:
                    self.set_config(config)
    
    def closeEvent(self,event):
        self.save_config_file()
        try:
            self.spectrometer_widget.set_open(False)
        except:
            pass
        event.accept()
        
if __name__=='__main__':
    from hardware.qt.mock import Spectrometer
    app = QtGui.QApplication(sys.argv)
    spec = Spectrometer()
    spec.set_input(spec.wavelengths,np.exp( -((spec.wavelengths-780)/20)**2))
    widget = SpectrometerRecorder(spec)
    widget.show()
    sys.exit(app.exec_())
