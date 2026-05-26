import sys,logging,os
from PyQt5 import QtGui, QtWidgets,QtCore
import scipy.io
from shutil import copyfile
import yaml
from datetime import datetime
from lab_apps.gui_elements import BeamRecorderImageViewer,ReferenceControls,ContinuousButton,wrap_in_panel
from hardware.webcam import WebcamWidget
from lab_apps.data_logging import LoggerWidget
from lab_apps.image_processing import ImageProcessorStd_Compact

logger = logging.getLogger(__name__)

class BeamRecorder(QtGui.QWidget):
    def __init__(self,parent=None,showContinuous = True,path=None,tag='test',control_location='bottom'):
        super().__init__(parent = parent)
        ##Create all the controls
        self.viewer = BeamRecorderImageViewer()
        self.camera_widget = WebcamWidget()
        self.ImageProcessor = ImageProcessorStd_Compact(self.camera_widget)
        self.referenceWidget = ReferenceControls()
        self.save_config_button = QtGui.QPushButton("Save config")
        self.logger_widget = LoggerWidget(path=path,tag=tag,threshold=True)
        self.continuous_button  = ContinuousButton(self.acquire,condition=lambda:self.camera_widget.online)
        ##Build GUI
        self.buildGUI(control_location,tag=tag)
        if showContinuous is False:
            self.continuous_button.hide()
        ##Connect GUI
        self.save_config_button.clicked.connect(self.save_config_file)
        self.ImageProcessor.image_acquired.connect(self.update)
        self.referenceWidget.setButton.clicked.connect(self.ref_set)
        self.referenceWidget.clearButton.clicked.connect(self.ref_clear)
        self.referenceWidget.loadButton.clicked.connect(self.ref_load)
        self.referenceWidget.saveButton.clicked.connect(self.ref_save)
        self.referenceWidget.showCheck.toggled.connect(self._ref_show_toggled)
        ##Set up logging
        self.path = self.logger_widget.path
        self.path_ref = os.path.join(self.path,'references')
        self.path_config = os.path.join(self.path,'config')
        self.tag = tag
        self.current =  {'x':None,'y':None,'image':None,'datetime':None}
        self.load_ref_from_file()
        self.logger_widget.logTimer.timeout.connect(self.acq_log)
        self.logger_widget.logNowButton.clicked.connect(self.log_current)
        self.logger_widget.active_changed.connect(self.log_active_changed)
        self.log_active_changed()
        self.load_config_file()
            
    
    def update(self):
        img = self.ImageProcessor.image
        x = self.ImageProcessor.x
        y = self.ImageProcessor.y
        datetimestr = (self.ImageProcessor.datetime.strftime('%Y%m%d %H:%M:%S') if self.ImageProcessor.datetime is not None else None)
        self.current = {'x':self.ImageProcessor.x,'y':self.ImageProcessor.y,'image':self.ImageProcessor.image,'datetime':datetime.now().strftime('%Y%m%d_%H%M%S_%f')}
        self.viewer.setImage(x,y,img,datetimestr = datetimestr)
        
    def acquire(self):
        self.camera_widget.acquire_image()
        
    def acq_log(self):
        old_datetime = self.current['datetime']
        self.acquire()
        if not self.current['datetime'] == old_datetime:
            self.log_current()
        
    def log_current(self):
        if self.current['image'] is None:
            return
        if self.logger_widget.threshold_type.currentText() == 'Peak':
            threshold_val = self.current['image'].max()
        elif self.logger_widget.threshold_type.currentText() == 'Sum':
            threshold_val = self.current['image'].sum()
        else:
            raise Exception('Unknown logging threshold method {0}'.format(self.logger_widget.threshold_type.currentText()))
        if threshold_val >= self.logger_widget.threshold_val.value():
            self.logger_widget.log(self.current.copy())
            
    def log_active_changed(self):
        logArray = self.logger_widget.get_dictOfArrays()
        if logArray is None:
            self.viewer.setLog(None)
        else:
            self.viewer.setLog(logArray['x'][0],logArray['y'][0],logArray['image'],logArray['datetime'])
            
    ##Callbacks for reference widget buttons
    def ref_set(self):
        self.reference = self.current.copy()
        self.save_ref_to_file()
        self._update_ref()
        
    def ref_clear(self):
        self.reference = {'x':None,'y':None,'image':None,'datetime':None,'path':None}
        self._update_ref()
        
    def ref_load(self):
        path = QtGui.QFileDialog.getOpenFileName(directory=self.path)
        if path:
            self.load_ref_from_file(path)
    
    def ref_save(self):
        path = QtGui.QFileDialog.getSaveFileName(directory=self.path)
        if path:
            self.save_ref_to_file(path)
    
    def _ref_show_toggled(self):
        if self.referenceWidget.showCheck.isChecked():
            datetimestr = datetime.strptime(self.reference['datetime'],'%Y%m%d_%H%M%S_%f').strftime('%Y%m%d %H:%M:%S')
            self.viewer.setLogImgOverride(self.reference['x'],self.reference['y'],self.reference['image'],datetimestr)
        else:
            self.viewer.setLogImgOverride(on=False)
    ##Reference handling
    def _update_ref(self):
        if self.reference['x'] is None:
            self.viewer.setRef(None)
        else:
            hData = self.reference['image'].sum(1)
            vData = self.reference['image'].sum(0)
            self.viewer.setRef(self.reference['x'],self.reference['y'],hData,vData)
            
    def save_ref_to_file(self,path=None):
        if path is None:
            #Saves reference upon setting to standard location (log path/references)
            if not os.path.isdir(self.path_ref):
                os.makedirs(self.path_ref)
            savepath = os.path.join(self.path_ref,'ref_'+self.reference['datetime'])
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
                self.reference = {'x':None,'y':None,'image':None,'datetime':None,'path':None}
                return
            contents = os.listdir(self.path_ref)
            if contents:  
                files = [c for c in contents if c.endswith('.mat')]
                timestamps = [datetime.strptime(f[4:-4],'%Y%m%d_%H%M%S_%f') for f in files] #remove ref_ and .mat from filename and convert to datetime object
                timestamps = sorted(timestamps)
                path_latest = os.path.join(self.path_ref,'ref_'+timestamps[-1].strftime('%Y%m%d_%H%M%S_%f')+'.mat')
                fload = scipy.io.loadmat(path_latest)
                self.reference = self.reference = {'x':fload['x'],'y':fload['y'],'image':fload['image'],'datetime':fload['datetime'][0],'path':path_latest}
            else:
                self.reference = {'x':None,'y':None,'image':None,'datetime':None,'path':None}
            self._update_ref()
        elif path:
            #Loads user-specified file
            fload = scipy.io.loadmat(path)
            self.reference = {'x':fload['x'],'y':fload['y'],'image':fload['image'],'datetime':fload['datetime'][0],'path':path}
            self._update_ref()
    ##Config handling
    def get_config(self):
        return dict(camera=self.camera_widget.get_config(),
                    logger=self.logger_widget.get_config(),
                    image_processor=self.ImageProcessor.get_config(),
                    viewer=self.viewer.get_config(),
                    ref_file=self.reference['path'])
    
    def set_config(self,config):
        if 'camera' in config:
            self.camera_widget.set_config(config['camera'])
            pass
        if 'logger' in config:
            self.logger_widget.set_config(config['logger'])
        if 'image_processor' in config:
            self.ImageProcessor.set_config(config['image_processor'])
        if 'viewer' in config:
            self.viewer.set_config(config['viewer'])
        if 'ref_file' in config:
            self.load_ref_from_file(config['ref_file'])
        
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
        event.accept()
                    
    def buildGUI(self,control_location,tag):
        font = QtGui.QFont()
        font.setPointSize(14)
        l = QtGui.QLabel(tag)
        l.setFont(font)
        ##Little hbox for "save config" and "image processing" buttons
        hbox_config = QtGui.QHBoxLayout()
        hbox_config.addWidget(self.ImageProcessor)
        hbox_config.addWidget(self.save_config_button)
        ##vbox containing camera controller, and the little hbox from above
        vbox1 = QtGui.QVBoxLayout()
        vbox1.addWidget(wrap_in_panel(self.camera_widget,'Camera'))
        vbox1.addWidget(wrap_in_panel(hbox_config))
        ##vbox containing logging, reference controls
        vbox2 = QtGui.QVBoxLayout()
        vbox2.addWidget(wrap_in_panel(self.logger_widget,'Logging'))
        vbox2.addWidget(wrap_in_panel(self.referenceWidget,'Reference'))
        ##Build overall layout
        if control_location is 'bottom':
            vbox = QtGui.QVBoxLayout()
            vbox.addWidget(l)
            vbox.addWidget(wrap_in_panel(self.viewer))
            hbox = QtGui.QHBoxLayout()
            hbox.addLayout(vbox1)
            hbox.addLayout(vbox2)
            vbox.addLayout(hbox)
            vbox1.addWidget(wrap_in_panel(self.continuous_button))
            self.setLayout(vbox)
        elif control_location is 'left' or central_location is 'right':
            hbox = QtGui.QHBoxLayout()
            #one column: controls
            vbox = QtGui.QVBoxLayout()
            vbox.addLayout(vbox1)
            vbox.addLayout(vbox2)
            vbox.addWidget(wrap_in_panel(self.continuous_button))
            #second column: Viewer (either left or right)
            if control_location is 'left':
                hbox.addLayout(vbox)
                hbox.addWidget(wrap_in_panel(self.viewer))
            elif control_location is 'right':
                hbox.addWidget(wrap_in_panel(self.viewer))
                hbox.addLayout(vbox)
            self.setLayout(hbox)
            
class TwoBeamRecorder(QtGui.QWidget):
    def __init__(self,parent=None,basepath=None,folders=['cam1','cam2'],tags=['Camera 1','Camera 2'],showContinuous=True):
        super().__init__(parent=parent)
        if basepath is None:
            basepath = os.path.join(os.path.expanduser('~'),'Documents','ThreeBeamRecorder')
        paths = [os.path.join(basepath,folders[i]) for i in range(2)]
        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        self.recorders = [BeamRecorder(showContinuous=False,control_location='bottom',path=paths[i],tag=tags[i]) for i in range(2)]
        for ii in range(2):
            hbox.addWidget(self.recorders[ii])
        hbox = QtGui.QHBoxLayout()
        self.continuous_button = ContinuousButton(self.single,self._run_condition)
        hbox.addWidget(self.continuous_button)
        if not showContinuous:
            self.continuous_button.hide()
        vbox.addLayout(hbox)
        self.setLayout(vbox)
        
    def closeEvent(self,event):
        [self.recorders[i].save_config_file() for i in range(2)]
        event.accept()
        
    def single(self):
            for recorder in self.recorders: recorder.acquire()
            
    def _run_condition(self):
            return any([recorder.camera_widget.online for recorder in self.recorders])
            
class ThreeBeamRecorder(QtGui.QWidget):
    def __init__(self,parent=None,basepath=None,folders=['cam1','cam2','cam3'],tags=['Camera 1','Camera 2','Camera 3']):
        super().__init__(parent=parent)
        if basepath is None:
            basepath = os.path.join(os.path.expanduser('~'),'Documents','ThreeBeamRecorder')
        paths = [os.path.join(basepath,folders[i]) for i in range(3)]
        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        self.recorders = [BeamRecorder(showContinuous=False,control_location='bottom',path=paths[i],tag=tags[i]) for i in range(3)]
        for ii in range(3):
            hbox.addWidget(self.recorders[ii])
        hbox = QtGui.QHBoxLayout()
        self.continuous_button = ContinuousButton(self.single,self._run_condition)
        hbox.addWidget(self.continuous_button)
        vbox.addLayout(hbox)
        self.setLayout(vbox)
        
    def closeEvent(self,event):
        [self.recorders[i].save_config_file() for i in range(3)]
        event.accept()
    
    def single(self):
            for recorder in self.recorders: recorder.acquire()
            
    def _run_condition(self):
            return any([recorder.camera_widget.online for recorder in self.recorders])
                    
class FourBeamRecorder(QtGui.QWidget):
    def __init__(self,parent=None,basepath=None,tab_labels=['Tab 1','Tab2'],folders=['cam1','cam2','cam3','cam4'],tags=['Camera 1','Camera 2','Camera 3','Camera 4']):
        super().__init__(parent=parent)
        if basepath is None:
            basepath = os.path.join(os.path.expanduser('~'),'Documents','FourBeamRecorder')
        paths = [os.path.join(basepath,folders[i]) for i in range(4)]
        self.TwoBeamRecorders = [TwoBeamRecorder(showContinuous=False,basepath=basepath,folders=folders[2*i:2*i+2],tags=tags[2*i:2*i+2]) for i in range(2)]
        self.tabWidget = QtGui.QTabWidget()
        self.recorders = [self.TwoBeamRecorders[0].recorders[0],self.TwoBeamRecorders[0].recorders[1],
                            self.TwoBeamRecorders[1].recorders[0],self.TwoBeamRecorders[1].recorders[1]]
        [self.tabWidget.addTab(self.TwoBeamRecorders[i],tab_labels[i]) for i in range (2)]
        vbox = QtGui.QVBoxLayout()
        vbox.addWidget(self.tabWidget)
        hbox = QtGui.QHBoxLayout()
        self.continuous_button = ContinuousButton(self.acquire_all,self._run_condition)
        hbox.addWidget(self.continuous_button)
        vbox.addLayout(hbox)
        self.setLayout(vbox)
    
    def closeEvent(self,event):
        [self.recorders[i].save_config_file() for i in range(4)]
        event.accept()
                    
    def acquire_all(self):
        [self.recorders[ii].acquire() for ii in range(4)]
        
    def _run_condition(self):
        return any([rec.camera_widget.online for rec in self.recorders])

if __name__=="__main__":
    # Standard 'boilerplate' code, common to all applications
    app = QtGui.QApplication(sys.argv)
    logging.basicConfig()
    logging.getLogger(LoggerWidget.__module__).setLevel(logging.DEBUG)
    # Create widget
    widget=BeamRecorder()
    widget.setWindowTitle('BeamRecorder')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    # More boilerplate
    sys.exit(app.exec_())
