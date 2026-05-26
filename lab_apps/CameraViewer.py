import sys
import logging
import os
from PyQt5 import QtGui, QtWidgets,QtCore
import scipy.io
import pickle
import numpy as np
import pyqtgraph_extended as pg
from lab_apps.gui_elements import (CameraImageViewer, SaveControls, 
    ContinuousButton, wrap_in_panel)
from lab_apps.image_processing import ImageProcessorStd
from lab_apps.beam_profiling import BeamProfilerWidget

logger = logging.getLogger(__name__)

class CameraViewer(QtGui.QWidget):
    def __init__(self,camera_widget,parent=None):
        super().__init__(parent = parent)
        self.save_options = ['.mat', '.mat (raw)', '.p', '.p (raw)', 'screenshot']
        hbox = QtGui.QHBoxLayout()
        vbox_left = QtGui.QVBoxLayout()
        self.viewer = CameraImageViewer()
        vbox_left.addWidget(wrap_in_panel(self.viewer))
        hbox.addLayout(vbox_left)
        vbox_right = QtGui.QVBoxLayout()
        self.camera_widget = camera_widget
        vbox_right.addWidget(wrap_in_panel(self.camera_widget,'Camera'))
        self.image_processor = ImageProcessorStd(self.camera_widget)
        vbox_right.addWidget(wrap_in_panel(self.image_processor,'Image Processing'))
        self.save_controls = SaveControls(self.save_options)
        vbox_right.addWidget(wrap_in_panel(self.save_controls,'Saving'))
        self.beam_profiler = BeamProfilerWidget(
            self.viewer.mainplot.plots['image'])
        vbox_right.addWidget(self.beam_profiler)
        self.continuous_button = ContinuousButton(self.camera_widget.acquire_image,condition=self._run_condition)
        vbox_right.addWidget(wrap_in_panel(self.continuous_button))
        vbox_right.setAlignment(QtCore.Qt.AlignBottom)
        widget_right = QtGui.QWidget()
        widget_right.setLayout(vbox_right)
        widget_right.setMaximumWidth(400)
        hbox.addWidget(widget_right)
        
        self.save_controls.push_single.clicked.connect(self.save_single)
        self.save_controls.push_sequence.clicked.connect(self.save_sequence)

        self.setLayout(hbox)
        self.image_processor.image_acquired.connect(self.update)
        self.image_processor.Cropper.current.clicked.connect(self.clicked_crop_current)
        self.image_processor.Cropper.current.setEnabled(True)
        
    def save_single(self):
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
        if not os.path.isdir(save_path):
            os.makedirs(save_path) 
        # save processed image
        if '.mat' in opts:
            configs = dict(image_processing = self.image_processor.get_config(), camera = self.camera_widget.get_config())
            d = dict(x=self.image_processor.x,
                    y=self.image_processor.y,
                    image=self.image_processor.image,
                    datetime = self.image_processor.datetime.strftime('%Y%m%d_%H%M%S_%f'),
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc')
            scipy.io.savemat(pth,none_to_empty(d),do_compression=True) 
        if '.p' in opts:
            configs = dict(image_processing = self.image_processor.get_config(), camera = self.camera_widget.get_config())
            d = dict(x=self.image_processor.x,
                    y=self.image_processor.y,
                    image=self.image_processor.image,
                    datetime = self.image_processor.datetime,
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc.p')
            with open(pth,'wb') as file:
                pickle.dump(d,file)
        # save raw image
        if '.mat (raw)' in opts:
            configs = dict(camera = self.camera_widget.get_config())
            d = dict(x=self.camera_widget.x,
                    y=self.camera_widget.y,
                    image=self.camera_widget.image,
                    datetime = self.camera_widget.datetime.strftime('%Y%m%d_%H%M%S_%f'),
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw')
            scipy.io.savemat(pth,none_to_empty(d),do_compression=True)
        if '.p (raw)' in opts:
            configs = dict(camera = self.camera_widget.get_config())
            d = dict(x=self.camera_widget.x,
                    y=self.camera_widget.y,
                    image=self.camera_widget.image,
                    datetime = self.camera_widget.datetime,
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw.p')
            with open(pth,'wb') as file:
                pickle.dump(d,file)
        if 'screenshot' in opts:
            QtGui.QPixmap.grabWindow(self.winId()).save(os.path.join(save_path,name+'.png') , 'png')
            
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
        configs_proc = dict(image_processing = self.image_processor.get_config(), camera = self.camera_widget.get_config())
        configs_raw = dict(camera = self.camera_widget.get_config())
        num = self.save_controls.spin_sequence.value()
        self.camera_widget.acquire_image()
        self.save_controls.sequence_counter.setText("<font color='Red'>"+('{0}/{1}'.format(1,num))+ "</font>")
        if 'screenshot' in opts:
            QtGui.QPixmap.grabWindow(self.winId()).save(os.path.join(save_path,name+'frame'+str(1)+'.png') , 'png')
        tmp_raw = self.camera_widget.image
        tmp_proc = self.image_processor.image
        if '.mat (raw)' in opts or '.p (raw)' in opts:
            raw = np.zeros(np.append(list(tmp_raw.shape),num))
        if '.mat' in opts or '.p' in opts:
            proc = np.zeros(np.append(list(tmp_proc.shape),num))
        dt = [self.camera_widget.datetime]
        for i in range(num-1):
            self.camera_widget.acquire_image()
            self.save_controls.sequence_counter.setText("<font color='Red'>"+('{0}/{1}'.format(i+2,num))+ "</font>")
            if '.mat (raw)' in opts or '.p (raw)' in opts:
                raw[...,i] = self.camera_widget.image
            if '.mat' in opts or '.p' in opts:
                proc[...,i] = self.image_processor.image
            dt.append(self.camera_widget.datetime)
            if 'screenshot' in opts:
                QtGui.QPixmap.grabWindow(self.winId()).save(os.path.join(save_path,name+'frame'+str(i+2)+'.png') , 'png')
        self.save_controls.sequence_counter.setText("<font color='Green'>Done</font>")
        # save processed image
        if '.mat' in opts:
            configs = dict(image_processing = self.image_processor.get_config(), camera = self.camera_widget.get_config())
            d = dict(x=self.image_processor.x,
                    y=self.image_processor.y,
                    image=proc,
                    datetime = [d.strftime('%Y%m%d_%H%M%S_%f') for d in dt],
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc_'+str(num)+'frames')
            scipy.io.savemat(pth,none_to_empty(d),do_compression=True) 
        if '.p' in opts:
            configs = dict(image_processing = self.image_processor.get_config(), camera = self.camera_widget.get_config())
            d = dict(x=self.image_processor.x,
                    y=self.image_processor.y,
                    image=proc,
                    datetime = dt,
                    configs = configs)  
            pth = os.path.join(save_path,name+'_proc_'+str(num)+'frames.p')
            with open(pth,'wb') as file:
                pickle.dump(d,file)
        # save raw image
        if '.mat (raw)' in opts:
            configs = dict(camera = self.camera_widget.get_config())
            d = dict(x=self.camera_widget.x,
                    y=self.camera_widget.y,
                    image=raw,
                    datetime = [d.strftime('%Y%m%d_%H%M%S_%f') for d in dt],
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw_'+str(num)+'frames')
            scipy.io.savemat(pth,none_to_empty(d),do_compression=True)
        if '.p (raw)' in opts:
            configs = dict(camera = self.camera_widget.get_config())
            d = dict(x=self.camera_widget.x,
                    y=self.camera_widget.y,
                    image=raw,
                    datetime = dt,
                    configs = configs)
            pth = os.path.join(save_path,name+'_raw_'+str(num)+'frames.p')
            with open(pth,'wb') as file:
                pickle.dump(d,file)
        
    def clicked_crop_current(self):
        rect = self.viewer.mainplot.plots['image'].viewRect()
        self.image_processor.Cropper.set_lims(xmin=rect.left(),xmax=rect.right(),ymin=rect.top(),ymax=rect.bottom())
        
    def update(self):
        try:
            img = self.image_processor.image
            x = self.image_processor.x
            y = self.image_processor.y
            self.viewer.setImage(x, y, img)
            self.beam_profiler.set_input(x, y, img)
        except Exception as e:
            self.continuous_button.stop()
            raise e
        
    def _run_condition(self):
        return self.camera_widget.online
    
        
if __name__=="__main__":
    from hardware.webcam import WebcamWidget
    # from hardware.EHD_407UV import EHDCamWidget
    app = QtGui.QApplication(sys.argv)
    widget=CameraViewer(WebcamWidget())
    widget.setWindowTitle('CameraViewer')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    sys.exit(app.exec_())
