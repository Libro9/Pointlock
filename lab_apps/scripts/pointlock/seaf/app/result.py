"""SEA-F-SPIDER application sub-system for displaying results.

TODO:
    * fix color bar autoscale on phase space plot each iteration
"""
import logging
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg
import mathx
import mathx.phase
from physdata import c2pi_nmpfs,SI
import pyqtgraph_recipes as pgr
import usp.plot
from usp.rec import *

logger=logging.getLogger(__name__)

class SequencePlot:
    """A sequence of results linked to a usp.plot object."""
    def __init__(self,sequence_cls,plot,key,length,plot_kwargs):
        """
        Args:
            sequence_cls (subclass of :class:`.usp.rec.Sequence`): the sequence 
                storage class
            plot (an instance of a usp.plot): for plotting
            key: base key - the keys used are (key,sequence index)
            plot_kwargs: additional kwargs to usp_plot.set_pulse (for all elements)
        """
        self.plot=plot
        self.key=key
        self.sequence_cls=sequence_cls
        assert length>0
        self.length=length
        self.sequence=None
        self.plot_kwargs=plot_kwargs
        
    def set_pulse(self,n,pulse):
        assert n<self.length
        if self.sequence is None or not self.sequence.same_axes_as(pulse):
            self.clear_plot()
            self.sequence=self.sequence_cls.make_from_pulse(self.length,n,pulse)
        self.sequence.set_pulse(n,pulse)
        self.sequence.element(n).set_usp_plot(self.plot,(self.key,n),**self.plot_kwargs)
        
    def set_length(self,length=None):
        if length is None:
            length=self.length
        assert length>0
        self.clear_plot()
        self.length=length
        self.sequence=None
        
    def clear_plot(self):
        if self.sequence is not None:
            for n in range(self.length):
                if any(np.isfinite(self.sequence.pick_frame(n).Ef)):
                    self.plot.remove_pulse((self.key,n))
    
class Result:
    def __init__(self,reconstructor,sequence_length,mock=None,oversample=None,micron_per_pix=1):
        self.plots_widget=self._setup_plots(mock is not None)
        self.settings_widget=self._setup_settings(oversample=oversample)
        self.reconstructor=reconstructor
        self.mock=mock
        self.orig=None
        self.micron_per_pix=micron_per_pix
        
        self.orig_spec_y0_seq=SequencePlot(PolarSpectral1DMultiFrame,self.spectral_plot,'orig-seq',sequence_length,{'pen':'r'})
        self.orig_temp_y0_seq=SequencePlot(Temporal1DMultiFrame,self.temporal_plot,'orig-seq',sequence_length,{'pen':'r'})
        
    def set_sequence_length(self,length=None):
        self.orig_spec_y0_seq.set_length(length)
        self.orig_temp_y0_seq.set_length(length)
        
    def process_reconstruction(self,sequence_n,ok):
        self.sequence_n=sequence_n
        if ok:
            omega=self.reconstructor.omega
            If=self.reconstructor.If
            phif=self.reconstructor.phif
            # Convert to mm relative to reconstruction y_0
            yp=(self.reconstructor.y-self.reconstructor.y_0)*self.micron_per_pix/1e3
            logger.debug('shapes: omega=%s,yp=%s,If=%s,phif=%s',omega.shape,yp.shape,If.shape,phif.shape)
            assert len(omega)==If.shape[-1]
            assert If.shape==phif.shape
            self.orig=PolarSpectral2D(omega=omega,If=If,phif=phif,yp=yp,omega_0_ind=self.reconstructor.omega_centroid_ind)
        else:
            self.orig=None
        self.update()
    
    def update(self):
        if self.orig is None:
            logger.info('self.orig=None, erasing plots')
            self.set_sequence_length()
            self.orig_spec=None
            self.orig_temp=None
            self.spectral_plot.clear_pulse('orig')
            self.spectral_plot.clear_2D()
            self.spectral_plot.plots.intensity.setTitle(None)
            self.temporal_plot.clear_pulse('orig')
            self.temporal_plot.clear_2D()
            self.temporal_plot.plots.intensity.setTitle(None)
            return
        # y oversample
        self.orig_y=self.orig.oversample_y(self.oversample_spinboxes['y'].value())
        # Frequency oversample
        self.orig_spec=self.orig_y.oversample_omega(self.oversample_spinboxes['omega'].value())
        # Temporal oversample
        self.orig_temp=self.orig_y.oversample_t(self.oversample_spinboxes['t'].value())
        logger.debug('shapes: orig_temp.Et %s, orig_spec.If %s',self.orig_temp.Et.shape,self.orig_spec.If.shape)
        # Pulse front - this attempt uses diagonalization of covariance matrix.
        # Bad idea - e.g. consider a circlular spatio-temporal focus - its principle
        # axes are degenerate, angles undefined - but PFT is zero.
        # fs2mm=SI['c']*1e-12
        # z=self.orig_temp.t*fs2mm
        # z0,yp0,vzz,vyy,vzy=mathx.mean_and_variance2(z,self.orig_temp.yp,self.orig_temp.It)
        # major,_,theta=mathx.diagonalize_2d_covariance(vzz,vyy,vzy)
        # length_mult=2
        # t0=z0/fs2mm
        # pft=1/(fs2mm*np.tan(theta))
        # Dt=np.cos(theta)*major*length_mult/fs2mm
        # Dy=np.sin(theta)*major*length_mult
        # self.pulse_front_line.setLine(t0-Dt,yp0-Dy,t0+Dt,yp0+Dy)
        # Pulse front - fit a straight line t=a+by to I(t,y)
        # yp=self.orig_temp.yp
        # It=mathx.thresholded(self.orig_temp.It,0.05)
        # fit=mathx.fit_sparse_1d_poly(yp,self.orig_temp.t,It,[0,1])
        # pft=fit[1]
        # self.pulse_front_line.setLine(fit[0]+fit[1]*yp[0],yp[0],fit[0]+fit[1]*yp[-1],yp[-1])
        # line plot data
        orig_spec_y0=self.orig_spec.pick_y()
        orig_temp_y0=self.orig_temp.pick_y()
        orig_temp_y0_TL=orig_temp_y0.transform_limited()
        self.orig_spec_y0_seq.set_pulse(self.sequence_n,orig_spec_y0)
        self.orig_temp_y0_seq.set_pulse(self.sequence_n,orig_temp_y0)
        # spectral 1d plot
        orig_spec_y0.set_usp_plot(self.spectral_plot,'orig')
        omega_0=self.orig_spec.omega_0
        self.spectral_plot.plots.intensity.setTitle('%.2f rad/fs (%.0f nm)'%(omega_0,c2pi_nmpfs/omega_0))
        # temporal 1d plot
        orig_temp_y0.set_usp_plot(self.temporal_plot,'orig')
        #fwhm_str='%.1f'%orig_temp_y0.fwhm
        fwhm=self.orig_temp_y0_seq.sequence.fwhm
        fwhm_str='%.1f&plusmn;%.1f'%(np.nanmean(fwhm),np.nanstd(fwhm))
        pft=self.orig_temp.pulse_front_cross_correlation['linear_fit_coeffs'][0]
        self.temporal_plot.plots.intensity.setTitle('%s fs (TL %.1f), PFT=%.2f fs/&mu;m'%(fwhm_str,orig_temp_y0_TL.fwhm,pft/1e3))
        # 2d plots
        self.orig_spec.set_usp_plot(self.spectral_plot)
        self.orig_temp.set_usp_plot(self.temporal_plot)
        # Mock
        if self.mock is not None:
            self.update_mock()
        # Phase space
        orig_y0=self.orig.pick_y()
        self.phase_space_plot.set_E(ftd=orig_y0.ftd,Ek=orig_y0.Ef,bound_cond='pad')
        
    def _setup_plots(self,show_mock):
        self.tab=QtGui.QTabWidget()
        # Spatio-temporal plots tab
        glw=pg.GraphicsLayoutWidget()
        gl=glw.ci
        lut=pg.get_colormap_lut('grey')
        plt=usp.plot.StackedTemporal2D(gl=gl,y_label='y (mm)',luts={'intensity':lut,'phase':lut})
        plt.set_pulse('orig',pen=pg.mkPen('r',width=2))
        if show_mock:
            plt.set_pulse('mock',pen=pg.mkPen('c',width=2))
        ## Pulse front indicator
        # line=QtGui.QGraphicsLineItem()
        # self.pulse_front_line=line
        # line.setPen(QtGui.QPen(QtGui.QColor('red'),0,style=pg.DashLine)) 
        # plt.image_plots.intensity.addItem(line)
        self.temporal_plot=plt
        ## Spacer just to the right of the temporal plot
        gl.addHorizontalSpacer(40)
        ## Frequency plots are in next column, but starting at row 0
        plt=usp.plot.StackedFrequency2D(gl=gl,row=0,y_label='y (mm)',luts={'intensity':lut,'phase':lut})
        plt.image_plots.intensity.setYLink(self.temporal_plot.image_plots.intensity)
        plt.set_pulse('orig',pen=pg.mkPen('r',width=2))
        if show_mock:
            plt.set_pulse('mock',pen=pg.mkPen('c',width=2))
        self.spectral_plot=plt
        self.tab.addTab(glw,'Spatio-temporal')
        # Phase space
        glw=pg.GraphicsLayoutWidget()
        self.phase_space_plot=pgr.PhaseSpacePlotAligned(gl=glw.ci)
        self.tab.addTab(glw,'Phase space')
        return self.tab
        
    def _setup_settings(self,oversample):
        if oversample is None:
            oversample={}
        w=QtGui.QWidget()
        vbox=QtGui.QVBoxLayout(w)
        vbox.setAlignment(QtCore.Qt.AlignTop)
        gbox=QtGui.QGroupBox('Oversampling')
        hbox=QtGui.QHBoxLayout(gbox)
        def make_spinner(key):
            label=QtGui.QLabel(key)
            label.setAlignment(QtCore.Qt.AlignRight|QtCore.Qt.AlignVCenter)
            hbox.addWidget(label)
            sb=QtGui.QSpinBox()
            sb.setValue(oversample.pop(key,0))
            sb.valueChanged.connect(self.update)
            hbox.addWidget(sb)
            return sb
        vbox.addWidget(gbox)
        self.oversample_spinboxes={key:make_spinner(key) for key in ('t','omega','y')}
        if len(oversample)>0:
            raise ValueError('Unknown oversample keys %s.'%', '.join(str(key) for key in oversample.keys()))
        return w
        
    def update_mock(self):
        if self.orig is None:
            logger.debug('self.orig is none, not updating mock')
        orig=self.orig.pick_y()
        Ef=mathx.interp1d_polar(self.mock.omega,self.mock.Ef[abs(self.mock.y_mm).argmin()],bounds_error=False,fill_value=0)(orig.omega)
        Ef=mathx.phase.apply_straight_line_phase_scale(orig.omega,Ef,orig.Ef)
        If=mathx.abs_sqd(Ef)
        phif=mathx.unwrap(np.angle(Ef),self.orig.omega_0_ind)
        self.ref=PolarSpectral1D(orig.omega,If,phif,self.orig.omega_0_ind)
        self.ref_spec=self.ref.oversample_omega(self.oversample_spinboxes['omega'].value())
        self.ref_temp=self.ref.oversample_t(self.oversample_spinboxes['t'].value())
        self.ref_spec.set_usp_plot(self.spectral_plot,'mock')
        self.ref_temp.set_usp_plot(self.temporal_plot,'mock')
        
    def get_config(self):
        return dict(oversample={key:sb.value() for key,sb in self.oversample_spinboxes.items()},micron_per_pix=self.micron_per_pix)
