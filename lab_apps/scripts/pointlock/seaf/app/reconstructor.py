"""SEA-F-SPIDER GUI reconstruction subsystem

Todos:
    * label in settings giving sizes
    * info about residuals for multishear
    * option to use AB shear for intensity
""" 
import logging,math
import numpy as np
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg
from ..reconstructor import Reconstructor

logger=logging.getLogger(__name__)

IF_SOURCES=(('A',),('AB','shear')),('A (DC filtered)','AB (AC filtered)')

class ReconstructorObject(Reconstructor,QtCore.QObject):
    # If True, reconstruction was successful, draw pulse
    finished=QtCore.pyqtSignal(bool)
    
    def __init__(self,parent=None,**kwargs):
        QtCore.QObject.__init__(self,parent)
        Reconstructor.__init__(self,**kwargs)  
        self.plots_widget=pg.GraphicsLayoutWidget()
        self.settings_widget=self._setup_settings()
        self.setup_plots()
        
    def setup_plots(self):
        logger.info('Setting up reconstructor plots for Cs=%s',self.input.Cs)
        gl=self.plots_widget
        gl.clear()
        gl.addLabel('<br>'.join(('Shear','mrad/fs')))
        gl.addLabel('SNR',colspan=3)
        gl.nextCol()
        gl.addLabel('Phase differences',colspan=3)
        gl.nextCol()
        gl.addLabel('Residuals',colspan=3)
        gl.nextRow()
        def make_row(bottom):
            label=gl.addLabel(rowspan=4)
            def make_plot(label,colormap,left=False):
                # 2D plot
                plot_2d=gl.addAlignedPlot()
                if bottom:
                    plot_2d.setLabel('bottom','&omega; (rad/fs)')
                else:
                    plot_2d.hideAxis('bottom')
                if left:
                    plot_2d.setLabel('left','y (pix)')
                else:
                    plot_2d.hideAxis('left')
                image=pg.ImageItem(lut=pg.get_colormap_lut(colormap))
                plot_2d.addItem(image)
                omega_centroid_ind=pg.InfiniteLine(pen=pg.mkPen('w',style=pg.DashLine))
                plot_2d.addItem(omega_centroid_ind)
                y_0_ind=pg.InfiniteLine(angle=0,pen=pg.mkPen('w',style=pg.DashLine))
                plot_2d.addItem(y_0_ind)
                # vs omega plot
                plot_omega=pg.add_right_axis(plot_2d,label=label)
                plot_omega.setZValue(0) # needed to make its contents appear above the 2D plot
                curve_omega=plot_omega.plot(pen=pg.mkPen('g',width=2))
                # vs y plot
                plot_y=pg.add_top_axis(plot_2d,label=label)
                plot_y.setZValue(0)
                curve_y=plot_y.plot(pen=pg.mkPen('g',width=2))
                loc=locals()
                return {key:loc[key] for key in {'plot_2d','image','omega_centroid_ind','y_0_ind','plot_omega','curve_omega','plot_y','curve_y'}}
                #return dict(plot_2d=plt2d,image=image,omega_centroid_ind=omega_centroid_ind,y_0_ind=y_0_ind,plot_omega=plot_omega,curve_omega=curve_omega,plt1d_h=plt1d_h)
            snr=make_plot('SNR','flame',True)
            gl.addHorizontalSpacer(10)
            Gamma=make_plot('&Gamma; (&pi;)','bipolar')
            gl.addHorizontalSpacer(10)
            resid=make_plot('residual (&pi;)','bipolar')
            gl.nextRows(space=10)
            return dict(label=label,signal_to_noise=snr,Gamma=Gamma,resid=resid)
        self.rows=[make_row(l==len(self.input.Cs)-1) for l in range(len(self.input.Cs))]
        # Link dependent axes
        for row in self.rows[1:]:
            # individual y axes
            for key in ('signal_to_noise','Gamma','resid'):
                    row[key]['plot_omega'].setYLink(self.rows[0][key]['plot_omega'])
                    row[key]['plot_y'].setXLink(self.rows[0][key]['plot_y'])
        # Link independent axes
        prev_plot_2d=None
        for row in self.rows:
            for key in ('signal_to_noise','Gamma','resid'):
                # vs omega
                plot_2d=row[key]['plot_2d']
                plot_2d.setXLink(prev_plot_2d)
                plot_2d.setYLink(prev_plot_2d)
                prev_plot_2d=plot_2d
                
    def _setup_settings(self):
        w=QtGui.QWidget()
        vbox=QtGui.QVBoxLayout(w)
        vbox.setAlignment(QtCore.Qt.AlignTop)
        hbox=QtGui.QHBoxLayout()
        # Algorithm
        hbox.addWidget(QtGui.QLabel('Algorithm'))
        vbox.addLayout(hbox)
        cb=QtGui.QComboBox()
        cb.addItem('integration')
        cb.addItem('multishear')
        cb.setCurrentIndex(cb.findText(self.algorithm))
        cb.currentIndexChanged[str].connect(self.set_algorithm)
        self.algorithm_combo=cb
        hbox.addWidget(cb)
        # If_source
        hbox=QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(QtGui.QLabel('If source:'))
        cb=QtGui.QComboBox()
        for source in IF_SOURCES[1]:
            cb.addItem(source)
        cb.setCurrentIndex(IF_SOURCES[0].index(self.If_source))
        cb.currentIndexChanged.connect(self.set_If_source)
        hbox.addWidget(cb)
        self.status=QtGui.QLabel('')
        vbox.addWidget(self.status)
        return w

    def set_algorithm(self,algorithm):
        self.algorithm=algorithm
        self.reconstruct()

    def set_If_source(self,index):
        self.If_source=IF_SOURCES[0][index]
        self.reconstruct()
        
    def reconstruct(self):
        logger.debug('Checking for missing filtered keys')
        missing=[key for key in (('A',),('AB','calib'),('AB','shear')) if key not in self.filterer.filtered]
        if len(missing)>0:
            keys_str=', '.join((' '.join(key) for key in missing))
            logger.info('Missing %s',keys_str)
            self.status.setText('Missing %s'%keys_str)
            for row in self.rows:
                for key in ('signal_to_noise','Gamma','resid'):
                    plts=row[key]
                    plts['curve_omega'].setData(x=[],y=[])
                    plts['image'].setImage(np.zeros((2,2)))
            self.finished.emit(False)
            return
        self.status.setText('Reconstructing...')
        super().reconstruct() # All non-GUI reconstruction occurs here
        self.status.setText('Done')
        # --- Update GUI ---
        # shear indicators
        for row,C in zip(self.rows,self.input.Cs):
            row['label'].setText('%.1f'%(self.input.Omega*C*1e3))
        y=self.y.squeeze()
        # Reconstruction internals plots
        if self.algorithm=='integration':
            # Update SNR and Gamma plots (no residuals in integration mode)
            rect=pg.axes_to_rect(self.omega_phif_filt,y)
            for row,D_filt,Gamma in zip(self.rows,self.D_filt,self.Gamma_filt):
                plts=row['signal_to_noise']
                plts['curve_omega'].setData(x=self.omega_phif_filt,y=abs(D_filt[self.y_0_ind]))
                plts['curve_y'].setData(y=y,x=abs(D_filt[:,self.omega_centroid_phif_filt_ind]))
                plts['image'].setImage(abs(D_filt).T)
                plts['image'].setRect(rect)
                plts=row['Gamma']
                plts['curve_omega'].setData(x=self.omega_phif_filt,y=Gamma[self.y_0_ind]/math.pi)
                plts['curve_y'].setData(y=y,x=Gamma[:,self.omega_centroid_phif_filt_ind]/math.pi)
                plts['image'].setImage(Gamma.T/math.pi)
                plts['image'].setRect(rect)
        elif self.algorithm=='multishear':
            # Update SNR, Gamma and residuals plots
            rect=pg.axes_to_rect(self.omega,y)
            # Iterate over shears
            for row,D,Gamma,resid,slice in zip(self.rows,self.D,self.Gamma,self.resids,self.slices):
                plts=row['signal_to_noise']
                plts['curve_omega'].setData(x=self.omega,y=abs(D[self.y_0_ind]))
                plts['curve_y'].setData(y=y,x=abs(D[:,self.omega_centroid_ind]))
                plts['image'].setImage(abs(D).T)
                plts['image'].setRect(rect)
                plts=row['Gamma']
                plts['curve_omega'].setData(x=self.omega,y=Gamma[self.y_0_ind]/math.pi)
                plts['curve_y'].setData(y=y,x=Gamma[:,self.omega_centroid_ind]/math.pi)
                plts['image'].setImage(Gamma.T/math.pi)
                plts['image'].setRect(rect)
                plts=row['resid']
                omega=self.omega[slice]
                plts['curve_omega'].setData(x=omega,y=resid[self.y_0_ind]/math.pi)
                plts['curve_y'].setData(y=y,x=resid[:,self.omega_centroid_ind]/math.pi)
                plts['image'].setImage(resid.T/math.pi)
                plts['image'].setRect(pg.axes_to_rect(omega,y))
        # Update centroid/origin indicators on all plots
        for row in self.rows:
            for key in ['Gamma','resid','signal_to_noise']:
                plts=row[key]
                plts['omega_centroid_ind'].setPos(self.omega_centroid)
                plts['y_0_ind'].setPos(self.y_0)
        self.finished.emit(True)
        
        
        
        
            
        
            
            
            
            
        
