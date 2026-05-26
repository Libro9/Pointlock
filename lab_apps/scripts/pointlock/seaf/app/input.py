"""SEA-F-SPIDER GUI input subsystem.

Todos:
    * (Done) background trace? store separately and subtract before passing on to the 
    filterer?  a more local solution than propagating it through then subtracting.
    considered individual backgrounds - if there is contamination from the ancillae.
    hasn't been necessary in the past.
    
    * blocker status correct at startup
"""
import numpy as np
import pickle,importlib,logging
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg
import hardware.qt
from physdata import c2pi_nmpfs
from mathx import uniformly_spaced_vector as usv
from ..constants import *
from .mock_trace import MockCameraWidget
from ..shear_cal import ShearCalFit

logger=logging.getLogger(__name__)

class Input(QtCore.QObject):
    """GUI for controlling SEA-F-SPIDER data acquisition.
    
    Responsible for cropping. Displays input, crop boxes, ancillae indicators and
    spectral calibration.
   
    Properties:
        spec_cal (dict): keys:
            omega (sequence): frequency in rad/fs columns of the image
            corr_fac (squence): applied to image to correct spectral response
        x_trace (shape nt):
        y_trace (shape mtx1):
        traces (dict): keys are trace_keys and values are mxn or lxmtxnt where 
            is number of shears. items are absent if not set
        images (dict): keys are trace_keys, but values contain the full image. items
            are absent if not set. Format matches that of camera. Emptied if camera format
            changes.
        channels (dict): keys are filters and blockers, values are dictionaries with
            keys A,B (filters) and A,B,TP (blockers). These keys are defined in 
            the ..constants module.
        omega_A (float): frequency of ancilla A
        Omega (float): omega_B-omega_A
        online (bool): True if ready to acquire
    """  
    # Emitted if the trace has changed (but its shape is the same)
    trace_changed=QtCore.pyqtSignal(tuple)
    # Emitted if x_trace or y_trace changes. All traces will have changed as well
    trace_axes_changed=QtCore.pyqtSignal()
    # Emitted if Omega or Cs changes. Dependent traces are removed from
    # self.traces and self.images.
    shears_changed=QtCore.pyqtSignal()
    # if self.online changes
    online_changed=QtCore.pyqtSignal(bool)
    
    def __init__(self,parent=None,config={},mock=None): 
        super().__init__(parent)
        # Setup spectral calibration
        #   remember this for making config file
        self.spec_cal_filename=config.pop('spec_cal') 
        self.spec_cal=pickle.load(open(self.spec_cal_filename,'rb'))
        # Setup servos
        if mock is not None:
            self.servos=mock
        else:
            ## create motor
            config_maestro=config.pop('maestro')
            from hardware import pololu_maestro_usb
            self.servos=pololu_maestro_usb.Controller(**config_maestro)
        self.servos_extra_time=config.pop('servos_extra_time',0.2)
        self.channels=config.pop('channels')
        self.opened_closed=config.pop('opened_closed')
        self.filter_xs=[self.servos.get_position(self.channels['filters'][name]) for name in ancillae_names]
        # Camera
        if mock is not None:
            self.camera=MockCameraWidget(mock)
        else:
            config_camera=config.pop('camera')
            self.camera_config_class=config_camera.pop('class')
            camera_module_name,camera_class_name=hardware.qt.widget_classes[self.camera_config_class]
            camera_module=importlib.import_module(camera_module_name)
            camera_class=getattr(camera_module,camera_class_name)
            self.camera=camera_class(**config_camera)
        self.camera.online_changed.connect(self.camera_online_changed)
        self.camera.format_changed.connect(self.camera_format_changed)        
        # Setup shear calibration
        config_shear_cal=config.pop('shear_cal',{})
        self.shear_cal_fits=[ShearCalFit(**config_shear_cal.pop(name,{})) for name in ancillae_names]
        if len(config_shear_cal)>0:
            raise ValueError('Unused shear_cal keys %s.'%(', '.join(config_shear_cal.keys())))
        self.shear_cal_points=[([],[]),([],[])]
        # GUI
        self.plots_widget=self._setup_plots(config)
        self.settings_widget=self._setup_settings(config)
        # Misc
        self.num_background_images=config.pop('num_background_images',10)
        self.ancillae_order=config.pop('ancillae_order',1)
        # Finishing up
        if len(config)>0:
            raise ValueError('Unused config keys %s.'%(', '.join(config.keys())))
            
        self.camera_online_changed(self.camera.online)
        self.update_upcon_A()
        self.update_upcon_B()
        self.update_shear_plot()
  
    def _setup_plots(self,config):
        """Make pyqtgraph.GraphicsLayoutWidget showing input plots.
        
        Vertical stack of:
            * image (in pixels)  crop boxes, ancilla, indicators
            * wavelength vs pixels (left y-axis) and response vs pixels (right)
        """
        self.plots={}
        glw=pg.GraphicsLayoutWidget()
        # Input image plot
        plt=glw.addAlignedPlot(labels={'left':'y (pix)'})
        plt.hideAxis('bottom')
        self.plots['image']=plt
        image=plt.image(lut=pg.get_colormap_lut())
        ## ROIs
        config_rois=config.pop('ROIs',{})
        def make_roi(name,color):
            roi=pg.RectROI((0,0),(100,100),sideScalers=True,pen=color)
            default_state=roi.saveState()
            state=config_rois.pop(name,default_state)
            roi.setState(state)
            plt.addItem(roi)
            return roi
        rois={name:make_roi(name,color) for name,color in (('trace','w'),('ancillae','c'))}
        if len(config_rois)>0:
            raise ValueError('ROIs contains unknown keys %s'%(', '.join(config_rois.keys())))
        rois['trace'].sigRegionChangeFinished.connect(self.setup_trace_axes)
        ## Ancillae waelength indicators
        def make_anc_ind(name,color):
            line=pg.InfiniteLine(pen=color,name=name)
            plt.addItem(line)
            return line
        anc_inds=[make_anc_ind(name,color) for name,color in zip(ancillae_names,ancillae_colors_pg)]
        ## Horizontal alignment lines
        config_y_markers=config.pop('y_markers',[])
        def make_marker(y):
            l=pg.InfiniteLine(y,angle=0)
            plt.addItem(l)
            return l
        y_markers=[make_marker(y) for y in config_y_markers]
        self.plots['image']=dict(plot=plt,image=image,rois=rois,ancillae_inds=anc_inds,y_markers=y_markers)
        ### This overwrites the right axis of the plot. Gives a warning but seems to 
        ### cause no ill effects.
        # TODO gives plots the option of not creating an axis.
        glw.addColorBar(image=image,label='Counts',col=2,rowspan=4)
        ### Make the row of the view box stretch more
        glw.setRowStretchFactor(3,glw.ci.currentRow+2)
        glw.nextRows(space=10)
        # Input calibration plot
        ## Wavelength vs x
        plt=glw.addAlignedPlot(labels={'left':'&lambda; (nm)','bottom':'x (pix)'})
        plt.setXLink(self.plots['image']['plot'])
        plt.getAxis('left').setPen('b')
        line=plt.plot(c2pi_nmpfs/self.spec_cal['omega'],pen='b')
        self.plots['wavelength']=dict(plot=plt,line=line)
        ## Correction factor vs x
        plt=pg.add_right_axis(plt,pen='r',label='corr. fac.')
        line=plt.plot(self.spec_cal['corr_fac'],pen='r')
        self.plots['corr_fac']=dict(plot=plt,line=line)
        return glw
        
    def _setup_settings(self,config):
        """Create widget with controls for various settings.
            camera control
            spectral calibration control
            shear calibration
        """
        widget=QtGui.QWidget()
        vbox=QtGui.QVBoxLayout(widget)
        # Camera
        gbox=QtGui.QGroupBox('Camera')
        gbox.setContentsMargins(0,0,0,0)
        vbox2=QtGui.QVBoxLayout(gbox)
        vbox2.addWidget(self.camera)
        gbox.setLayout(vbox2)
        vbox.addWidget(gbox)
        # Unblocked beams
        hbox2=QtGui.QHBoxLayout()
        hbox2.addWidget(QtGui.QLabel('Beams:'))
        def make_blocker(name):
            cb=QtGui.QCheckBox(name)
            cb.stateChanged.connect(lambda state,name=name:self.move_blocker(name,not state))
            hbox2.addWidget(cb)
            return cb
        self.blocker_checkboxes={name:make_blocker(name) for name in blocker_names}
        vbox.addLayout(hbox2)
        # Ancillae acquisition buttons
        hbox2=QtGui.QHBoxLayout()
        hbox2.addWidget(QtGui.QLabel('Ancillae Acquisition'))
        for name,color in zip(('A','B'),ancillae_colors_html):
            button=QtGui.QPushButton(name)
            button.setStyleSheet("background-color: "+color)
            button.clicked.connect(lambda _,name=name: self.acquire_ancilla(name))
            hbox2.addWidget(button)
        vbox.addLayout(hbox2)
        # Upconversion
        gbox=QtGui.QGroupBox('Upconversion')
        gbox.setContentsMargins(0,0,0,0)
        vbox2=QtGui.QVBoxLayout(gbox)
        ## Upconversion and base shear control
        hbox2=QtGui.QHBoxLayout()
        hbox2.addWidget(QtGui.QLabel('A (nm)'))
        sb=QtGui.QSpinBox()
        self.lamb_A_spinbox=sb
        sb.setRange(0,1e9)
        sb.setValue(config.pop('lamb_A',800))
        sb.valueChanged.connect(self.update_upcon_A)
        hbox2.addWidget(sb)
        hbox2.addWidget(QtGui.QLabel('Shear (mrad/fs):'))
        sb=QtGui.QSpinBox()
        self.base_shear_spinbox=sb
        sb.setRange(1,100)
        sb.setValue(config.pop('base_shear',10))
        sb.valueChanged.connect(self.update_upcon_B)
        hbox2.addWidget(sb)
        vbox2.addLayout(hbox2)
        ## Direct motor control
        hbox2=QtGui.QHBoxLayout()
        hbox2.addWidget(QtGui.QLabel('Position:'))
        def make_spinbox(n):
            name=ancillae_names[n]
            hbox2.addWidget(QtGui.QLabel(name+':'))
            sb=QtWidgets.QDoubleSpinBox()
            sb.setRange(0,2**16)
            sb.setValue(self.filter_xs[n])
            sb.valueChanged.connect(lambda x:self.move_filter(name,x=x))
            hbox2.addWidget(sb)
            return sb
        self.filter_x_spinboxes=[make_spinbox(n) for n in range(len(ancillae_names))]
        vbox2.addLayout(hbox2)
        ## Multishears
        hbox2=QtGui.QHBoxLayout()
        hbox2.addWidget(QtGui.QLabel('Multi x:'))
        multishear=config.pop('multishear',[])
        def make_checkbox(n):
            cb=QtGui.QCheckBox(str(n))
            cb.setChecked(n in multishear)
            cb.stateChanged.connect(self.update_upcon_B)
            hbox2.addWidget(cb)
            return cb
        self.multishear_checkboxes=[make_checkbox(n) for n in range(2,6)]
        vbox2.addLayout(hbox2)
        pw=pg.PlotWidget(labels={'left':'&lambda; (nm)','bottom':'motor'})
        plt=pw.getPlotItem()
        def make_curves(name,color):
            fit=pw.plot(pen=color,name=name+' fit')
            points=pw.plot(pen=None,symbol='o',symbolPen=color,symbolBrush=color,name=name+' points')
            pen_inf=pg.mkPen(color,style=pg.DashLine)
            x_ind=pg.InfiniteLine(pen=pen_inf)
            pw.addItem(x_ind)
            lamb_ind=pg.InfiniteLine(angle=0,pen=pen_inf)
            pw.addItem(lamb_ind)
            return fit,points,x_ind,lamb_ind
        fits,points,x_inds,lamb_inds=zip(*[make_curves(name,color) for name,color in zip(ancillae_names,ancillae_colors_pg)])
        self.plots['shear']=dict(plot=plt,fits=fits,points=points,x_inds=x_inds,lamb_inds=lamb_inds)
        vbox2.addWidget(pw)
        gbox2=QtGui.QGroupBox('Calibration')
        gbox2.setContentsMargins(0,0,0,0)
        grid=QtGui.QGridLayout(gbox2)
        grid.addWidget(QtGui.QLabel('Name'),0,0)
        grid.addWidget(QtGui.QLabel('Start'),0,1)
        grid.addWidget(QtGui.QLabel('Stop'),0,2)
        grid.addWidget(QtGui.QLabel('Num'),0,3)
        grid.addWidget(QtGui.QLabel('Scan'),0,4)
        def make_scan(n,name,color,config):
            row=1+n
            grid.addWidget(QtGui.QLabel('<font color='+color+'>'+name+'</font>'),row,0)
            start=QtGui.QSpinBox()
            start.setRange(0,2**16)
            start.setValue(config[0])
            grid.addWidget(start,row,1)
            stop=QtGui.QSpinBox()
            stop.setRange(0,2**16)
            stop.setValue(config[1])
            grid.addWidget(stop,row,2)
            num=QtGui.QSpinBox()
            num.setRange(0,2**16)
            num.setValue(10)
            num.setValue(config[2])
            grid.addWidget(num,row,3)
            scan=QtGui.QPushButton()
            scan.clicked.connect(lambda _,n=n:self.scan_shear(n))
            grid.addWidget(scan,row,4)
            return start,stop,num
        config_scans=config.pop('shear_scan_ranges',{})
        config_scans=[config_scans.pop(name,(0,10,10)) for name in ancillae_names]
        self.shear_scan_ranges=[make_scan(n,name,color,config) for n,(name,color,config) in enumerate(zip(ancillae_names,ancillae_colors_html,config_scans))]
        vbox2.addWidget(gbox2)
        vbox.addWidget(gbox)
        return widget
        
    def camera_online_changed(self,value):
        if value:
            self.camera_format_changed()
        self.online_changed.emit(value)
    
    def camera_format_changed(self):
        logger.debug('self.camera.image.shape=%s',self.camera.image.shape)
        image=self.plots['image']['image']
        image.setImage(self.camera.image.T)
        image.setRect(pg.axes_to_rect(self.camera.x,self.camera.y))
        self.clear_images()
        
    def clear_images(self,emit=True):
        self.images={}
        self.datetimes={}
        self.background_image=None
        self.background_datetime=None
        self.setup_trace_axes()
                    
    def move_blocker(self,name,closed):
        self.servos.set_target(self.channels['blockers'][name],self.opened_closed[name][closed])
        self.blocker_checkboxes[name].setChecked(not closed)
        
    def move_blockers_ancilla(self,name):
        other='B' if name=='A' else 'A'
        self.move_blocker(name,False)
        self.move_blocker(other,True)
        self.move_blocker('TP',True)
        
    def acquire_ancilla(self,name):
        """Respond to user button press.
        
        Assumes filters are in correct position."""
        # Blockers
        self.move_blockers_ancilla(name)
        self.servos.wait_until_at_target(self.servos_extra_time)
        # Get image and load internal store
        self._acquire_ancilla_image()
        
    def _acquire_ancilla_image(self):
        """Assumes blockers are set."""
        self.acquire_image()
        slices=self.plots['image']['rois']['ancillae'].getArraySlice(self.camera.image.T,self.plots['image']['image'],axes=(0,1))[0][::-1]
        # Crop - call np.array because it copies the data
        image=np.array(self.camera.image[slices])
        #y=np.array(self.camera.y[slices[0]])
        x=np.array(self.camera.x[slices[1]])
        marg=image.sum(0)
        ind_max=marg.argmax()
        x_max=x[ind_max]
        omega_max=self.spec_cal['omega'][x_max]
        return c2pi_nmpfs/omega_max*self.ancillae_order
        
    def setup_trace_axes(self):
        self.trace_slices=self.plots['image']['rois']['trace'].getArraySlice(self.camera.image.T,self.plots['image']['image'],axes=(0,1))[0][::-1]
        self.x_trace=np.array(self.camera.x[self.trace_slices[1]])
        self.y_trace=np.array(self.camera.y[self.trace_slices[0]])
        self.traces={key:image[(...,)+self.trace_slices]  for key,image in self.images.items()}
        self.trace_axes_changed.emit()
        
    def acquire_image(self):
        """Acquires an image from the camera and plots it."""
        result=self.camera.acquire_image()
        assert result
        self.plots['image']['image'].setImage(self.camera.image.T,autoLevels=False)
        
    def move_filter(self,name,omega=None,x=None):
        n=ord(name)-ord('A')
        fit=self.shear_cal_fits[n]
        if x is None:
            lamb=c2pi_nmpfs/omega
            x=fit.inverse(lamb)
        if np.isclose(x,self.filter_xs[n]):
            return
        logger.debug('move_filter %s omega=%s x=%s',name,omega,x)
        self.servos.set_target(self.channels['filters'][name],x)
        self.filter_xs[n]=x
        self.filter_x_spinboxes[n].setValue(x)
        self.update_shear_plot()
    
    def acquire(self,arms=None,categ=None):
        if arms=='AB':
            self.acquire_combined(categ)
        elif arms=='BG':
            self.acquire_background()
        elif arms in ('A','B'):
            self.acquire_individual(arms,categ)
        elif arms is None:
            self.acquire_image()
        else:
            raise ValueError('Unknown arms %s'%arms)
            
    def acquire_background(self):
        logger.info('acquiring background (clearing all traces)')
        self.clear_images()
        self.move_blocker('TP',True)
        self.move_blocker('A',True)
        self.move_blocker('B',True)
        self.servos.wait_until_at_target(self.servos_extra_time)
        image=np.zeros(self.camera.image.shape,dtype=float64)
        for _ in range(self.num_background_images):
            self.acquire_image()
            image+=self.camera.image
            QtGui.QApplication.processEvents()
        image/=self.num_background_images
        self.background_image=image
        self.background_datetime=self.camera.datetime
        
            
    def acquire_individual(self,arm,categ=None):
        self.move_blocker('TP',False)
        other='B' if arm=='A' else 'A'
        self.move_blocker(arm,False)
        self.move_blocker(other,True)
        if arm=='A':
            self._acquire_A()
        else:
            self._acquire_B(categ)
    
    def update_upcon_A(self):
        self.omega_A=c2pi_nmpfs/self.lamb_A_spinbox.value()
        self.images={}
        self.traces={}
    
    def update_upcon_B(self):
        self.Omega=self.base_shear_spinbox.value()/1e3
        self.Cs=[1]
        self.Cs+=[n+2 for n,checkbox in enumerate(self.multishear_checkboxes) if checkbox.isChecked()]
        for key in (('B','shear'),('AB','shear')):
            self.images.pop(key,None)
            self.traces.pop(key,None)
        self.shears_changed.emit()
        
    def store_images(self,key,images,datetime):
        """
        Args:
            images (array): 2D or 3D. Underlying data should be 'owned' by us
                i.e. not referencing the camera data buffer (which can be
                overwritten)
        """
        if self.background_image is not None:
            # If images and background_image are both unsigned integers,
            # then subtraction can yield wrap around. So cast images
            # to a signed type:
            dtype=np.result_type(images.dtype,self.background_image,np.int8)
            images=images.astype(dtype,copy=False)
            images=images-self.background_image
        self.images[key]=images
        self.traces[key]=images[(Ellipsis,)+self.trace_slices]
        self.datetimes[key]=datetime
        self.trace_changed.emit(key)
    
    def _acquire_A(self):
        self.move_filter('A',self.omega_A)
        self.servos.wait_until_at_target(self.servos_extra_time)
        self.acquire_image()
        self.store_images(('A',),np.array(self.camera.image,copy=True),self.camera.datetime)
        
    def _acquire_B(self,categ):
        def acquire(omega):
            self.move_filter('B',omega)
            self.servos.wait_until_at_target(self.servos_extra_time)
            self.acquire_image()
            return self.camera.image
        if categ=='calib':
            images=np.array(acquire(self.omega_A),copy=True)
        else:
            # We need to copy self.camera.image after every shear
            images=np.empty((len(self.Cs),)+self.camera.image.shape,dtype=self.camera.image.dtype)
            for n,C in enumerate(self.Cs):
                images[n]=acquire(self.omega_A+C*self.Omega)
                # Process all events - see issue #3
                QtGui.QApplication.processEvents()
        self.store_images(('B',categ),images,self.camera.datetime)
   
    def acquire_combined(self,categ):
        """Acquire AB trace, handling motors, acquisition, storage and signals.
        
        Note QApplication.processEvents is not called.
        
        Args:
            categ (str): 'calib' or 'shear'
        """
        self.move_blocker('TP',False)
        self.move_blocker('A',False)
        self.move_blocker('B',False)
        self.move_filter('A',self.omega_A)
        def acquire(omega_B):
            self.move_filter('B',omega_B)
            self.servos.wait_until_at_target(self.servos_extra_time)
            self.acquire_image()
            return self.camera.image
        if categ=='calib':
            images=np.array(acquire(self.omega_A),copy=True)
        else:
            # We need to copy self.camera.image after every shear
            images=np.empty((len(self.Cs),)+self.camera.image.shape,dtype=self.camera.image.dtype)
            for n,C in enumerate(self.Cs):
                images[n]=acquire(self.omega_A+C*self.Omega)
                # Process all events - see issue #3
                QtGui.QApplication.processEvents()
        self.store_images(('AB',categ),images,self.camera.datetime)
        
    def get_config(self):
        multishear=[n+2 for n,checkbox in enumerate(self.multishear_checkboxes) if checkbox.isChecked()]
        config=dict(spec_cal=self.spec_cal_filename,
                    channels=self.channels,opened_closed=self.opened_closed,
                    servos_extra_time=self.servos_extra_time,
                    ROIs={name:roi.saveState() for name,roi in self.plots['image']['rois'].items()},lamb_A=self.lamb_A_spinbox.value(),
                    base_shear=self.base_shear_spinbox.value(),
                    multishear=multishear,
                    shear_cal={name:shear_cal.kwargs() for name,shear_cal in zip(ancillae_names,self.shear_cal_fits)},
                    shear_scan_ranges={name:[sb.value() for sb in scan] for name,scan in zip(ancillae_names,self.shear_scan_ranges)},
                    y_markers=[marker.pos().y() for marker in self.plots['image']['y_markers']],
                    num_background_images=self.num_background_images,ancillae_order=self.ancillae_order)
        if not isinstance(self.camera,MockCameraWidget):
            config.update(camera={'class':self.camera_config_class})
            config.update(maestro=self.servos.get_config())
        return config
        
    def update_shear_plot(self):
        plot=self.plots['shear']
        iter=zip(ancillae_names,plot['fits'],plot['points'],self.shear_cal_fits,self.shear_cal_points,plot['x_inds'],plot['lamb_inds'],self.filter_xs)
        # Upconversion plot
        for name,fit_plot,points_plot,fit,points,x_ind,lamb_ind,x in iter:
            fit_plot.setData(*fit.get_plot_data())
            points_plot.setData(*points)
            x_ind.setPos(x)
            lamb=fit.eval(x)
            lamb_ind.setPos(lamb)
        # Main plot
        for x,fit,ind in zip(self.filter_xs,self.shear_cal_fits,self.plots['image']['ancillae_inds']):
            lamb=fit.eval(x)
            omega=c2pi_nmpfs/lamb
            # TODO sub-pixel
            x_pix=abs(self.spec_cal['omega']-omega).argmin()
            #x_pix=usv.get_frac_ind(self.spec_cal['omega'],omega)
            ind.setPos(x_pix)
            
    def scan_shear(self,num):
        name='AB'[num]
        self.move_blockers_ancilla(name)
        values=[sb.value() for sb in self.shear_scan_ranges[num]]
        xs=[]
        lambs=[]
        self.shear_cal_points[num]=xs,lambs
        for x in np.linspace(*values):
            self.move_filter(name,x=x)
            self.servos.wait_until_at_target(self.servos_extra_time)
            xs.append(x)
            lambs.append(self._acquire_ancilla_image())
            self.update_shear_plot()
            # Process all events - see issue #3
            QtGui.QApplication.processEvents()
        self.shear_cal_fits[num]=ShearCalFit.fit(xs,lambs)
        self.update_shear_plot()
    
    @property
    def online(self):
        return self.camera.online
        
        
        
        
        
        
        
        
        
        
        
    
    
