import sys,logging,os
from PyQt5 import QtGui, QtWidgets,QtCore
import scipy.io
import pickle
import numpy as np
import pyqtgraph_extended as pg
from lab_apps.gui_elements import SpectrumViewer,SaveControls,ContinuousButton,wrap_in_panel,SpectrumParameterDisplay
from lab_apps.spectrum_processing import SpectrumProcessor
from hardware.qt.mock import Spectrometer as mockSpectrometer


class SpectrometerViewer(QtGui.QWidget):
    """App to view the data from a spectrometer. Post-acquisition processing and saving data are also available."""
    def __init__(self,spectrometer_widget,parent=None):
        super().__init__(parent = parent)
        self.save_options = ['.mat','.mat (raw)','.p','.p (raw)' ,'screenshot']
        self.spectrometer_widget = spectrometer_widget
        self.continuous_button = ContinuousButton(self.spectrometer_widget.acquire_spectrum,lambda:self.spectrometer_widget.online)
        self.viewer = SpectrumViewer()
        self.processor = SpectrumProcessor(self.spectrometer_widget)
        self.save_controls = SaveControls(self.save_options)
        self.parameter_display = SpectrumParameterDisplay()
        
        hbox = QtGui.QHBoxLayout()
        wrapped_viewer = wrap_in_panel(self.viewer)
        hbox.addWidget(wrapped_viewer)
        vbox = QtGui.QVBoxLayout()
        vbox.addWidget(wrap_in_panel(self.spectrometer_widget,'Spectrometer'))
        vbox.addWidget(wrap_in_panel(self.processor,'Processing'))
        vbox.addWidget(wrap_in_panel(self.parameter_display,'Spectrum Parameters'))
        vbox.addWidget(wrap_in_panel(self.save_controls,'Saving'))
        vbox.addWidget(self.continuous_button)
        hbox.addLayout(vbox)
        self.setLayout(hbox)
        
        hbox.setStretchFactor(vbox,1)
        hbox.setStretchFactor(wrapped_viewer,3)
        
        self.save_controls.push_single.clicked.connect(self.save_single)
        self.save_controls.push_sequence.clicked.connect(self.save_sequence)
        
        self.processor.Cropper.current.clicked.connect(self.clicked_crop_current)
        self.processor.Cropper.current.setEnabled(True)
        
        self.current = dict(wavelengths=None,spectrum=None,datetime=None)
        self.processor.spectrum_acquired.connect(self.update)
        
    def update(self):
        self.current['wavelengths'] = self.processor.wavelengths
        self.current['spectrum'] =self.processor.spectrum
        self.current['datetime'] = self.processor.datetime
        self.viewer.set_spectrum(self.current['wavelengths'],self.current['spectrum'])
        self.parameter_display.set_input(**self.current)
        
    def clicked_crop_current(self):
        rect = self.viewer.plot_items['spectrum'].viewRect()
        self.processor.Cropper.set_lims(min=rect.left(),max=rect.right())
        
    def closeEvent(self,event):
        self.spectrometer_widget.close()
        event.accept()
        
    def save_single(self):
        def none_to_empty(d):
            #convert "None"s in a dict (and sub-dicts) to empty arrays to be compatible with savemat
            #Does not currently look inside sequences, so if a variable is e.g. [1,2,3,None], savemat will still fail
            for key1 in d.keys():
                if d[key1] is None:
                    d[key1] = []
                elif isinstance(d[key1],dict):
                    d[key1] = none_to_empty(d[key1])
            return d       
        opts = [self.save_options[i] for i in range(len(self.save_options)) if  self.save_controls.check_option[i].isChecked() ]
        if not opts:
            return
        save_path = self.save_controls.folder_text.toPlainText()
        name = self.save_controls.name_text.toPlainText()
        if not os.path.isdir(save_path):
            os.makedirs(save_path) 
        # save processed spectrum
        if '.mat' in opts:
            configs = dict(processing = self.processor.get_config(), spectrometer = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.processor.wavelengths,
                    spectrum=self.processor.spectrum,
                    datetime = self.processor.datetime.strftime('%Y%m%d_%H%M%S_%f'),
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                scipy.io.savemat(pth,none_to_empty(d),do_compression=True) 
        if '.p' in opts:
            configs = dict(processing = self.processor.get_config(), spectrometer = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.processor.wavelengths,
                    spectrum=self.processor.spectrum,
                    datetime = self.processor.datetime,
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc.p')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                with open(pth,'wb') as file:
                    pickle.dump(d,file)
        # save raw spectrum 
        if '.mat (raw)' in opts:
            configs = dict(spectrometer = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.spectrometer_widget.wavelengths,
                    spectrum=self.spectrometer_widget.spectrum,
                    datetime = self.spectrometer_widget.datetime.strftime('%Y%m%d_%H%M%S_%f'),
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw')
            scipy.io.savemat(pth,none_to_empty(d),do_compression=True)
        if '.p (raw)' in opts:
            configs = dict(spectrometer = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.spectrometer_widget.wavelengths,
                    spectrum=self.spectrometer_widget.spectrum,
                    datetime = self.spectrometer_widget.datetime,
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw.p')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                with open(pth,'wb') as file:
                    pickle.dump(d,file)
        if 'screenshot' in opts:
            pth = os.path.join(save_path,name+'.png')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                QtGui.QPixmap.grabWindow(self.winId()).save(pth , 'png')
            
    def save_sequence(self):
        def none_to_empty(d):
            #convert "None"s in a dict (and sub-dicts) to empty arrays to be compatible with savemat
            for key1 in d.keys():
                if d[key1] is None:
                    d[key1] = []
                elif isinstance(d[key1],dict):
                    d[key1] = none_to_empty(d[key1])
            return d       
        opts = [self.save_options[i] for i in range(len(self.save_options)) if  self.save_controls.check_option[i].isChecked() ]
        if not opts:
            return
        save_path = self.save_controls.folder_text.toPlainText()
        name = self.save_controls.name_text.toPlainText()
        configs_proc = dict(processing = self.processor.get_config(), camera = self.spectrometer_widget.get_config())
        configs_raw = dict(camera = self.spectrometer_widget.get_config())
        num = self.save_controls.spin_sequence.value()
        self.spectrometer_widget.acquire_spectrum()
        self.save_controls.sequence_counter.setText("<font color='Red'>"+('{0}/{1}'.format(1,num))+ "</font>")
        if 'screenshot' in opts:
            QtGui.QPixmap.grabWindow(self.winId()).save(os.path.join(save_path,name+'frame'+str(1)+'.png') , 'png')
        tmp_raw = self.spectrometer_widget.spectrum
        tmp_proc = self.processor.spectrum
        raw = np.zeros(np.append(list(tmp_raw.shape),num))
        proc = np.zeros(np.append(list(tmp_proc.shape),num))
        dt = [self.spectrometer_widget.datetime]
        for i in range(num-1):
            self.spectrometer_widget.acquire_spectrum()
            self.save_controls.sequence_counter.setText("<font color='Red'>"+('{0}/{1}'.format(i+2,num))+ "</font>")
            raw[...,i] = self.spectrometer_widget.spectrum
            proc[...,i] = self.processor.spectrum
            dt.append(self.spectrometer_widget.datetime)
            if 'screenshot' in opts:
                QtGui.QPixmap.grabWindow(self.winId()).save(os.path.join(save_path,name+'frame'+str(i+2)+'.png') , 'png')
        self.save_controls.sequence_counter.setText("<font color='Green'>Done</font>")
        # save processed spectrum
        if '.mat' in opts:
            configs = dict(processing = self.processor.get_config(), camera = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.processor.wavelengths,
                    spectrum=proc,
                    datetime = [d.strftime('%Y%m%d_%H%M%S_%f') for d in dt],
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc_'+str(num)+'frames')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                scipy.io.savemat(pth,none_to_empty(d),do_compression=True) 
        if '.p' in opts:
            configs = dict(processing = self.processor.get_config(), camera = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.processor.wavelengths,
                    spectrum=proc,
                    datetime = dt,
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc_'+str(num)+'frames.p')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                with open(pth,'wb') as file:
                    pickle.dump(d,file)
        # save raw spectrum
        if '.mat (raw)' in opts:
            configs = dict(camera = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.spectrometer_widget.wavelengths,
                    spectrum=raw,
                    datetime = [d.strftime('%Y%m%d_%H%M%S_%f') for d in dt],
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw_'+str(num)+'frames')
            scipy.io.savemat(pth,none_to_empty(d),do_compression=True)
        if '.p (raw)' in opts:
            configs = dict(camera = self.spectrometer_widget.get_config())
            d = dict(wavelengths=self.spectrometer_widget.wavelengths,
                    spectrum=raw,
                    datetime = dt,
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw_'+str(num)+'frames.p')
            ok = True
            if os.path.isfile(pth):
                reply = QtWidgets.QMessageBox.question(self,'File already exists','The file {0} already exists. Overwrite?'.format(pth),
                    QtWidgets.QMessageBox.Yes,QtWidgets.QMessageBox.No)
                ok = reply==QtWidgets.QMessageBox.Yes
            if ok:
                with open(pth,'wb') as file:
                    pickle.dump(d,file)
        
if __name__=='__main__':
    app = QtGui.QApplication(sys.argv)
    spec = mockSpectrometer()
    spec.set_input(spec.wavelengths,np.exp( -((spec.wavelengths-780)/20)**2))
    widget = SpectrometerViewer(spec)
    widget.show()
    sys.exit(app.exec_())
