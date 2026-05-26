import numpy as np
import scipy.io
import sys,logging,os
from datetime import datetime,timedelta
from math import ceil
from PyQt5 import QtGui, QtWidgets,QtCore

logger = logging.getLogger(__name__)
# logger.setLevel(logging.DEBUG)

class Dict2MatLogger(QtCore.QObject):
    """
    Logging class that logs dictionaries as .mat files
    Loads old logs based on a start and end date and number of logs to be loaded.
    Logs each entry as separate file, no appending to files etc
    """
    active_changed = QtCore.pyqtSignal()
    def __init__(self,tag='Log_Test',path=None):
        super().__init__()
        tag = (tag if tag is not None else 'Log_Test')#default tag
        self.path = (path if path is not None else os.path.join(os.path.expanduser('~'),'Documents',tag) )#default path
        self.tag = tag
        if not os.path.isdir(self.path):
            os.makedirs(self.path)
        self.start = datetime.now()
        self.end = None
        self.num = 0
        self.active = []
        
    def log(self,d):
        if 'datetime' not in d.keys():
            d['datetime'] = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        fname = d['datetime']
        scipy.io.savemat(self.path+'\\'+fname,d,do_compression=True)
        logger.debug('Logged file {0}'.format(fname))
        if self.end == None:
            self.load()
            
    def load(self):
        def equally_spaced_elements(sequence,num):
            if num is 0:
                return []
            if len(sequence) == 0:
                return []
            length = len(sequence)
            if num >= length:
                logger.debug('{0} records requested, only have {1}, returning all of them'.format(num,length))
                return sequence
            inds = np.round(np.linspace(0,length-1,num)).astype('int32')
            ret = [sequence[i] for i in inds]
            logger.debug('Reduced {0} items to {1}'.format(len(sequence),len(ret)))
            return ret
        
        def only_consistent_dimensions(sequence):
            dims = [np.shape(sequence[-1][key]) for key in sequence[-1].keys()]
            consistent = [all( np.array([np.shape(element[key]) for key in element.keys()]) == dims) for element in sequence]
            return sequence[consistent]
        logger.debug('Loading records...')
        if self.end is None:
            end = datetime.now()
            logger.debug('End time for loading is now')
        else:
            end = self.end
            logger.debug('End time for loading is'.format(end.strtime('%Y%m%d_%H%M%S_%f')))
        contents = os.listdir(self.path)
        files = [c for c in contents if c.endswith('.mat')]
        logger.debug('Found {0} .mat files in path {1}'.format(len(files),self.path))
        timestamps = [datetime.strptime(f[0:-4],'%Y%m%d_%H%M%S_%f') for f in files] #remove .mat from end and convert to datetime object
        timestamps = sorted(timestamps)
        inrange = [t for t in timestamps if t>self.start and t<=end]
        logger.debug('Found {0} records in the date range'.format(len(inrange)))
        reduced = equally_spaced_elements(inrange,self.num)
        fpaths = [os.path.join(self.path,r.strftime('%Y%m%d_%H%M%S_%f')+'.mat') for r in reduced]
        self.active = [scipy.io.loadmat(fpaths[i]) for i in range(len(fpaths))]
        logger.debug('Loaded records. Now have {0} active records in memory'.format(len(self.active)))
        [ [self.active[i].pop(x) for x in ['__header__','__globals__','__version__']] for i in range(len(self.active))] #remove extra bits added by loadmat
        for i in range(len(self.active)):
            self.active[i]['datetime'] = self.active[i]['datetime'][0] #loadmat turns a string into an array containing a string, so need to take it out again
        self.active_changed.emit()
        
        
        
    def set_start(self,hour=0,minute=0,second=0,day=1,month=1,year=1,pydatetime=None,reload=True):
        #If pydatetime is given as datetime object, this is used. Otherwise hour, minute etc
        if pydatetime is not None:
            self.start = pydatetime
        else:
            self.start = datetime(year,month,day,hour,minute,second)
        if reload:
            self.load()
    def set_end(self,hour=0,minute=0,second=0,day=1,month=1,year=1,pydatetime=None,now=False,reload=True):
        #If pydatetime is given as datetime object, this is used. Otherwise hour, minute etc
        if now:
            self.end = None
        else:
            if pydatetime is not None:
                self.end = pydatetime
            else:
                self.end = datetime(year,month,day,hour,minute,second)
        if reload:
            self.load()
    def set_num(self,num=0,reload=True):
        self.num = num
        if reload:
            self.load()
    def get_dictOfArrays(self):
        logger.debug('Request for dict of arrays from array of dicts...')
        if not self.active:
            logger.debug('No records loaded.')
            return None
        else:
            def get_dims(d):
                return np.array([ np.shape(d[key]) for key in sorted(d.keys())])
            dims = get_dims(self.active[-1])
            def dims_consistent(item):
                return all( get_dims(item) == dims)
            logger.debug('Dict items and their shapes in latest record:\n' + ''.join(
                ['{0}: {1}\n'.format(key,np.shape(self.active[-1][key])) for key in sorted(self.active[-1].keys())]))
            ret = {key: np.array([item[key] for item in self.active if dims_consistent(item)]) for key in self.active[-1].keys() }
            logger.debug('{0} records loaded. {1} passed check for consistent dimensions'.format(len(self.active),len(ret['datetime'])))
            return ret
            
class LoggerWidget(QtGui.QWidget):
    active_changed = QtCore.pyqtSignal()
    def __init__(self,parent = None,path=None,tag=None,threshold=False):
        super().__init__(parent = parent)
        self.logger = Dict2MatLogger(tag=tag,path=path)
        self.logger.active_changed.connect(self.active_changed.emit)
        vbox = QtGui.QVBoxLayout()
        vbox.setSpacing(2)
        #First row: Controls when to log, and manual log button
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('Period [s]:'))
        self.log_period = QtGui.QSpinBox()
        self.log_period.setMaximum(100000)
        self.log_period.setMinimum(1)
        hbox.addWidget(self.log_period)
        self.log_toggle = QtGui.QCheckBox('Logging')
        hbox.addWidget(self.log_toggle)
        self.logNowButton = QtGui.QPushButton('Log')
        hbox.addWidget(self.logNowButton)
        #Second row: Threshold for logging
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(QtGui.QLabel('Threshold:'))
        self.threshold_type = QtGui.QComboBox()
        self.threshold_type.addItems(['Peak','Sum'])
        hbox.addWidget(self.threshold_type)
        self.threshold_val = QtGui.QSpinBox()
        self.threshold_val.setRange(-1000000,1000000)
        self.threshold_val.setValue(1000)
        hbox.addWidget(self.threshold_val)
        if threshold:
            vbox.addLayout(hbox)
        #Third row: Start time of logs to be loaded
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('Start:'))
        self.startDateTime = QtGui.QDateTimeEdit(QtCore.QDateTime.currentDateTime().addDays(-7))
        hbox.addWidget(self.startDateTime)
        #Fourth row: End time of logs to be loaded
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('End:'))
        self.endNow = QtGui.QCheckBox('Now')
        self.endNow.setChecked(True)
        hbox.addWidget(self.endNow)
        self.endDateTime = QtGui.QDateTimeEdit(QtCore.QDateTime.currentDateTime())
        hbox.addWidget(self.endDateTime)
        #Fifth row: Number of logs to be loaded, and load button
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('Num:'))
        self.num = QtGui.QSpinBox()
        self.num.setValue(20)
        hbox.addWidget(self.num)
        self.reload = QtGui.QPushButton('Load')
        hbox.addWidget(self.reload)
        
        self.setLayout(vbox)
        
        self.logTimer = QtCore.QTimer()
        
        self.startDateTime.dateTimeChanged.connect(self.start_end_changed)
        self.endNow.stateChanged.connect(self.start_end_changed)
        self.reload.clicked.connect(self.logger.load)
        self.num.valueChanged.connect(self.num_changed)
        self.log_period.valueChanged.connect(lambda:self.set_log_period(self.log_period.value()))
        self.log_toggle.stateChanged.connect(lambda:self.set_log_running(self.log_toggle.isChecked()))
        
        self.num_changed()
        self.log_period.setValue(300)
        self.start_end_changed()
        self.logger.load()
    
    def start_end_changed(self):
        self.logger.set_start(pydatetime=self.startDateTime.dateTime().toPyDateTime())
        if self.endNow.isChecked():
            self.logger.set_end(now=True)
        else:
            self.logger.set_end(pydatetime=self.endDateTime.dateTime().toPyDateTime())
    def num_changed(self):
       self.logger.set_num(self.num.value(),reload=False) 
    def set_log_period(self,seconds=300):
        self.logTimer.setInterval(seconds*1000)
    def set_log_running(self,val):
        if val:
            self.logTimer.start()
        else:
            self.logTimer.stop()
    def log(self,d):
        self.logger.log(d)
    
    def get_dictOfArrays(self):
        return self.logger.get_dictOfArrays()
    
    def get_config(self):
        return dict(start=self.logger.start,end=self.logger.end,num=self.logger.num,period=self.logTimer.interval()/1000,logging=self.log_toggle.isChecked(),
            threshold_type = self.threshold_type.currentText(),threshold_val=self.threshold_val.value())
    def set_config(self,config):
        self.startDateTime.setDateTime(config.pop('start',datetime.now() - timedelta(days=7)))
        end = config.pop('end',None)
        if end is None:
            self.endNow.setChecked(True)
        else:
            self.endDateTime.setDateTime(end)
        self.num.setValue(config.pop('num',20))
        self.log_period.setValue(config.pop('period',300))
        self.log_toggle.setChecked(config.pop('logging',False))
        self.threshold_val.setValue(config.pop('threshold_val',1000))
        self.threshold_type.setCurrentIndex(self.threshold_type.findText(config.pop('threshold_type','Peak')))
        self.logger.load()
        if len(config)>0:
            logger.warning('Unused config keys {0}'.format(config.keys()))
    @property
    def active(self):
        return self.logger.active
    @property
    def tag(self):
        return self.logger.tag
    @property
    def path(self):
        return self.logger.path
    
     
if __name__=="__main__":
    o = LoggerWidget(threshold=True)
    o.show()
    # o.set_start(reload=False)
    # o.set_num(5)
