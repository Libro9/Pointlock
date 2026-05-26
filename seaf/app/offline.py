"""Offline reconstruction, plotting and manipulation of seaf.app measurements.

For normal use, start with :func:`load`.

The main extra functionality is handling multi-frame reconstuctions gracefully."""
import pickle
import mathx
import usp.plot
from ..filtering import Filterer
from ..reconstructor import Reconstructor
from .result import *
from ..constants import *
from ..filtering import trace_key_to_categ
import pyqtgraph_extended as pg
from PyQt5 import QtGui, QtWidgets,QtCore
from physdata import c2pi_nmpfs

class InputData:
    def __init__(self,input,traces=None,datetimes=None,filename=None):
        """Input data for an :class:`.OfflineReconstruction`.
        
        Objects of this class aren't normally created directly; rather they are
        created internally by an :class:`.OfflineReconstruction`.
        
        Args:
            input: an object with trace axes, spectral calibration and upconversion
                attributes
            traces: dictionary in same format as input.traces
            datetimes: dictionary in same format as input.datetimes
            
        traces and datetimes default to those of input if not specified. These
        can be specified separately to allow the App to maintain the sequence.
        """
        if traces is None:
            traces=input.traces
        if datetimes is None:
            datetimes=input.datetimes
        if filename is None:
            filename=input.filename
        # Take parameters and axes from input object
        for attr in ('omega_A','Omega','Cs','x_trace','y_trace','spec_cal'):
            setattr(self,attr,getattr(input,attr))
        self.traces=traces
        self.datetimes=datetimes
        self.filename=filename

class InputDataSingleFrame(InputData):
    """A single frame of input data.
    
    TODO: plot function"""
    def __init__(self,frame_num,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.frame_num=frame_num
        
    def plot(self):
        raise NotImplementedError()

class InputDataMultiFrame(InputData):
    """Multi-frame input data. """
    def pick_frame(self,num):
        traces={key:mathx.index(value,num,-4) for key,value in self.traces.items()}
        datetimes={key:(value[num] if hasattr(value,'__getitem__') else value) for key,value in self.datetimes.items()}
        return InputDataSingleFrame(input=self,traces=traces,datetimes=datetimes,frame_num=num)
        
class OfflineSingleFrameFilterer(Filterer):
    """Extension of :class:`.Filterer` for offline plotting."""
    def plot_all(self):
        lut=pg.get_colormap_lut()
        glw=pg.GraphicsLayoutWidget()
        def make_row(key,k=None,bottom=False):
            def pick(dictionary):
                if key in dictionary:
                    data=dictionary[key]
                    if k is not None:
                        data=data[k]
                    return data.squeeze()
                else:
                    return np.zeros((2,2))
            # Label
            label=' '.join(key)
            if k is not None:
                label+='<br>%g mrad/fs'%(self.input.Omega*self.input.Cs[k])
            glw.addLabel(label,rowspan=4)
            # Input
            plt=glw.addAlignedPlot(labels={'bottom':'x (pix)','left':'y (pix)'})
            if not bottom:
                plt.hideAxis('bottom')
            plt.image(pick(self.input.traces).T,rect=pg.axes_to_rect(self.input.x_trace,self.input.y_trace),lut=lut)
            # Transformed
            plt=glw.addAlignedPlot(labels={'bottom':'kx (rad/pix)','left':'ky (rad/pix)'})
            if not bottom:
                plt.hideAxis('bottom')
            plt.image(np.log10(abs(pick(self.transformed))).T,rect=pg.axes_to_rect(self.kxi,self.kyi),lut=lut)
            categ=trace_key_to_categ[key]
            rect=self.rects[categ]
            roi=QtGui.QGraphicsRectItem(*rect.ll,*rect.size)#pg.RectROI(rect.ll,rect.size,movable=False,pen=pg.mkPen('g',width=2))
            roi.setPen(pg.mkPen('g',width=2))
            plt.addItem(roi)
            # Filtered
            filtered=pick(self.filtered)
            plt=glw.addAlignedPlot(labels={'bottom':'x (pix)'})
            plt.image(abs(filtered).T,rect=pg.axes_to_rect(self.x,self.y),lut=lut)
            plt.hideAxis('left')
            if not bottom:
                plt.hideAxis('bottom')
            plt=glw.addAlignedPlot(labels={'bottom':'x (pix)'})
            plt.hideAxis('left')
            if not bottom:
                plt.hideAxis('bottom')
            plt.image(np.angle(filtered).T,rect=pg.axes_to_rect(self.x,self.y),lut=lut)
            
            glw.nextRows(space=10)
        for key in trace_keys:
            bottom=key==trace_keys[-1]
            if key[0] in ('B','AB') and key[1]=='shear':
                K=len(self.input.Cs)
                for k in range(K):
                    make_row(key,k,bottom and k==K-1)
            else:
                make_row(key,None,bottom)
        glw.resize(640,1000)
        glw.show()
        return glw
            
class OfflineReconstruction:
    """Offline SEA-F-SPIDER reconstruction.
    
    Objects of this class are normally created using :func:`load`. The most commonly used attribute is 'result'.

    Attributes:
        input (InputDataMultiFrame): holds the input data
        filename (str): the filename from which the data was loaded
        filterer (instance of Filterer or its subclass): the filterer object
        reconstructor (Reconstructor object): object which performs reconstruction
        result (instance of PolarSpectral2D of subclass): contains the reconstructed result
    """
    def __init__(self,input,config,filename):
        """
        Args:
            input: an object with trace axes, spectral calibration and upconversion
                attributes
            config (dict): configuration options
            filename (str): the filename, used mainly for labelling plots
        """
        self.input=InputDataMultiFrame(input,filename=filename)
        self.filename=filename
        self.filterer=self.Filterer(self.input,**config.pop('filterer'))
        self.reconstructor=Reconstructor(self.input,self.filterer,**config.pop('reconstructor'))
        self.micron_per_pix=config.pop('micron_per_pix')
        if len(config)>0:
            raise ValueError('Unused config keys %s.'%(', '.join(config.keys())))
        self.filter_and_reconstruct()
    
    def filter_and_reconstruct(self):
        """Perform the entire reconstruction."""
        self.filterer.process_filtered_axes()
        self.reconstructor.reconstruct()
        r=self.reconstructor
        # Convert to mm relative to reconstruction y_0
        yp=(r.y-r.y_0)*self.micron_per_pix/1e3
        # Need to remove -3rd dimension (shear)
        If=r.If
        phif=r.phif
        if If.ndim>2:
            If=If.squeeze(-3)
            phif=phif.squeeze(-3)
        self.result=self.Result(omega=r.omega,yp=yp,If=If,phif=phif,omega_0_ind=r.omega_centroid_ind)
        
    @property
    def title(self):
        rng=self.reconstructor.input_datetime_range
        return rng[0].ctime()+'+ %.1f s'%(rng[1]-rng[0]).total_seconds()+' &lambda;<sub>A</sub>=%.1f nm, &Omega;=%.1f mrad/fs, C=%s'%(c2pi_nmpfs/self.input.omega_A,self.input.Omega*1e3,self.input.Cs)
    
    def plot_1d(self,oversample_t=3,oversample_omega=3):
        glw=pg.GraphicsLayoutWidget()
        glw.addLabel(self.title,colspan=6)
        glw.nextRow()
        plt=usp.plot.StackedTemporal(gl=glw.ci)
        self.result.pick_y().oversample_t(oversample_t).set_usp_plot(plt,0)
        plt=usp.plot.StackedFrequency(gl=glw.ci)
        self.result.pick_y().oversample_omega(oversample_omega).set_usp_plot(plt,0)
        glw.show()
        return glw
        
    def get_config(self):
        return dict(filterer=self.filterer.get_config(),reconstructor=self.reconstructor.get_config(),micron_per_pix=self.micron_per_pix)
        
class SingleFrameOfflineReconstruction(OfflineReconstruction):
    """Single-frame offline reconstruction, with specialized plotting methods."""
    Result=PolarSpectral2D
    Filterer=OfflineSingleFrameFilterer
    
    def plot_2d(self,oversample_t=3,oversample_omega=3,oversample_y=3):
        lut=pg.get_colormap_lut('grey')
        glw=pg.GraphicsLayoutWidget()
        glw.addLabel(self.title,colspan=8)
        glw.nextRow()
        plt=usp.plot.StackedTemporal2D(gl=glw.ci,luts={'intensity':lut,'phase':lut})
        self.result.pick_y().oversample_t(oversample_t).set_usp_plot(plt,0)
        result=self.result.oversample_y(oversample_y).oversample_t(oversample_t)
        result.set_usp_plot(plt)
        # TODO: civilized way of switching these plots on or off
        plt.image_plots.intensity.plot(result.t_peak.squeeze(),result.yp.squeeze())
        plt.image_plots.intensity.plot(result.pulse_front_cross_correlation['t'].squeeze(),result.yp.squeeze())
        
        glw.addHorizontalSpacer(30)
        plt=usp.plot.StackedFrequency2D(gl=glw.ci,luts={'intensity':lut,'phase':lut})
        self.result.pick_y().oversample_omega(oversample_omega).set_usp_plot(plt,0)
        self.result.oversample_y(oversample_y).oversample_omega(oversample_omega).set_usp_plot(plt)
        glw.resize(1200,700)
        glw.show()
        return glw
        
class MultiFrameOfflineReconstruction(OfflineReconstruction):
    """Multi-frame offline reconstruction, with specialized plotting methods."""
    Result=PolarSpectral2DMultiFrame
    Filterer=Filterer
    
    def pick_frame(self,num):
        return SingleFrameOfflineReconstruction(input=self.input.pick_frame(num),config=self.get_config(),filename=self.filename)
    
    def plot_2d(self,frame_num=0,oversample_t=3,oversample_omega=3,oversample_y=3):
        """Plot 2D single frame reconstruction with lineout of all frames overlaid.

        Args:
            frame_num (int): frame number for 2D reconstruction
            oversample_t (scalar): amount of temporal oversampling
            oversample_omega (scalar): amount of spectral oversampling
            oversample_y (scalar): amount of spatial oversampling
        """
        lut=pg.get_colormap_lut('grey')
        glw=pg.GraphicsLayoutWidget()
        glw.addLabel(self.title+', #%d'%frame_num,colspan=8)
        glw.nextRow()
        plt=usp.plot.StackedTemporal2D(gl=glw.ci,luts={'intensity':lut,'phase':lut})
        self.result.pick_y().oversample_t(oversample_t).set_usp_plot(plt,0)
        result=self.result.pick_frame(frame_num).oversample_y(oversample_y).oversample_t(oversample_t)
        result.set_usp_plot(plt)
        plt.image_plots.intensity.plot(result.t_peak.squeeze(),result.yp.squeeze())
        plt.image_plots.intensity.plot(result.pulse_front_cross_correlation['t'].squeeze(),result.yp.squeeze())
        #plt.image_plots.intensity.plot(result.t_cross_correlation,result.yp.squeeze())
        glw.addHorizontalSpacer(30)
        plt=usp.plot.StackedFrequency2D(gl=glw.ci,luts={'intensity':lut,'phase':lut})
        self.result.pick_y().oversample_omega(oversample_omega).set_usp_plot(plt,0)
        self.result.pick_frame(frame_num).oversample_y(oversample_y).oversample_omega(oversample_omega).set_usp_plot(plt)
        glw.resize(1200,700)
        glw.show()
        return glw

def load(filename=None,file=None):
    """Load a measurement.
    
    Only one of filename or file can be given.
        
    Args:
        filename (str): path of file to open
        file (file object): opened file object (binary mode)
    
    Returns:
        :class:`.MultiFrameOfflineReconstruction`: reconstruction object
    """
    if file is None:
        file=open(filename,'rb')
    else:
        assert filename is None
    data=pickle.load(file)
    return MultiFrameOfflineReconstruction(**data,filename=file.name)
    
        
