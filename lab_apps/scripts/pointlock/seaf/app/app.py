import os,yaml,pickle,logging
import numpy as np
from decorators import Deferrer,deferred_by_attribute
from PyQt5 import QtGui, QtWidgets,QtCore
import mathx
from .input import Input
from .filtering import FiltererObject
from .reconstructor import ReconstructorObject
from .result import Result
from .offline import InputData
from ..constants import *
import pyqtgraph_extended as pg

logger=logging.getLogger(__name__)
#pg.setConfigOption('background', 'k')
#pg.setConfigOption('foreground', 'w')
#QtGui.QApplication.setFont(pg.QtGui.QFont('Sans Serif',pointSize=10))

class App(QtGui.QWidget):
    """
    Attributes:
        control_gbox (QGroupBox): holds the controls
    """
    def __init__(self,parent=None,mock=None):
        # Configuration
        self.config_filename=os.path.join(os.path.expanduser('~'),'SEAFSPIDER_'+('mock_' if mock is not None else '')+'config.yml')
        if os.path.isfile(self.config_filename):
            logger.info('Loading %s',self.config_filename)
            with open(self.config_filename,'r') as file:
                config=yaml.load(file)
        elif mock is not None:
            logger.info('Using mock config')
            config=mock.make_config()
        else:
            logger.info('No config')
            config={}
        # Subcomponents
        sequence_length=config.pop('sequence_length',1)
        assert sequence_length>0
        self.input=Input(parent,config.pop('input',{}),mock)
        self.filterer=FiltererObject(parent=parent,input=self.input,**config.pop('filterer',{}))
        self.individual_comparer=IndividualComparer()
        self.reconstructor=ReconstructorObject(parent=parent,input=self.input,filterer=self.filterer,**config.pop('reconstructor',{}))
        self.result=Result(self.reconstructor,sequence_length,mock=mock,**config.pop('result',{}))
        self.save_widget=self._make_save_widget(config)
        # Gui
        QtGui.QWidget.__init__(self,parent)   
        self.setWindowTitle('SEA-F-SPIDER')
        hbox=QtGui.QHBoxLayout(self)
        ## Left
        tab=QtGui.QTabWidget()
        hbox.addWidget(tab)
        tab.addTab(self.input.plots_widget,'Input')
        tab.addTab(self.filterer.plots_widget,'Filtering')
        tab.addTab(self.individual_comparer.plots_widget,'Individual')
        tab.addTab(self.reconstructor.plots_widget,'Reconstructor')
        tab.addTab(self.result.plots_widget,'Result')
        ## Right
        vbox=QtGui.QVBoxLayout()
        ### Acquisition
        gbox=QtGui.QGroupBox('Acquisition')
        gbox.setContentsMargins(0,0,0,0)
        self.control_gbox=gbox
        hbox2=QtGui.QHBoxLayout(gbox)
        #### Buttons
        grid=QtGui.QGridLayout()
        grid.addWidget(QtGui.QLabel('Name'),0,0)
        grid.addWidget(QtGui.QLabel('Once'),0,1)
        grid.addWidget(QtGui.QLabel('Single'),0,2)
        grid.addWidget(QtGui.QLabel('Seq.'),0,3)
        self.single_checkboxes={}
        self.sequence_checkboxes={}
        config_single=config.pop('single',{})
        config_set=config.pop('set',{})
        for key in (('BG',),)+trace_keys:
            #grid.addWidget(QtGui.QLabel('<i>%s</i>'%trace_mode.capitalize()),grid.rowCount(),0,1,4,QtCore.Qt.AlignCenter)
            #for key in keys:
            desc='_'.join(key)
            row=grid.rowCount()
            grid.addWidget(QtGui.QLabel(' '.join(key)),row,0)
            button=QtGui.QPushButton()
            button.clicked.connect(lambda _,key=key: self.input.acquire(*key))
            grid.addWidget(button,row,1)
            cb=QtGui.QCheckBox()
            cb.setChecked(config_single.pop(desc,False))
            self.single_checkboxes[key]=cb
            grid.addWidget(cb,row,2)
            cb=QtGui.QCheckBox()
            cb.setChecked(config_set.pop(desc,False))
            self.sequence_checkboxes[key]=cb
            grid.addWidget(cb,row,3)
        hbox2.addLayout(grid)
        #### Single, continuous buttons, and sequence
        vbox2=QtGui.QVBoxLayout()
        button=QtGui.QPushButton('Single')
        button.clicked.connect(self.single)
        vbox2.addWidget(button)
        button=QtGui.QPushButton('Continuous')
        self.continuous_button=button
        button.setCheckable(True)
        button.toggled.connect(self._continuous_toggled)
        vbox2.addWidget(button)
        ##### Sequence
        sequence_gbox=QtGui.QGroupBox('Sequence')
        sequence_gbox.setContentsMargins(0,0,0,0)
        vbox3=QtGui.QVBoxLayout(sequence_gbox)
        ###### Max len and fill button
        hbox3=QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Len:'))
        sb=QtGui.QSpinBox()
        sb.setValue(sequence_length)
        sb.setRange(1,100)
        self.sequence_length_spin_box=sb
        sb.valueChanged.connect(self.clear_sequence)
        hbox3.addWidget(sb)
        butt=QtGui.QPushButton('Fill')
        butt.clicked.connect(self.fill_sequence)
        hbox3.addWidget(butt)
        vbox3.addLayout(hbox3)
        ###### Len and clear button
        hbox3=QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Num:'))
        l=QtGui.QLabel()
        self.sequence_num_valid_label=l
        hbox3.addWidget(l)
        butt=QtGui.QPushButton('Clear')
        butt.clicked.connect(self.clear_sequence)
        hbox3.addWidget(butt)
        vbox3.addLayout(hbox3)
        vbox2.addWidget(sequence_gbox)
        hbox2.addLayout(vbox2)
        vbox.addWidget(gbox)
        ### Processing
        gbox=QtGui.QGroupBox('Processing')
        gbox.setContentsMargins(0,0,0,0)
        grid=QtGui.QGridLayout(gbox)
        grid.addWidget(QtGui.QLabel('Name'),0,0)
        grid.addWidget(QtGui.QLabel('Once'),0,1)
        grid.addWidget(QtGui.QLabel('Always'),0,2)
        #### Filtering
        grid.addWidget(QtGui.QLabel('Filter'),1,0)
        button=QtGui.QPushButton()
        button.clicked.connect(self.filterer.process_input_axes)
        grid.addWidget(button,1,1)
        cb=QtGui.QCheckBox()
        cb.setChecked(config.pop('filter_always',True))
        self.filter_always_checkbox=cb
        cb.stateChanged.connect(self.filter_always_state_changed)
        grid.addWidget(cb,1,2)
        #### Reconstruction
        grid.addWidget(QtGui.QLabel('Reconstruct'),2,0)
        button=QtGui.QPushButton()
        button.clicked.connect(self.reconstructor.reconstruct)
        grid.addWidget(button,2,1)
        cb=QtGui.QCheckBox()
        cb.setChecked(config.pop('reconstruct_always',True))
        self.reconstruct_always_checkbox=cb
        cb.stateChanged.connect(self.reconstruct_always_state_changed)
        grid.addWidget(cb,2,2)
        vbox.addWidget(gbox)
        # ### Single, continuous and set buttons
        # hbox2=QtGui.QHBoxLayout()
        # button=QtGui.QPushButton('Single')
        # button.clicked.connect(self.single)
        # hbox2.addWidget(button)
        # button=QtGui.QPushButton('Continuous')
        # self.continuous_button=button
        # button.setCheckable(True)
        # button.toggled.connect(self._continuous_toggled)
        # hbox2.addWidget(button)
        # button=QtGui.QPushButton('Set')
        # button.clicked.connect(self.set)
        # hbox2.addWidget(button)
        # vbox.addLayout(hbox2)
        ### Settings/controls tab
        tab=QtGui.QTabWidget()
        tab.addTab(self.input.settings_widget,'Input')
        tab.addTab(self.filterer.settings_widget,'Filterer')
        tab.addTab(self.reconstructor.settings_widget,'Reconstructor')
        tab.addTab(self.result.settings_widget,'Result')
        tab.addTab(self.save_widget,'Saving')
        vbox.addWidget(tab)
        hbox.addLayout(vbox)
        hbox.setStretch(0,4)
        hbox.setStretch(1,1)
        
        self.input.trace_changed.connect(self.input_trace_changed)
        self.input.trace_axes_changed.connect(self.input_trace_axes_changed)
        self.input.shears_changed.connect(self.reconstructor.setup_plots)
        
        self.reconstruct_deferrer=Deferrer(remove_duplicates=True)
        self.filterer.filtered_changed.connect(self.filtered_changed)
        self.filterer.filtered_axes_changed.connect(self.filtered_changed)
        self.reconstruction_needed=True
        self.reconstruct_always_state_changed(self.reconstruct_always_checkbox.isChecked())
        self.reconstructor.finished.connect(self.process_reconstruction)
        
        # Continuous timer
        # self.timer=QtCore.QTimer()
        # self.timer.timeout.connect(self.single)

        self.input_online_changed(self.input.online)
        self.input.online_changed.connect(self.input_online_changed)
        
        self.clear_sequence()
        
        if len(config)>0:
            raise ValueError('Unused config keys %s.'%(', '.join(config.keys())))
            
    def get_config(self):
        return dict(input=self.input.get_config(),filterer=self.filterer.get_config(),
            single={'_'.join(key):cb.isChecked() for key,cb in self.single_checkboxes.items()},
            set={'_'.join(key):cb.isChecked() for key,cb in self.sequence_checkboxes.items()},
            filter_always=self.filter_always_checkbox.isChecked(),
            reconstructor=self.reconstructor.get_config(),
            result=self.result.get_config(),
            sequence_length=self.sequence_length_spin_box.value(),
            save_meas_folder=self.save_meas_folder.text(),
            save_meas_filename=self.save_meas_filename.text())
        
    def save_config_file(self):
        stream=yaml.safe_dump(self.get_config())
        logger.info('Saving %s',self.config_filename)
        with open(self.config_filename,'w') as file:
            file.write(stream)
        
    def single(self):
        # try:
        checked_keys=[key for key in (('BG',),)+trace_keys if self.single_checkboxes[key].isChecked()]
        if len(checked_keys)==0:
            # Nothing checked, so just get image (for e.g. alignment)
            self.input.acquire()
        else:
            with self.reconstruct_deferrer:
                length=self.sequence_length_spin_box.value()
                for key in checked_keys:
                    self.input.acquire(*key)
                    if key!=('BG',):
                        if length==1:
                            self.input_sequence_traces[key]=np.array(self.input.traces[key],copy=False,ndmin=4)
                            self.input_sequence_datetimes[key]=self.input.datetimes[key]
                        else:
                            # Insert into sequence
                            if key not in self.input_sequence_traces or not mathx.shapes_equal_trailing(self.input_sequence_traces[key].shape[1:],self.input.traces[key].shape):
                                input_trace=self.input.traces[key]
                                # Sequence runs along -4 axis
                                sequence_trace_shape=(length,)+(3-input_trace.ndim)*(1,)+input_trace.shape
                                self.input_sequence_traces[key]=np.zeros(sequence_trace_shape,dtype=input_trace.dtype)
                                self.input_sequence_datetimes[key]=[[]]*length
                            self.input_sequence_traces[key][self.sequence_n]=self.input.traces[key]
                            self.input_sequence_datetimes[key][self.sequence_n]=self.input.datetimes[key]
                    # Ideally would update GUI, but not process user events to prevent the user
                    # from screwing with things during an acquisition
                    # But there's a bug in Qt so process all events - see issue #3
                    QtGui.QApplication.processEvents()
            
    def process_reconstruction(self,ok):
        self.result.process_reconstruction(self.sequence_n,ok)
        if ok:
            length=self.sequence_length_spin_box.value()
            self._set_sequence_num_valid(min(self._sequence_num_valid+1,length))
            self.sequence_n=(self.sequence_n+1)%length
            
    def _continuous_toggled(self,value):
        logger.info('continuous toggled %s',value)
        while self.continuous_button.isChecked():
            self.single()
            # Process all events - see issue #3
            QtGui.QApplication.processEvents()
    
    def input_online_changed(self,value):
        self.control_gbox.setEnabled(value)

    def input_trace_axes_changed(self):
        if self.filter_always_checkbox.isChecked():
            self.filterer.process_input_axes()
    
    def input_trace_changed(self,key):
        if self.filter_always_checkbox.isChecked():
            self.filterer.process_input(key)
            
    def filter_always_state_changed(self,checked):
        if checked:
            self.filterer.process_input_axes()
    
    def filtered_changed(self,key=None):
        """
        Args:
            key (tuple): trace key, None means assume all changed - but they
            may not necessarily be in self.filtered.filtered
        """
        for indiv_key in (('A',),('B','calib')):
            if key==indiv_key or key is None:
                if key in self.filterer.filtered:
                    data=self.filterer.filtered[indiv_key]
                else:
                    # Must pass empty array of correct size becuase individual
                    # comparer takes marginals
                    data=np.zeros((len(self.filterer.y),len(self.filterer.x)))
                self.individual_comparer.set(indiv_key[0],self.filterer.x,self.filterer.y,data)
        if key is None or key in (('A',),('AB','calib'),('AB','shear')):
            self.reconstruction_input_changed()
    
    @deferred_by_attribute('reconstruct_deferrer')
    def reconstruction_input_changed(self):
        if self.reconstruct_always_checkbox.isChecked():
            self.reconstructor.reconstruct()
        else:
            self.reconstruction_needed=True
            
    def reconstruct_always_state_changed(self,checked):
        if checked and self.reconstruction_needed:
            self.reconstructor.reconstruct()
        
    def _make_save_widget(self,config):
        w=QtGui.QWidget()
        vbox=QtGui.QVBoxLayout(w)
        vbox.setAlignment(QtCore.Qt.AlignTop)
        # Measurement
        gbox=QtGui.QGroupBox('Measurement')
        #gbox.setStyleSheet('QGroupBox { border: 1px solid gray; }')
        #gbox.setFlat(True)
        vbox2=QtGui.QVBoxLayout(gbox)
        ## folder
        hbox=QtGui.QHBoxLayout()
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox.addWidget(QtGui.QLabel('Folder:'))
        butt=QtGui.QPushButton('Browse ...')
        butt.clicked.connect(self.browse_save_meas_folder)
        hbox.addWidget(butt)
        vbox2.addLayout(hbox)
        self.save_meas_folder=QtGui.QLineEdit(config.pop('save_meas_folder',os.path.expanduser("~")))
        vbox2.addWidget(self.save_meas_folder)
        ## file
        vbox2.addWidget(QtGui.QLabel('File:'))
        self.save_meas_filename=QtGui.QLineEdit(config.pop('save_meas_filename','seaf'))
        vbox2.addWidget(self.save_meas_filename)
        butt=QtGui.QPushButton('Save')
        butt.clicked.connect(self.save_meas)
        vbox2.addWidget(butt)
        vbox.addWidget(gbox)
        # Config
        butt=QtGui.QPushButton('Save config')
        butt.clicked.connect(self.save_config_file)
        vbox.addWidget(butt)
            
        return w
        
    def browse_save_meas_folder(self):
        folder=QtGui.QFileDialog.getExistingDirectory(self,'Choose save folder',self.save_meas_folder.text())
        if len(folder)>0:
            self.save_meas_folder.setText(folder)
        
    def save_meas(self):
        filename=os.path.join(self.save_meas_folder.text(),self.save_meas_filename.text()+'.p')
        input=InputData(self.input,self.input_sequence_traces,self.input_sequence_datetimes,filename)
        config=dict(filterer=self.filterer.get_config(),reconstructor=self.reconstructor.get_config(),micron_per_pix=self.result.micron_per_pix)
        file=dict(input=input,config=config)
        logger.info('saving measurement to %s',filename)
        pickle.dump(file,open(filename,'wb'))
        
    def closeEvent(self,event):
        self.save_config_file()
        
    def fill_sequence(self):
        self.clear_sequence()
        self.filter_always_checkbox.setChecked(True)
        self.reconstruct_always_checkbox.setChecked(True)
        # Once-per-sequence acquisitions
        with self.reconstruct_deferrer:
            for key in (('BG',),)+trace_keys:
                checkbox=self.sequence_checkboxes[key]
                if checkbox.isChecked():
                    self.input.acquire(*key)
                    if key!=('BG',):
                        self.input_sequence_traces[key]=self.input.traces[key]
                        self.input_sequence_datetimes[key]=self.input.datetimes[key]
                    # Ideally wouldn't process user events, but see issue #3
                    QtGui.QApplication.processEvents()
            # Defer reconstruction until after first single
            self.single()
        # Remaining singles
        for _ in range(self.sequence_length_spin_box.value()-1):
            self.single()
            
    def clear_sequence(self):
        self.input_sequence_traces={}
        self.input_sequence_datetimes={}
        self._set_sequence_num_valid(0)
        self.sequence_n=0
        self.result.set_sequence_length(self.sequence_length_spin_box.value())
    
    def _set_sequence_num_valid(self,length):
        self._sequence_num_valid=length
        self.sequence_num_valid_label.setText(str(length))
   
class IndividualComparer:
    def __init__(self):
        glw=pg.GraphicsLayoutWidget()
        plots={'A':glw.addAlignedPlot(row=0,col=0),
               'B':glw.addAlignedPlot(row=4,col=0)}
        vplt=glw.addAlignedPlot(row=0,col=3,rowspan=8)
        hplt=glw.addAlignedPlot(row=8,col=0)
        glw.addHorizontalSpacer(10,col=6)
        cbar=glw.addColorBar(row=2,col=7,label='Counts',rowspan=8)
        plots['A'].hideAxis('bottom')
        plots['B'].hideAxis('bottom')
        plots['B'].setXLink(plots['A'])
        hplt.setXLink(plots['B'])
        plots['B'].setYLink(plots['A'])
        vplt.setYLink(plots['B'])
        vplt.hideAxis('left')
        
        glw.setRowStretchFactor(4,2)
        glw.setRowStretchFactor(4,6)
        glw.setColumnStretchFactor(4,1)
        def make_items(name,color):
            im=pg.ImageItem()
            plots[name].addItem(im)
            h=pg.PlotDataItem(pen=color)
            hplt.addItem(h)
            v=pg.PlotDataItem(pen=color)
            vplt.addItem(v)
            return dict(image=im,x_marg=h,y_marg=v)
        self.plots={name:make_items(name,color) for name,color in zip(ancillae_names,ancillae_colors_pg)}
        cbar.setImages([self.plots[name]['image'] for name in ancillae_names])
        self.plots_widget=glw
        
    def set(self,name,x,y,data):
        plots=self.plots[name]
        image=plots['image']
        image.setImage(data.T,autoLevels=False)
        image.setRect(pg.axes_to_rect(x,y))
        plots['x_marg'].setData(x=x,y=data.sum(axis=0))
        plots['y_marg'].setData(y=y.squeeze(),x=data.sum(axis=1))
        
        
