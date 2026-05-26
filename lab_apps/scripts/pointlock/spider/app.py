# -*- coding: utf-8 -*-
"""Qt application for readout of a 'regular' SPIDER

The upconverted and fundamental spectra are obtained from the same spectrometer, 
with the upconverted being recorded in the second diffraction order.

Features:

* Chirp control and monitoring

The app provides long term monitoring of signal level and pulse parameters. A timer
provides log triggering. Every time a pulse is logged, this timer is reset. When a log
is triggered, the time of the current reconstruction is compared to the current time.
If there are with some threshold (defined in the config file) of one another, then
the current reconstruction is logged. Otherwise, an acquisition and reconstruction
are performed, and the result is logged.

The app also allows feedback control of the chirp through an actuator that moves
e.g. the compressor gratings. The chirp is calculated relative to a reference pulse.
If there is a valid reference pulse, then after every 
reconstruction, the pulse is compared to the reference and the relative phi_2, which
acts as the error signal, is determined. If feedback is active and phi_2 is outside the
'dead zone', the app enters 'correcting' mode. In correcting mode, acquisition and reconstruction
are continuous. If the actuator is not moving, then:
    if phi_2 lies outside the target zone (which is smaller than the 
        dead zone) and the actuator is still, then a move order is given. 
    If phi_2 lies in the target zone, then it leaves correcting mode
    
*** Design thoughts ***
List of required features:
    Display of raw interferograms (red/blue) on same axes. Useful info on plot:
        bandwidths, centroids, lines indicating upconversion
    Display of Fourier transforms, with filters, peak positions (after filtering)
    Time and frequency domain reconstructions
    Spectrometer control, autoadjust?
    Acquire fundamental, acquire upconverted, continuous (in one of those modes)
    Calibration data entry: chirp, upconversion wavelength
    Amplitude and phase of sidebands. Amplitude should show fundamental AC and upconverted AC
        for comparison.
"""
import logging,os,yaml,pickle,time
from datetime import datetime
from collections import deque
from PyQt5 import QtGui, QtWidgets,QtCore
import numpy as np
from scipy.interpolate import interp1d
from scipy.integrate import cumtrapz
from scipy.misc import factorial
import pyqtgraph_extended as pg
import usp,mathx,fourier,mathx.phase
from mathx import uniformly_spaced_vector as usv
from hardware.qt import SpectrometerWidget
from . import *
logger=logging.getLogger(__name__)
moving_grating_sound_path=os.path.join(os.path.dirname(__file__),'moving_grating.wav')

class Processor:
    """Basic 'simple' SPIDER processing
    
    This class performs processing and reconstruction of 'simple' SPIDER data i.e.
    the original SPIDER implementation with time delayed fundamentals, a chirped
    ancillae, and both fundamental and signal interferograms recorded on the same
    1D spectrometer. It is suitable for offline and online (GUI) application. It
    handles multiple measurements simultaneously (vectorized) as long as they
    share common spectrometer wavelength axis, fundamental spectrum, calibration and
    filtering parameters."""
    SIGNAL_ORDER=2
    OMEGA_0_THRESHOLD=0.1  
        
    def __init__(self,ancillae_chirp,omega_ancillae,omega_s=None,spectra_s=None,datetimes_s=None,
        filters_s=None,spectral_rec=None,temporal_rec=None,temporal_tl=None):
        """
        Args:
            ancillae_chirp (scalar): chirp of the ancillae in fs^2
            omega_ancillae (scalar): mean frequency of the ancillae in rad/fs
            TODO...
        """
        self.ancillae_chirp=ancillae_chirp
        self.omega_ancillae=omega_ancillae        
        self.omega_s=omega_s
        if spectra_s is None:
            spectra_s=[None]*2
        self.spectra_s=spectra_s
        if datetimes_s is None:
            datetimes_s=[None]*2
        self.datetimes_s=datetimes_s
        if filters_s is None:
            filters_s=[None]*2
        self.filters_s=filters_s
        self.spectral_rec=spectral_rec
        self.temporal_rec=temporal_rec
        self.temporal_tl=temporal_tl
        self.trans_spectra_s=[None]*2
        self.trans_filtereds_s=[None]*2
        self.filtereds_s=[None]*2
        self.If_threshold=0
        
    def setup_recon_axes(self):
        """Using self.omega_s and self.omega_limit_s, compute self.omega_r and related"""
        inds=[abs(self.omega_s-omega).argmin() for omega in self.omega_limit_s[::-1]]
        omega_limit_r=self.SIGNAL_ORDER*self.omega_limit_s-self.omega_ancillae
        # Create uniformly spaced reconstruction axis
        self.omega_r=np.linspace(*omega_limit_r,max(inds[1]-inds[0]+1,2))
        self.lamb_r=2*np.pi*2.998e2/self.omega_r
        self.ftd_r=fourier.FTD(k=self.omega_r,x_m=0,sign=1)
        self.omega_rs=(self.omega_r+self.omega_ancillae)/self.SIGNAL_ORDER
        self.omega_0_ind=None
        
    def filter(self,mode):
        trans=self.ftd_s.trans(self.spectra_s[mode])
        self.trans_spectra_s[mode]=trans
        trans_filt=trans*self.filters_s[mode]
        self.trans_filtereds_s[mode]=trans_filt
        filt=self.ftd_s.inv_trans(trans_filt)
        self.filtereds_s[mode]=filt
    
    def process_fundamental(self):
        filt=self.filtereds_s[FUNDAMENTAL]
        abs_filt=abs(filt)
        self.fundamental_phase_fit=np.polyfit(self.omega_s,np.unwrap(np.angle(filt)),1,w=abs_filt)
        self.conj_fundamental_carrier_fac=np.exp(-1j*np.polyval(self.fundamental_phase_fit,self.omega_s))
        if self.SIGNAL_ORDER==1:
            self.conj_signal_carrier_fac=self.conj_fundamental_carrier_fac
        elif self.SIGNAL_ORDER==2:
            # Trick from Dorrer 1999 section 4
            self.conj_signal_carrier_fac=np.exp(-1j*np.angle(filt)*2)
        self.tau=abs(self.fundamental_phase_fit[0])
        self.Omega=self.tau/self.ancillae_chirp
        
    def process_signal(self):
        carrier_removed_s=self.filtereds_s[SIGNAL]*self.conj_signal_carrier_fac
        self.filtered_r=mathx.interp1d_polar(self.omega_s[::-1],carrier_removed_s[::-1],
            assume_sorted=True,copy=False)(self.omega_rs)
        If_r=mathx.thresholded(abs(self.filtered_r),level=self.If_threshold)
        try:
            self.omega_centroid=mathx.moment(self.omega_r,mathx.thresholded(If_r,0.1),1)
        except ZeroDivisionError:
            return
        omega_centroid_ind=abs(self.omega_r-self.omega_centroid).argmin()
        if self.omega_0_ind is None or abs(self.omega_centroid-self.omega_r[self.omega_0_ind])>self.OMEGA_0_THRESHOLD:
            self.omega_0_ind=omega_centroid_ind
        phi_filtered_r=np.unwrap(np.angle(self.filtered_r))
        phi_filtered_r-=phi_filtered_r[self.omega_0_ind]
        phif_r=cumtrapz(phi_filtered_r/self.Omega,dx=self.omega_r[1]-self.omega_r[0],initial=0)
        phif_r-=phif_r[self.omega_0_ind]
        domega_r=self.omega_r-self.omega_r[self.omega_0_ind]
        tau_c,phi_c=mathx.phase.optimal_linear_phase(domega_r,If_r**0.5*np.exp(1j*phif_r))
        phif_r-=tau_c*domega_r+phi_c
        self.spectral_rec=self.SPECTRAL_REC_CLASS(self.omega_r,If_r,phif_r,self.omega_0_ind)
        self.temporal_rec=self.spectral_rec.oversample_t(5)
        self.temporal_tl=self.temporal_rec.transform_limited()
    
class SequenceProcessor(Processor):        
    """Specialization of :class:`.Processor' for handling multiple reconstructions.
    TODO: nice plots
    """
    SPECTRAL_REC_CLASS=usp.rec.PolarSpectral1DMultiFrame
    TEMPORAL_REC_CLASS=usp.rec.Temporal1DMultiFrame
    
    def __init__(self,ancillae_chirp,omega_ancillae,omega_s=None,spectra_s=None,datetimes_s=None,
        filters_s=None,spectral_rec=None,temporal_rec=None,temporal_tl=None):
        Processor.__init__(self,ancillae_chirp,omega_ancillae,omega_s,spectra_s,datetimes_s,
            filters_s,spectral_rec,temporal_rec,temporal_tl)
        length=self.spectral_rec.length
        assert len(self.spectra_s[SIGNAL])==length and self.temporal_rec.length==length
        self.length=length
        
class ScalarProcessor(Processor):
    SPECTRAL_REC_CLASS=usp.rec.PolarSpectral1D
    TEMPORAL_REC_CLASS=usp.rec.Temporal1D
    
class AppSequenceProcessor(SequenceProcessor):
    """Allows insertion of :class:`.ScalarProcessor` instances and keeps track of plots."""
    COMMON_ATTRS='omega_s','filters_s','ancillae_chirp','omega_ancillae','omega_r','omega_0_ind'
    
    def __init__(self,ancillae_chirp,omega_ancillae,spectral_plot,temporal_plot,key,omega_s=None,spectra_s=None,
        datetimes_s=None,filters_s=None,spectral_rec=None,temporal_rec=None,temporal_tl=None):
        SequenceProcessor.__init__(self,ancillae_chirp,omega_ancillae,omega_s,spectra_s,
            datetimes_s,filters_s,spectral_rec,temporal_rec,temporal_tl)
        self.next=0
        self.num_valid=0
        self.spectral_plot=spectral_plot
        self.temporal_plot=temporal_plot
        self.key=key
        
    def insert_scalar(self,scalar):
        """Assign all results from scalar to next index.
        Args:
            scalar (ScalarProcessor): source
            n (int): sequence index to assign to 
        """
        assert self.compatible(scalar)
        n=self.next
        self.spectra_s[SIGNAL][n]=scalar.spectra_s[SIGNAL]
        self.datetimes_s[SIGNAL][n]=scalar.datetimes_s[SIGNAL]
        self.spectral_rec.set_pulse(n,scalar.spectral_rec)
        self.temporal_rec.set_pulse(n,scalar.temporal_rec)
        self.temporal_tl.set_pulse(n,scalar.temporal_tl)
        key=(self.key,n)
        scalar.spectral_rec.set_usp_plot(self.spectral_plot,key,pen='b')
        scalar.temporal_rec.set_usp_plot(self.temporal_plot,key,pen='b')
        scalar.temporal_tl.set_usp_plot(self.temporal_plot,(self.key+'-tl',n),pen=pg.mkPen('k',style=pg.DashLine))
        self.next=(self.next+1)%self.length
        self.num_valid=min(self.num_valid+1,self.length)
        
    def compatible(self,other):
        return all(np.array_equal(getattr(self,attr),getattr(other,attr)) for attr in self.COMMON_ATTRS) and\
            np.array_equal(self.spectra_s[FUNDAMENTAL],other.spectra_s[FUNDAMENTAL])

    def clear_plots(self):
        for n in range(self.num_valid):
            self.spectral_plot.remove_pulse((self.key,n))
            self.temporal_plot.remove_pulse((self.key,n))
            self.temporal_plot.remove_pulse((self.key+'-tl',n))
            
class App(QtGui.QWidget,ScalarProcessor):
    """GUI for controlling a basic SPIDER.
    
    GUI has tab widget with plots on LHS, and controls on RHS.
    
    At startup and upon exit, state is loaded and saved in two files: the config_file
    (YAML) and the data_file (pickle containing current input spectra).
    
    Plots tab widget:
        Input: raw spectra from spectrometer - upconverted (2nd order) and fundamental. Some
            numbers - centroids, bandwidths. Vertical lines indicating upconversion
            frequencies. Want this to occupy whole space for easy viewing
        Processing: Fourier transforms with filters indicated. Also comparison of
            fundamental and upconverted AC amplitudes
        Results: time and frequency domain ultrafast pulse plot, with buffer.
    Controls tab widget:
        acquire upcon, acquire fund buttons, upcon/fund mode toggle, continuous button
        buffer controls
        spectrometer controls
        filtering controls
        calibration controls
        
    Attributes:
        spectrum_lines: 2-sequence of pg.PlotDataItem
        ancillae_lines: 2-sequence of vertical pg.InfiniteLines
        ancillae_chirp_widget: QDoubleSpinBox of ancillae chirp in fs^2
        ancillae_wavelength_widget: QDoubleSpinBox of mean wavelength of ancillae (nm)
        TODO
    """
    
    SPECTRUM_COLORS='r','b'
    FILTER_COLORS=(255,0,0,64),(0,0,255,64)
    MOCK_COLOR='c'
    REFERENCE_COLOR_TUPLE=255,127,14
    REFERENCE_COLOR_NAME='orange'
    REFERENCE_COLOR_HEX='FF9F2E'
    
    def __init__(self,spectrometer_class=None,path=None,mock_class=MockSetup,actuator=None,parent=None):
        """Create spectrometer, build GUI, load config file.
        
        Args:
            spectrometer_class (:class:`hardware.qt.SpectrometerWidget): instantiated
                and added to the GUI. If None, a mock is used instead.
            path (str): root path for config and data files
            parent (QtGui.QWidget): parent widget
            mock_class: mock setup class - either MockSetup or MockSetupGUI
            actuator: :class:`.AbsoluteStage` for controlling chirp
        """
        QtGui.QWidget.__init__(self,parent)
        # The non-none-ness of self.actuator defines whether an actuator is present throughout.
        self.actuator=actuator
        # Setup path
        if path is None:
            folder='SPIDER'
            if spectrometer_class is None:
                folder+='_mock'
            path=os.path.join(os.path.expanduser('~'),folder)
        self.path=path
        # Load config file if any
        try:
            with open(self.config_path,'r') as file:
                logger.info('Loading %s',self.config_path)
                config=yaml.load(file)
        except FileNotFoundError:
            config={}
        if spectrometer_class is None:
            self.mock=mock_class(config.pop('mock',{}))
            self.spectrometer=self.mock.spectrometer
        else:
            self.mock=None
            self.spectrometer=spectrometer_class(config.pop('spectrometer',{}))
        sequence_length=config.pop('sequence_length',10)    
        ScalarProcessor.__init__(self,config.pop('ancillae_chirp',150000),config.pop('omega_ancillae',2.35462))
        # Setup GUI
        hbox=QtGui.QHBoxLayout()
        self.setLayout(hbox)
        ## Plots
        tab=QtGui.QTabWidget()
        hbox.addWidget(tab)
        ### Input
        glw=pg.GraphicsLayoutWidget()
        tab.addTab(glw,'Input')
        plot=glw.addAlignedPlot(labels={'bottom':'&lambda; (nm)','left':'Intensity (counts)'})
        self.input_plot=plot
        pg.addLegend(plot,offset=(-5,5),vertical_spacing=0,margins=(0,0,0,0))
        self.spectrum_lines=[plot.plot(pen=pg.mkPen(color,width=2)) for color in self.SPECTRUM_COLORS]
        def make_ancilla_line():
            line=pg.InfiniteLine(angle=90,pen='k')
            plot.addItem(line)
            return line
        self.ancillae_lines=[make_ancilla_line() for _ in range(2)]
        region=pg.LinearRegionItem(config.pop('limit_region',(700,900)),brush=(0,0,0,32))
        self.limit_region=region
        plot.addItem(region)
        region.sigRegionChangeFinished.connect(self.respond_limit_region_changed)
        ### Processing
        glw=pg.GraphicsLayoutWidget()
        glw.ci.setContentsMargins(0,0,0,0)
        tab.addTab(glw,'Processing')
        #### Fourier transforms
        plot=glw.addAlignedPlot(labels={'bottom':'k (nm<sup>-1</sup>)','left':'Amplitude'},title='Fourier transforms')
        self.transform_lines=[plot.plot(pen=color) for color in self.SPECTRUM_COLORS]
        filter_regions=config.pop('filter_regions',((0.3,0.9),(0.6,1.8)))
        def make_filter_region(num):
            region=pg.LinearRegionItem(values=filter_regions[num],brush=self.FILTER_COLORS[num])
            plot.addItem(region)
            region.sigRegionChangeFinished.connect(lambda:self.calc_filter(num))
            return region
        self.filter_regions=[make_filter_region(num) for num in range(2)]
        glw.nextRows()
        #### Filtered amplitude and phase
        gl=glw.addLayout(colspan=3)
        gl.setContentsMargins(0,0,0,0)
        #### Filtered amplitude
        plot=gl.addAlignedPlot(labels={'bottom':'&lambda; (nm)','left':'Amplitude'},title='Filtered amplitude')
        self.filtered_amplitude_lines=[plot.plot(pen=pg.mkPen(color)) for color in self.SPECTRUM_COLORS]
        #### Filtered phase
        plot=gl.addAlignedPlot(labels={'bottom':'&lambda; (nm)','left':'Phase (&pi;)'},title='Filtered phase')
        self.filtered_phase_lines=[plot.plot(pen=pg.mkPen(color)) for color in self.SPECTRUM_COLORS]
        ### Results
        glw=pg.GraphicsLayoutWidget()
        tab.addTab(glw,'Reconstruction')
        #### Spectral
        self.spectral_plot=usp.plot.StackedFrequency(gl=glw.ci,domain='lambda')
        self.spectral_phase_fit_line=self.spectral_plot.plots.phase.plot(pen='r')
        #### Temporal
        self.temporal_plot=usp.plot.StackedTemporal(gl=glw.ci)
        #### Mock
        if self.mock is not None:
            self.spectral_plot.set_pulse('mock',pen=pg.mkPen(self.MOCK_COLOR,width=2))
            self.temporal_plot.set_pulse('mock',pen=pg.mkPen(self.MOCK_COLOR,width=2))
        ### Log
        glw=pg.GraphicsLayoutWidget()
        tab.addTab(glw,'Log')
        self.log_curves={}
        #### Peak signal
        plot=glw.addAlignedPlot(labels={'left':'Peak signal'})
        self.peak_signal_plot=plot
        self.log_curves['peak_signal']=plot.plot([],[],pen='k')
        plot.hideAxis('bottom')
        glw.nextRows()
        glw.addVerticalSpacer(10)
        glw.nextRow()
        last_plot=plot
        #### Centre wavelength
        plot=glw.addAlignedPlot(labels={'left':'Centre wavelength (nm)'})
        self.centre_wavelength_plot=plot
        self.log_curves['centre_wavelength']=plot.plot([],[],pen='b')
        plot.getAxis('left').setPen('b')
        plot.hideAxis('bottom')
        plot.setXLink(last_plot)
        last_plot=plot
        #### Bandwidth
        plot=pg.add_right_axis(self.centre_wavelength_plot,'r','FWHM bandwidth (nm)')
        self.bandwidth_plot=plot
        self.log_curves['bandwidth']=plot.plot([],[],pen='r')
        glw.nextRows()
        glw.addVerticalSpacer(10)
        glw.nextRow()
        #### FWHM
        plot=glw.addAlignedPlot(labels={'left':'FWHM duration (fs)'})
        self.duration_plot=plot
        plot.getAxis('left').setPen('b')
        plot.setXLink(last_plot)
        plot.hideAxis('bottom')
        self.log_curves['duration']=plot.plot([],[],pen='b')
        last_plot=plot
        #### chirp
        plot=pg.add_right_axis(self.duration_plot,'r','Spectral chirp (fs<sup>2</sup>)')
        self.chirp_plot=plot
        self.log_curves['chirp']=plot.plot([],[],pen='r')
        glw.nextRows()
        glw.addVerticalSpacer(10)
        glw.nextRow()
        #### Chirp difference
        time_axis=pg.TimeAxisItem('bottom')
        plot=glw.addAlignedPlot(labels={'left':'Chirp difference (fs<sup>2</sup>)'},axisItems={'bottom':time_axis})
        self.chirp_difference_plot=plot
        plot.getAxis('left').setPen('k')
        plot.setXLink(last_plot)
        self.log_curves['difference']=plot.plot([],[],pen='k')
        last_plot=plot
        glw.nextRows()
        glw.addItem(time_axis,col=1)
        ## Controls
        vbox=QtGui.QVBoxLayout()
        vbox.setAlignment(QtCore.Qt.AlignTop)
        hbox.addLayout(vbox)
        vbox.addWidget(self.spectrometer)
        ### Acquisition
        gbox=QtGui.QGroupBox('Acquisition')
        vbox.addWidget(gbox)
        vbox2=QtGui.QVBoxLayout()
        gbox.setLayout(vbox2)
        #### Row 1 - controls
        hbox2=QtGui.QHBoxLayout()
        vbox2.addLayout(hbox2)
        ##### Acquire fundamental
        butt=QtGui.QPushButton('Fund.')
        self.fundamental_button=butt
        butt.setToolTip('Acquire fundamental spectrum from spectrometer, process it, and update the reconstruction.\n'
                        'This also updates the calibration time delay and, in combination with the given ancillae\n'
                        'chirp, the spectral shear.')
        hbox2.addWidget(butt)
        butt.clicked.connect(lambda:self.single(FUNDAMENTAL))
        ##### Acquire signal
        butt=QtGui.QPushButton('Signal')
        hbox2.addWidget(butt)
        butt.clicked.connect(lambda:self.single(SIGNAL))
        butt.setToolTip('Acquire upconverted spectrum from spectrometer, process it, and update the reconstruction.')
        ##### Continuous toggle
        cb=QtGui.QCheckBox('Continuous')
        self.continuous_checkbox=cb
        cb.setToolTip('Continuously acquire and process the spectrum given by the drop-down menu to the right.')
        cb.stateChanged.connect(self._continuous_toggled)
        hbox2.addWidget(cb)
        ##### Continuous mode combo
        pop=QtGui.QComboBox()
        self.continuous_mode=pop
        hbox2.addWidget(pop)
        pop.addItem('Fund.')
        pop.addItem('Signal')
        pop.setCurrentIndex(config.pop('continuous_mode',SIGNAL))
        pop.currentIndexChanged.connect(self.respond_continuous_mode_changed)
        pop.setToolTip('Determines which spectrum is acquired in continuous mode.')
        ##### Additional options dialog box
        self.acquisition_options=self.make_acquisition_options(config)
        butt=QtGui.QPushButton('...')
        butt.setToolTip('Shows dialog box with additional acquisition options.')
        hbox2.addWidget(butt)
        butt.clicked.connect(self.acquisition_options.show)
        #### Row 2 - info
        lab=QtGui.QLabel()
        self.acquisition_info=lab
        vbox2.addWidget(lab)
        ### Sequence
        gbox=QtGui.QGroupBox('Sequence')
        vbox.addWidget(gbox)
        hbox2=QtGui.QHBoxLayout()
        gbox.setLayout(hbox2)
        #### Length selector
        hbox2.addWidget(QtGui.QLabel('Len:'))
        sb=QtGui.QSpinBox()
        sb.setValue(sequence_length)
        sb.setRange(1,100)
        self.sequence_length_spin_box=sb
        sb.valueChanged.connect(self.clear_sequence)
        hbox2.addWidget(sb)
        sb.setToolTip('Number of reconstructions to store and display simultaneously.')
        #### Fill
        butt=QtGui.QPushButton('Fill')
        butt.clicked.connect(self.fill_sequence)
        hbox2.addWidget(butt)
        butt.setToolTip('Acquire a full sequence of measurements.')
        #### Valid length indicator
        hbox2.addWidget(QtGui.QLabel('Num:'))
        l=QtGui.QLabel()
        self.sequence_num_valid_label=l
        hbox2.addWidget(l)
        l.setToolTip('Number of reconstructions in the sequence')
        #### Clear
        butt=QtGui.QPushButton('Clear')
        butt.clicked.connect(self.clear_sequence)
        hbox2.addWidget(butt)
        butt.setToolTip('Clear the squence of all measurements.')
        ### Calibration
        hbox2=QtGui.QHBoxLayout()
        vbox.addLayout(hbox2)
        #### Chirp
        hbox2.addWidget(QtGui.QLabel('Ancillae: chirp (fs<sup>2</sup>):'))
        sb=QtWidgets.QDoubleSpinBox()
        self.ancillae_chirp_widget=sb
        hbox2.addWidget(sb)
        sb.setRange(-1e6,1e6)
        sb.setValue(self.ancillae_chirp)
        sb.valueChanged.connect(self.respond_ancillae_chirp_changed)
        sb.setToolTip('The chirp of the ancillae pulse.')
        #### Mixing wavelength
        hbox2.addWidget(QtGui.QLabel('Mean λ (nm):'))
        sb=QtWidgets.QDoubleSpinBox()
        self.ancillae_wavelength_widget=sb
        hbox2.addWidget(sb)
        sb.setRange(-1e6,1e6)
        sb.setValue(c2pi/self.omega_ancillae)
        sb.valueChanged.connect(self.respond_ancillae_wavelength_changed)
        sb.setToolTip('Mean upconversion wavelength.')
        ### Calibration information
        lab=QtGui.QLabel()
        vbox.addWidget(lab)
        self.calib_info=lab
        ### Threshold
        hbox2=QtGui.QHBoxLayout()
        vbox.addLayout(hbox2)
        hbox2.addWidget(QtGui.QLabel('Threshold (%):'))
        sb=QtWidgets.QDoubleSpinBox()
        self.threshold_widget=sb
        sb.setRange(0,100)
        sb.setValue(config.pop('threshold',1))
        sb.valueChanged.connect(self.process_signal)
        hbox2.addWidget(sb)
        sb.setToolTip('The fraction of its maximum value above which the spectral intensity is considered to be non-zero. Useful for controlling noise.')
        ### Reference
        gbox=QtGui.QGroupBox('Reference')
        gbox.setStyleSheet("background-color: #"+self.REFERENCE_COLOR_HEX)
        vbox.addWidget(gbox)
        hbox2=QtGui.QHBoxLayout()
        gbox.setLayout(hbox2)
        #### Load reference button
        butt=QtGui.QPushButton('Load reference')
        butt.clicked.connect(self.load_reference)
        hbox2.addWidget(butt)
        butt.setToolTip('Set the current reconstruction as the reference. The reference is the %s curve in the reconstruction plots.'%self.REFERENCE_COLOR_NAME)
        #### Reference description
        lab=QtGui.QLabel()
        self.reference_label=lab
        hbox2.addWidget(lab)
        #### Chirp difference indicator
        lab=QtGui.QLabel()
        self.difference_label=lab
        hbox2.addWidget(lab)
        lab.setToolTip('The difference in spectral phase between the current reconstruction and the reference.')
        ### Feedback
        if actuator is not None:
            gbox=QtGui.QGroupBox('Feedback')
            gbox.setContentsMargins(0,0,0,0)
            vbox.addWidget(gbox)
            vbox2=QtGui.QVBoxLayout()
            gbox.setLayout(vbox2)
            #### First row
            hbox2=QtGui.QHBoxLayout()
            vbox2.addLayout(hbox2)
            ##### Active
            cb=QtGui.QCheckBox('Active')
            hbox2.addWidget(cb)
            self.feedback_active=cb
            cb.setChecked(config.pop('feedback_active',False))
            cb.setToolTip('Whether or not motion commands are sent to the actuator.')
            ##### Offset
            hbox2.addWidget(QtGui.QLabel('Offset (fs<sup>2</sup>):'))
            sb=QtGui.QSpinBox()
            sb.setRange(0,1e9)
            sb.setValue(config.pop('offset',0))
            sb.valueChanged.connect(self.update_zone_lines)
            self.offset=sb
            hbox2.addWidget(sb)
            sb.setToolTip('Offset added to the reference spectral chirp. Enables fine tweaking without taking a new reference and losing track of long term drift.')
            ##### Options button
            butt=QtGui.QPushButton('...')
            hbox2.addWidget(butt)
            self.feedback_options=self.make_feedback_options(config)
            butt.clicked.connect(self.feedback_options.show)
            butt.setToolTip('Show dialog with additional feedback options.')
            ##### Enter correcting chirp mode now button
            butt=QtGui.QPushButton('Now')
            hbox2.addWidget(butt)
            butt.clicked.connect(lambda _:setattr(self,'correcting_chirp',True))
            butt.setToolTip('Correct spectral chirp even if difference is not outside dead zone. Useful if one is about to start a measurement.')
            #### Second row
            hbox2=QtGui.QHBoxLayout()
            vbox2.addLayout(hbox2)
            ##### Dead zone
            hbox2.addWidget(QtGui.QLabel("<font color='red'>Dead zone (fs<sup>2</sup>):</font>"))
            sb=QtGui.QSpinBox()
            sb.setRange(0,1e9)
            sb.setValue(config.pop('dead_zone',100))
            sb.valueChanged.connect(self.update_dead_zone_lines)
            self.dead_zone=sb
            hbox2.addWidget(sb)
            sb.setToolTip('Chirp correction is triggered if the error goes outside plus/minus the dead zone.')
            ##### Target zone
            hbox2.addWidget(QtGui.QLabel("<font color='green'>Target zone (fs<sup>2</sup>):</font>"))
            sb=QtGui.QSpinBox()
            sb.setRange(0,1e9)
            sb.setValue(config.pop('target_zone',20))
            sb.valueChanged.connect(self.update_target_zone_lines)
            self.target_zone=sb
            hbox2.addWidget(sb)
            sb.setToolTip('Chirp correction stops when the error goes inside plus/minus the target zone.')
            #### Third row - information
            lab=QtGui.QLabel('Nothing happened yet.')
            self.feedback_info=lab
            vbox2.addWidget(lab)
            #### Add indicators to chirp difference plot
            def make_line(pen):
                line=pg.InfiniteLine(pos=0,angle=0,pen=pen)
                self.chirp_difference_plot.addItem(line)
                return line
            self.target_zone_lines=[make_line('g') for sign in (1,-1)]
            self.dead_zone_lines=[make_line('r') for sign in (1,-1)]
            self.update_zone_lines()
            # Add actuator position history plot
            plot=pg.add_right_axis(self.chirp_difference_plot,'b','Actuator pos (mm)')
            self.actuator_plot=plot
            self.log_curves['actuator']=plot.plot([],[],pen='b')
        ### Logging
        hbox2=QtGui.QHBoxLayout()
        vbox.addLayout(hbox2)
        hbox2.setAlignment(QtCore.Qt.AlignRight)
        #### Checkbox
        cb=QtGui.QCheckBox('Log')
        self.log_checkbox=cb
        hbox2.addWidget(cb)
        hbox2.addWidget(QtGui.QLabel('Interval (s):'))
        cb.setChecked(config.pop('log',False))
        cb.stateChanged.connect(self.logging_changed)
        cb.setToolTip('Enable logging of key parameters, displayed in the Log tab.')
        #### Interval
        sb=QtGui.QSpinBox()
        self.log_interval=sb
        hbox2.addWidget(sb)
        sb.setRange(1,360*24)
        sb.setValue(config.pop('log_interval',60))
        sb.valueChanged.connect(self.logging_changed)
        sb.setToolTip('Logging interval during normal operation. When the chirp is being corrected, every measurement is logged.')
        #### Log now button
        butt=QtGui.QPushButton('Now')
        hbox2.addWidget(butt)
        butt.clicked.connect(self.log)
        butt.setToolTip('Log current reconstruction right now.')
        ### Miscellaneous
        hbox2=QtGui.QHBoxLayout()
        vbox.addLayout(hbox2)
        pb=QtGui.QPushButton('Autozoom')
        pb.clicked.connect(self.autozoom)
        pb.setToolTip('Zoom all plots to a sensible range.')
        hbox2.addWidget(pb)
        pb=QtGui.QPushButton('Save state')
        pb.clicked.connect(self.save_state)
        pb.setToolTip('Save the state of the program. This happens automatically on closure, but it is prudent to perform more often in case of a crash.')
        hbox2.addWidget(pb)
        pb=QtGui.QPushButton('About...')
        pb.clicked.connect(self.show_about)
        hbox2.addWidget(pb)
        pb.setToolTip('Display dialog with program information.')
        # GUI finished
        self.lamb_s=None
        self.mean_lamb_spectra=[0]*2
        self.Omega=None
        self.omega_0_ind=None
        self.conj_signal_carrier_fac=None
        self.respond_continuous_mode_changed(self.continuous_mode.currentIndex()) 
        self.sequence=None
        self.reference=None
        self.difference=None
        self.last_difference=None
        self.correcting_chirp=False
        # Log structures
        self.log_max_length=config.pop('log_max_length',10000)
        logger.info('Creating logs, max length %d',self.log_max_length)
        self.log_timestamp=deque(maxlen=self.log_max_length)
        self.log_data={key:deque(maxlen=self.log_max_length) for key in self.LOG_NAMES}
        # Load data file
        try:
            data=pickle.load(open(self.data_path,'rb'))
            logger.info('Loading spectra from %s'%self.data_path)
            self.set_lamb_s(data['lamb_s'])
            for mode,(spectrum,datetime) in enumerate(zip(data['spectra_s'],data['datetimes_s'])):
                self.set_spectra_s(mode,spectrum,datetime)
            try:
                self.reference=data['reference']
            except KeyError:
                pass
            try:
                log_timestamp=data['log_timestamp']
                log_data=data['log_data']
            except KeyError:
                pass
            else:
                # Log was in data file, so insert
                self.log_timestamp.extend(log_timestamp)
                for key,value in self.log_data.items():
                    try:
                        log_data_value=log_data[key]
                    except KeyError:
                        log_data_value=np.zeros(len(log_timestamp))
                    value.extend(log_data_value)
                for key,value in self.log_data.items():
                    if len(value)!=len(self.log_timestamp):
                        raise ValueError('Logged %s from data file has length %d, different to that of timestamp, %d.'%(key,len(value),len(self.log_timestamp)))
                self.update_log_curves()
        except FileNotFoundError:
            logger.info('%s not found'%self.data_path)
            pass
        # Setup wavelengths
        self.spectrometer.wavelengths_changed.connect(self.respond_spectrometer_wavelengths_change)
        if self.spectrometer.online:
            self.respond_spectrometer_wavelengths_change()
        # Setup log
        self.max_log_age=config.pop('max_log_age',0.1)
        self.log_trigger_timer=QtCore.QTimer()
        self.log_trigger_timer.timeout.connect(self.trigger_log)
        self.logging_changed()
        # Set reference info 
        self.update_reference()
        # Check for unused configuration keys
        if len(config)>0:
            logger.warning('Unused config keys %s'%str(config.keys()))
        
    @property
    def LOG_NAMES(self):
        names='peak_signal','centre_wavelength','bandwidth','duration','chirp','difference'
        if self.actuator is not None:
            names+=('actuator',)
        return names

    @property
    def config_path(self):
        """Path to configuration YAML file."""
        return os.path.join(self.path,'config.yml')
    
    @property
    def data_path(self):
        """Path to data file."""
        return os.path.join(self.path,'data.p')
        
    def get_config(self):
        """Configuration as dictionary"""
        config=dict(sequence_length=self.sequence_length_spin_box.value(),omega_ancillae=self.omega_ancillae,
            ancillae_chirp=self.ancillae_chirp,limit_region=self.limit_region.getRegion(),
            filter_regions=[region.getRegion() for region in self.filter_regions],
            continuous_mode=self.continuous_mode.currentIndex(),log=self.log_checkbox.isChecked(),
            log_interval=self.log_interval.value(),max_log_age=self.max_log_age,
            log_max_length=self.log_max_length,
            lock_fundamental=self.lock_fundamental.isChecked(),
            minimum_counts=self.minimum_counts.value(),
            centroid_interval_check=self.centroid_interval_check.isChecked(),
            centroid_interval_min=self.centroid_interval_min.value(),
            centroid_interval_max=self.centroid_interval_max.value())
        if self.actuator is not None:
            config.update(feedback_active=self.feedback_active.isChecked(),offset=self.offset.value(),
                actuator_coefficient=self.actuator_coefficient.value(),max_change_difference=self.max_change_difference.value(),
                dead_zone=self.dead_zone.value(),target_zone=self.target_zone.value())
        if self.mock is None:
            config.update(spectrometer=self.spectrometer.get_config())
        else:
            config.update(mock=self.mock.get_config())
        return config
        
    def save_state(self):
        """Save config and data files"""
        self.save_config_file()
        self.save_data_file()
            
    def save_config_file(self):
        stream=yaml.safe_dump(self.get_config())
        logger.info('Saving %s',self.config_path)
        os.makedirs(self.path,exist_ok=True)
        with open(self.config_path,'w') as file:
            file.write(stream)
            
    def save_data_file(self):
        data={key:getattr(self,key) for key in ('lamb_s','spectra_s','datetimes_s','reference','log_timestamp','log_data')}
        logger.info('Saving %s',self.data_path)
        os.makedirs(self.path,exist_ok=True)
        pickle.dump(data,open(self.data_path,'wb'))
        
    def closeEvent(self,event):
        self.save_config_file()
        self.save_data_file()
        self.acquisition_options.close()
        if self.actuator is not None:
            self.feedback_options.close()
            self.actuator.close()
        
    def update_mock(self):
        """Adjust the mock pulse to best match the reconstructed pulse, and plot."""
        if self.mock is None:
            return
        omega=self.spectral_rec.omega 
        omega_0_ind=self.spectral_rec.omega_0_ind
        # Resample to reconstruction axes
        Ef=mathx.interp1d_polar(self.mock.omega_f,self.mock.Ef_f,bounds_error=False,fill_value=0)(omega)
        # Scale and subtract linear & constant phase for best agreement
        Ef=mathx.phase.apply_straight_line_phase_scale(omega,Ef,self.spectral_rec.Ef)
        # Plot
        If=mathx.abs_sqd(Ef)
        phif=mathx.unwrap(np.angle(Ef),omega_0_ind)
        spectral=usp.rec.PolarSpectral1D(omega,If,phif,omega_0_ind)
        temporal=spectral.oversample_t(5)
        spectral.set_usp_plot(self.spectral_plot,'mock')
        temporal.set_usp_plot(self.temporal_plot,'mock')    
            
    def respond_ancillae_chirp_changed(self):
        self.ancillae_chirp=self.ancillae_chirp_widget.value()
        self.process_fundamental()
    
    def respond_ancillae_wavelength_changed(self):
        self.omega_ancillae=c2pi/self.ancillae_wavelength_widget.value()
        self.set_ancillae_lines()
        self.setup_recon_axes()
        
    def respond_spectrometer_wavelengths_change(self):
        lamb=self.spectrometer.wavelengths
        self.reverse_wavelengths=np.diff(lamb[[0,1]])<0
        if self.reverse_wavelengths:
            lamb=lamb[::-1]
        self.set_lamb_s(lamb)
        
    def set_lamb_s(self,lamb):
        """Setup arrays and invalidate current spectra.
        TODO: some of this functionality should be in Processor."""
        if np.array_equal(self.lamb_s,lamb):
            return
        self.lamb_s=lamb
        self.omega_s=2*np.pi*2.998e2/self.lamb_s
        self.ftd_s=fourier.FTD(x=self.lamb_s,k_middle_ind=0,sign=-1)
        self.k_s=self.ftd_s.k
        for num in range(2):
            self.calc_filter(num,False) 
        self.set_spectra_s(SIGNAL,None,None)
        self.set_spectra_s(FUNDAMENTAL,None,None)
        self.respond_limit_region_changed()
    
    def calc_filter(self,num,filter=True):
        """Calculate Fourier filter.
        
        Args:
            num (int): either FUNDAMENTAL or SIGNAL
            filter (bool): react to change by calling self.filter
        """
        k_interval=self.filter_regions[num].getRegion()
        self.filters_s[num]=(self.k_s>k_interval[0])&(self.k_s<k_interval[1])
        if filter:
            self.filter(num)
            
    def respond_limit_region_changed(self):
        lamb_limit_s=np.asarray(self.limit_region.getRegion())
        lamb_limit_s[0]=max(lamb_limit_s[0],self.lamb_s[0])
        lamb_limit_s[1]=max(lamb_limit_s[1],lamb_limit_s[0]+usv.delta(self.lamb_s))
        self.omega_limit_s=c2pi/lamb_limit_s[::-1]
        self.setup_recon_axes()
        
    def setup_recon_axes(self):
        ScalarProcessor.setup_recon_axes(self)
        self.process_signal()
        
    def acquire(self,num):
        if self.mock is not None:
            self.mock.set_mode(num)
        self.spectrometer.acquire_spectrum()
        spectrum=self.spectrometer.spectrum
        if self.reverse_wavelengths:
            spectrum=spectrum[::-1]
        # Check counts exceed minimum
        if spectrum.max()<self.minimum_counts.value():
            logger.log(logging.INFO,'Acquired spectrum.max()=%g < minimum_counts=%g, ignoring.',
                       spectrum.max(),self.minimum_counts.value())
            self.set_acquisition_info('Maximum too small, ignoring.','FFFF00')
            return
        # If requested, check centroid is within interval
        if self.centroid_interval_check.isChecked():
            try:
                centroid=mathx.moment(self.lamb_s,mathx.thresholded(spectrum,fraction_max=0.1),1)
            except ZeroDivisionError:
                logger.log(logging.INFO,'Divide by zero in acquired spectrum centroid, ignoring.')
                return
            if not self.centroid_interval_min.value()<=centroid<=self.centroid_interval_max.value():
                logger.log(logging.INFO,'Acquired spectrum centroid=%d nm outside of %d-%d nm, ignoring.',
                           centroid,self.centroid_interval_min.value(),self.centroid_interval_max.value())
                self.set_acquisition_info('Centroid out of range, ignoring, ignoring.','FFFF00')
                return
        self.set_acquisition_info('Acquired spectrum OK.','99FF99')
        self.set_spectra_s(num,spectrum,self.spectrometer.datetime)
    
    def set_spectra_s(self,num,spectrum,datetime):
        self.spectra_s[num]=spectrum
        self.datetimes_s[num]=datetime
        valid=spectrum is not None
        self.spectrum_lines[num].setVisible(valid)
        if valid:
            self.spectrum_lines[num].setData(self.lamb_s,spectrum)
            self.mean_lamb_spectra[num]=mathx.moment(self.lamb_s,spectrum,1)
        else:
            self.mean_lamb_spectra[num]=None
        missing=[name for name,mean in zip(SPECTRUM_NAMES,self.mean_lamb_spectra) if mean is None]
        if len(missing)>0:
            text='Missing %s.'%' and '.join(missing)
        else:
            text='&lang;λ<sub>fund</sub>&rang;=%.1f nm,&lang;λ<sub>sig</sub>&rang;=%.1f nm'%\
                tuple(self.mean_lamb_spectra)
        self.input_plot.setTitle(text)
        self.filter(num)
    
    def filter(self,mode):
        valid=self.spectra_s[mode] is not None
        self.transform_lines[mode].setVisible(valid)
        if valid:
            Processor.filter(self,mode)
            self.transform_lines[mode].setData(self.k_s,abs(self.trans_spectra_s[mode]))
        else:
            self.filtereds_s[mode]=None
        if mode==FUNDAMENTAL:
            self.process_fundamental()
        else:
            self.process_signal()
    
    def process_fundamental(self):
        valid=self.spectra_s[FUNDAMENTAL] is not None
        # Show/hide lines
        for line in self.filtered_amplitude_lines[0],self.filtered_phase_lines[0]:
            line.setVisible(valid)
        if valid:
            Processor.process_fundamental(self)
            filt=self.filtereds_s[FUNDAMENTAL]
            self.filtered_amplitude_lines[0].setData(self.lamb_s,abs(filt))
            self.filtered_phase_lines[0].setData(self.lamb_s,np.angle(filt*self.conj_fundamental_carrier_fac)/np.pi)
            self.calib_info.setText(u'Calibration: τ=%.1f fs, Ω=%.1f mrad/fs. %s'%\
                (self.tau,self.Omega*1e3,self.datetimes_s[FUNDAMENTAL].strftime('%d/%m/%Y %H:%M:%S')))
            self.set_ancillae_lines()
        else:
            self.calib_info.setText('No calibration')
        self.process_signal()
        
    def process_signal(self):
        valid=self.filtereds_s[SIGNAL] is not None and self.conj_signal_carrier_fac is not None
        # Show/hide lines
        for line in self.filtered_amplitude_lines[SIGNAL],self.filtered_phase_lines[SIGNAL]:
            line.setVisible(valid)
        if valid:
            self.If_threshold=abs(self.filtereds_s[SIGNAL]).max()*self.threshold_widget.value()/100
            Processor.process_signal(self)
            # Update processing plots
            self.filtered_amplitude_lines[SIGNAL].setData(self.lamb_r,abs(self.filtered_r))
            self.filtered_phase_lines[SIGNAL].setData(self.lamb_r,np.angle(self.filtered_r)/np.pi)
            # Update reconstruction plots
            self.spectral_rec.set_usp_plot(self.spectral_plot,'rec',pen=pg.mkPen('b',width=2))
            self.temporal_rec.set_usp_plot(self.temporal_plot,'rec',pen=pg.mkPen('b',width=2))
            self.temporal_tl.set_usp_plot(self.temporal_plot,'rec-tl',pen=pg.mkPen('k',style=pg.DashLine,width=2))
            # Update sequence
            sequence_length=self.sequence_length_spin_box.value()
            if sequence_length>1:
                if self.sequence is None or not self.sequence.compatible(self):
                    self.clear_sequence()
                self.sequence.insert_scalar(self)
                self.sequence_num_valid_label.setText(str(self.sequence.num_valid))
                # Generate spectral intenisty information string
                omega_centroid=self.sequence.spectral_rec.omega_centroid
                lamb_centroid=c2pi/omega_centroid
                omega_hm0=self.sequence.spectral_rec.omega_hm0
                omega_hm1=self.sequence.spectral_rec.omega_hm1
                omega_fwhm=self.sequence.spectral_rec.fwhm
                lamb_fwhm=c2pi/omega_hm0-c2pi/omega_hm1
                if 0: # frequency
                    spectral_intensity_str='&lang;ω&rang;=%.2f±%.3f rad/fs, FWHM %.3f±%.3f rad/fs'%\
                        (np.nanmean(omega_centroid),np.nanstd(omega_centroid),
                        np.nanmean(omega_fwhm),np.nanstd(omega_fwhm))
                else: # wavelength
                    spectral_intensity_str='&lang;λ&rang;=%.1f±%.1f nm, FWHM %.1f±%.1f nm'%\
                        (np.nanmean(lamb_centroid),np.nanstd(lamb_centroid),
                        np.nanmean(lamb_fwhm),np.nanstd(lamb_fwhm))
                fwhm=self.sequence.temporal_rec.fwhm
                # Generate spectral phase information string
                phic=self.sequence.spectral_rec.phif_taylor
                phic_mean=np.nanmean(phic,axis=usp.rec.AXIS_FRAME)[0]
                phic_std=np.nanstd(phic,axis=usp.rec.AXIS_FRAME)[0]
                spectral_phase_str='φ<sub>2</sub>=%.1f±%.1f fs<sup>2</sup>, φ<sub>3</sub>=%.0f±%.0f fs<sup>3</sup>'%\
                    (phic_mean[2],phic_std[2],phic_mean[3],phic_std[3])
                phic=phic_mean
                # Generate temporal information string
                fwhm_tl=self.sequence.temporal_tl.fwhm
                temporal_str='<font color="blue">%.1f±%.1f</font> (TL %.1f±%.1f)'%(np.nanmean(fwhm),np.nanstd(fwhm),np.nanmean(fwhm_tl),np.nanstd(fwhm_tl))
            else:
                # Generate spectral intensity information string
                omega_centroid=self.spectral_rec.omega_centroid
                if 0:
                    spectral_intensity_str='&lang;ω&rang;=%.2f rad/fs'%omega_centroid
                else:
                    spectral_intensity_str='&lang;λ&rang;=%.1f'%(c2pi/omega_centroid)
                # Generate spectral phase information string
                phic=self.spectral_rec.phif_taylor
                spectral_phase_str='φ<sub>2</sub>=%.1f fs<sup>2</sup>, φ<sub>3</sub>=%.0f fs<sup>3</sup>'%\
                    (phic[2],phic[3])
                # Generate temporal information string
                temporal_str='%.1f (TL %.1f)'%(self.temporal_rec.fwhm,self.temporal_tl.fwhm)
            self.spectral_plot.plots.intensity.setTitle(spectral_intensity_str)
            self.spectral_plot.plots.phase.setTitle('<font color="red">'+spectral_phase_str+'</font>')
            self.temporal_plot.plots.intensity.setTitle('FWHM %s fs'%temporal_str)
            # Update spectral phase fit plot
            omegap=self.omega_r-self.spectral_rec.omega_0
            phif_fit=np.polyval((phic/factorial(range(len(phic))))[::-1],omegap)
            self.spectral_phase_fit_line.setData(self.lamb_r,phif_fit/np.pi)
            
            self.update_mock()
            self.update_difference()
        
    def set_ancillae_lines(self):
        """Update vertical lines on input plot showing ancillae wavelengths"""
        if self.Omega is None:
            return
        for line,sign in zip(self.ancillae_lines,[-1,1]):
            line.setPos(c2pi/(self.omega_ancillae+sign*self.Omega))
        
    def respond_continuous_mode_changed(self,mode):
        if self.mock is not None:
            self.mock.set_mode(mode)
            
    def set_feedback_info(self,text,color):
        self.feedback_info.setText('%s: %s'%(time.strftime('%d/%m/%y %H%M:%S'),text))
        self.feedback_info.setStyleSheet("background-color: #%s"%color)
        
    def set_acquisition_info(self,text,color):
        self.acquisition_info.setText('%s: %s'%(time.strftime('%d/%m/%y %H%M:%S'),text))
        self.acquisition_info.setStyleSheet("background-color: #%s"%color)
    
    # Must be explicitly declared a slot for QMetaObject.invokeMethod
    @QtCore.pyqtSlot() 
    def single(self,mode=None):
        if self.actuator is not None:
            actuator_position=self.actuator.position
            actuator_is_moving=self.actuator.is_moving()
        if mode is None:
            mode=self.continuous_mode.currentIndex()
        self.acquire(mode)
        if self.actuator is not None:
            if  self.feedback_active.isChecked():
                try:
                    difference_valid=abs(self.difference-self.last_difference)<self.max_change_difference.value()
                except TypeError:
                    difference_valid=False
                if difference_valid:
                    error=self.difference-self.offset.value()
                    # Actuator wasn't moving before or after the acquisition, and the positions before and after
                    # are the same, so can safely use the result.
                    if abs(error)>self.dead_zone.value():
                        # Outside the dead zone - enter correcting mode
                        self.correcting_chirp=True
                    if self.correcting_chirp:
                        self.log()
                        if  self.actuator.online:
                            if (not (actuator_is_moving or self.actuator.is_moving())) and actuator_position==self.actuator.position:
                                # Only act if actuator hasn't moved in any way.
                                if abs(error)>self.target_zone.value():
                                    # Outside the target range, initiate move
                                    cur_pos=self.actuator.position
                                    new_pos=cur_pos-error*self.actuator_coefficient.value()*1e-3
                                    logger.info('Initiating actuator move from %g to %g.',cur_pos,new_pos)
                                    self.set_feedback_info('Moving actuator from %g to %g.'%(cur_pos,new_pos),'FF9999') # red
                                    QtGui.QSound.play(moving_grating_sound_path)
                                    self.actuator.trigger(new_pos)
                                else:
                                    # In the target range, so break from correcting mode.
                                    self.correcting_chirp=False
                                    logger.info('Chirp error %g fs2 reached target zone %g fs2.',error,self.target_zone.value())
                                    self.set_feedback_info('Chirp error reached target zone.','99FF99') # green
                        else:
                            self.correcting_chirp=None
                            self.set_feedback_info('Attempted to correct chirp but actuator offline','ffff00') # yellow
                else:
                    logger.info('Change in chirp difference too great, ignoring.')
                    self.set_feedback_info('Change in difference too great, ignoring.','ffff00') # yellow
            elif self.correcting_chirp:
                self.correcting_chirp=False
                self.log()
                self.set_feedback_info('Feedback set to inactive during correction.','ffff00') # yellow
        # Repeat single if continuous checked in GUI or in correcting chirp mode.
        repeat=self.continuous_checkbox.isChecked() or self.correcting_chirp
        # If in a continuous mode, we will post this method as a queued event. First need to process all events
        # so GUI is responsive.
        if repeat:
            QtGui.QApplication.processEvents()
        # Provided still need to repeat (i.e. the user didn't uncheck continuous), queue this method for another
        # execution.
        repeat=self.continuous_checkbox.isChecked() or self.correcting_chirp
        if repeat:
            QtCore.QMetaObject.invokeMethod(self,'single',QtCore.Qt.QueuedConnection)
            
    def _continuous_toggled(self,value):
        logger.info('continuous toggled %s',value)
        if value:
            # self.single checks if continuous mode is active and schedules itself
            # for another call if necessary. Therefore this method doesn't need
            # a loop
            self.single()

    def make_acquisition_options(self,config):
        dlg=QtGui.QDialog(self)
        dlg.setWindowTitle('SPIDER Acquisition options')
        vbox=QtGui.QVBoxLayout()
        dlg.setLayout(vbox)
        # Lock fundamental button
        cb=QtGui.QCheckBox('Lock fundamental')
        vbox.addWidget(cb)
        locked=config.pop('lock_fundamental',False)
        cb.setChecked(locked)
        self.lock_fundamental=cb
        self.set_lock_fundamental(locked)
        cb.stateChanged.connect(self.set_lock_fundamental)
        cb.setToolTip('Disable acquiring of the fundamental to prevent accidents.')
        # Checks
        gbox=QtGui.QGroupBox('Checks')
        gbox.setContentsMargins(0,0,0,0)
        vbox.addWidget(gbox)
        vbox2=QtGui.QVBoxLayout()
        gbox.setLayout(vbox2)
        ## Minimum signal
        hbox=QtGui.QHBoxLayout()
        vbox2.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('Minimum counts:'))
        sb=QtGui.QSpinBox()
        self.minimum_counts=sb
        sb.setRange(0,1e9)
        sb.setValue(config.pop('minimum_counts',0))
        hbox.addWidget(sb)
        sb.setToolTip('Minimum peak signal for a spectrum to be considered valid.')
        ## Centroid interval
        hbox=QtGui.QHBoxLayout()
        vbox2.addLayout(hbox)
        ### Whether to use
        cb=QtGui.QCheckBox('Centroid interval:')
        cb.setChecked(config.pop('centroid_interval_check',False))
        hbox.addWidget(cb)
        self.centroid_interval_check=cb
        cb.setToolTip('Whether to reject spectra based on their centroid being outside an interval.')
        ### Minimum
        sb=QtGui.QSpinBox()
        sb.setRange(0,1e9)
        sb.setValue(config.pop('centroid_interval_min',200))
        self.centroid_interval_min=sb
        hbox.addWidget(sb)
        sb.setToolTip('Lower end of the spectral centroid acceptance interval.')
        ### Maximum
        sb=QtGui.QSpinBox()
        sb.setRange(0,1e9)
        sb.setValue(config.pop('centroid_interval_max',2000))
        self.centroid_interval_max=sb
        sb.setToolTip('Upper end of the spectral centroid acceptance interval.')
        hbox.addWidget(sb)
        return dlg
    
    def make_feedback_options(self,config):
        dlg=QtGui.QDialog(self)
        dlg.setWindowTitle('SPIDER Feedback options')
        vbox=QtGui.QVBoxLayout()
        dlg.setLayout(vbox)    
        # Coefficient
        hbox=QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('Coeff. (10<sup>-3</sup> fs<sup>-2</sup>):'))
        sb=QtWidgets.QDoubleSpinBox()
        sb.setRange(-1e9,1e9)
        sb.setValue(config.pop('actuator_coefficient',1))
        self.actuator_coefficient=sb
        hbox.addWidget(sb)
        sb.setToolTip('Feedback coefficient in actuator units per fs<sup>2</sup>.')
        # Make change of difference        
        hbox=QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('Max. change in difference (fs<sup>2</sup>):'))
        sb=QtWidgets.QDoubleSpinBox()
        sb.setRange(0,1e9)
        sb.setValue(config.pop('max_change_difference',200))
        self.max_change_difference=sb
        sb.setToolTip('Maximum value by which the spectral chirp difference is allowed to change between measurements\n'
                      'for it to be considered valid for the purposes of feedback.')
        hbox.addWidget(sb)
        return dlg

    def fill_sequence(self):
        self.clear_sequence()
        for _ in range(self.sequence_length_spin_box.value()):
            self.single()
            
    def clear_sequence(self):
        if self.sequence is not None:
            self.sequence.clear_plots()
        self.sequence=None
        length=self.sequence_length_spin_box.value()
        if length>1 and self.spectral_rec is not None:
            logger.info('setting up sequence of length %d'%length)
            # Setup pulse reconstruction sequences of appropriate dimension
            spectral_rec=usp.rec.PolarSpectral1DMultiFrame.make_from_pulse(length,0,self.spectral_rec)
            temporal_rec=usp.rec.Temporal1DMultiFrame.make_from_pulse(length,0,self.temporal_rec)
            temporal_tl=usp.rec.Temporal1DMultiFrame.make_from_pulse(length,0,self.temporal_tl)
            # Setup input - only one fundamental spectrum but a list of signal spectra
            spectra_s=self.spectra_s[FUNDAMENTAL],np.zeros((length,len(self.spectra_s[SIGNAL])))
            datetimes_s=self.datetimes_s[FUNDAMENTAL],[None]*length
            # Create sequence object
            seq=AppSequenceProcessor(self.ancillae_chirp,self.omega_ancillae,
                self.spectral_plot,self.temporal_plot,'rec-seq',self.omega_s,
                spectra_s,datetimes_s,self.filters_s,spectral_rec,temporal_rec,temporal_tl)
            seq.omega_r=self.omega_r
            seq.omega_0_ind=self.omega_0_ind
            text=str(seq.num_valid)
            self.sequence=seq
        else:
            text='-'
        self.sequence_num_valid_label.setText(text)
        
    def autozoom(self):
        """Autozoom reconstruction plots."""
        def autozoom_plot(usp_plot,x,I,phi,to_lamb):
            # Calculate fractional cumulative intensity
            cI=cumtrapz(I,x,initial=0)
            cI=cI/cI[-1]
            # Find indices corresponding to 1%-99% range
            inds_range=np.clip(np.round(interp1d(cI,range(len(cI)),copy=False,assume_sorted=False)([0.01,0.99])).astype(int),0,len(x)-1)
            if to_lamb:
                x_range=c2pi/x[inds_range[::-1]]
            else:
                x_range=x[inds_range]
            # Range of phases
            phi_crop=phi[inds_range[0]:inds_range[1]+1]
            phi_range=phi_crop.min(),phi_crop.max()
            # Set axes
            usp_plot.plots.intensity.setXRange(*x_range)
            usp_plot.plots.intensity.setYRange(0,I.max())
            usp_plot.plots.phase.setYRange(*phi_range)
        autozoom_plot(self.spectral_plot,self.spectral_rec.omega,self.spectral_rec.If,self.spectral_rec.phif,True)
        autozoom_plot(self.temporal_plot,self.temporal_rec.t,self.temporal_rec.It,self.temporal_rec.phit,False)
        
    def logging_changed(self):
        if self.log_checkbox.isChecked():
            self.log_trigger_timer.start(self.log_interval.value()*1000)
        else:
            self.log_trigger_timer.stop()
    
    def trigger_log(self):
        if self.datetimes_s[SIGNAL] is None:
            log_age=float('inf')
        else:
            log_age=(datetime.now()-self.datetimes_s[SIGNAL]).total_seconds()
        if log_age>self.max_log_age:
            logger.debug('log age=now-datetime_s[SIGNAL]=%.1f s, more than max_log_age=%.1f s, acquiring...'%(log_age,self.max_log_age))
            self.acquire(SIGNAL)
        self.log()
        
    def log(self):
        logger.info('logging, datetimes_s[SIGNAL] is %s'%self.datetimes_s[SIGNAL])
        # Assemble the data first so log insertion is 'atomic'
        data={}
        try:
            timestamp=self.datetimes_s[SIGNAL].timestamp()
            data['peak_signal']=self.spectra_s[SIGNAL].max()
            data['centre_wavelength']=c2pi/self.spectral_rec.omega_centroid
            data['bandwidth']=c2pi/self.spectral_rec.omega_hm0-c2pi/self.spectral_rec.omega_hm1
            data['duration']=self.temporal_rec.fwhm
            data['chirp']=self.spectral_rec.phif_taylor[2]
            # Plot routines cannot handle None
            data['difference']=self.difference if self.difference is not None else float('nan')
            if self.actuator is not None:
                if self.actuator.online:
                    p=self.actuator.position
                else:
                    p=float('nan')
                data['actuator']=p
        except AttributeError:
            # Reconstruction hasn't occurred yet
            QtWidgets.QMessageBox.information(self,'SPIDER logging error','No complete reconstruction to log...')
            self.log_checkbox.setChecked(False)
            return
        # Insert into log data
        self.log_timestamp.append(timestamp)
        for key in self.LOG_NAMES:
            self.log_data[key].append(data[key])
        # Update plots
        self.update_log_curves()
    
    def update_log_curves(self):
        for key in self.LOG_NAMES:
            self.log_curves[key].setData(np.asarray(self.log_timestamp),np.asarray(self.log_data[key]))
            
    def load_reference(self):
        self.reference=dict(datetimes_s=self.datetimes_s.copy(),temporal_rec=self.temporal_rec,
            spectral_rec=self.spectral_rec)
        self.update_reference()
    
    def update_reference(self):
        try:
            pen=pg.mkPen(self.REFERENCE_COLOR_TUPLE,width=2)
            self.reference['spectral_rec'].set_usp_plot(self.spectral_plot,'reference',pen=pen)
            self.reference['temporal_rec'].set_usp_plot(self.temporal_plot,'reference',pen=pen)
            self.reference_label.setText(self.reference['datetimes_s'][1].strftime("%Y-%m-%d %H:%M:%S"))
        except (KeyError,TypeError):
            self.spectral_plot.remove_pulse('reference',allow_absent=True)
            self.temporal_plot.remove_pulse('reference',allow_absent=True)
            self.reference_label.setText('None')
        self.update_difference()
        
    def update_difference(self):
        self.last_difference=self.difference
        try:
            Df=self.spectral_rec.Ef*self.reference['spectral_rec'].Ef.conj()
        except (TypeError,AttributeError,KeyError,ValueError):
            self.difference=None
            self.difference_label.setText('Cannot calculate difference')
            return
        phif=mathx.unwrap(np.angle(Df),self.spectral_rec.omega_0_ind)
        wf=abs(Df)
        omegap=self.spectral_rec.omega-self.spectral_rec.omega_0
        deg=3
        fit=np.polyfit(omegap,phif,deg,w=wf)
        self.difference=fit[-3]*2
        self.difference_label.setText('Difference: %.1f fs<sup>2</sup>'%self.difference)

    def update_dead_zone_lines(self):
        dead_zone=self.dead_zone.value()
        offset=self.offset.value()
        for line,sign in zip(self.dead_zone_lines,(1,-1)):
            line.setPos(offset+sign*dead_zone)

    def update_target_zone_lines(self):
        target_zone=self.target_zone.value()
        offset=self.offset.value()
        for line,sign in zip(self.target_zone_lines,(1,-1)):
            line.setPos(offset+sign*target_zone)
            
    def update_zone_lines(self):
        self.update_dead_zone_lines()
        self.update_target_zone_lines()
        
    def show_about(self):
        QtWidgets.QMessageBox.about(self,self.windowTitle(),'SPIDER application (c) Dane R. Austin 2016, 2017.\nConfiguration, calibration, and log files are saved in:\n'+self.path)

    def set_lock_fundamental(self,locked):
        self.fundamental_button.setEnabled(not locked)
        self.continuous_mode.setEnabled(not locked)
        if locked:
            self.continuous_mode.setCurrentIndex(SIGNAL)
# --- Sandbox ---    
# if __name__=="__main__":
#     logging.basicConfig() # necessary to get any log output
#     logging.getLogger(__name__).setLevel(level=logging.DEBUG)
#     #logging.getLogger(optics.ssi.__name__).setLevel(level=logging.DEBUG)
#     np.seterr(divide='raise')
#     config_filename=os.path.join(os.path.expanduser('~'),'mock_SPIDER_config.yml')
#     mock=MockSetup()
#     app=App(mock.spectrometer,config_filename,mock=mock)
#     #app.filter_regions[0].setRegion((0.3,0.9))
#     # app.filter_regions[1].setRegion((0.6,1.8))
#     # app.limit_region.setRegion((700,900))
#     app.show()
#     app.spectrometer.noise.setValue(1)
#     app.acquire(0)
#     app.acquire(1)
#     import cProfile
    #cProfile.run('app.fill_sequence()')
    
