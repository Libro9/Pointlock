import logging
from datetime import datetime
from ..mock_pulse import *
from PyQt5 import QtGui, QtWidgets,QtCore
from hardware.qt import CameraWidget
import fourier as ft
import pyqtgraph_extended as pg
from math import pi
from mathx import uniformly_spaced_vector as usv
from mathx import *
from physdata import c2pi_nmpfs,SI
from optics import Gaussian_pulse_IFWHM_on_T0
#from .constants import *
from twtools import *
import usp.plot

logger=logging.getLogger(__name__)


class MockPulseGenerator(QtGui.QWidget):
    """
    Attributes:
        mock (seaf.mock_trace.MockTrace)
    """
    # emitted when the pulse is changed (e.g. by the user)
    pulse_changed=QtCore.pyqtSignal(object,object,object)
    
    def __init__(self,parent=None):
        """
        Args:
            mock (seaf.mock instance)
        """
        QtGui.QWidget.__init__(self,parent)

        hbmain = QtGui.QHBoxLayout()
        
        glw=pg.GraphicsLayoutWidget()
        
        self.freq_plot=usp.plot.StackedFrequency2D(gl=glw.ci)
        self.freq_plot.set_pulse(0,pen='r')
        self.temp_plot=usp.plot.StackedTemporal2D(gl=glw.ci)
        self.temp_plot.set_pulse(0,pen='r')
        self.temp_plot.image_plots.intensity.setYLink(self.freq_plot.image_plots.intensity)
        
        hbmain.addWidget(glw)
        
        # all plots on the left side of GUI:
        # vbleft = QtGui.QVBoxLayout()
        # vbhb1 = QtGui.QHBoxLayout()
        # vbhb2 = QtGui.QHBoxLayout()
        
        
        #self.plt_Efy = pg.PlotWidget(title = "Efy")
        #self.plt_Efy.setLabel('left', "y (pixel)")
        #self.plt_Efy.setLabel('bottom', "omega (rad/fs)")

        # self.plt_Ety = pg.PlotWidget(title = "Ety")
        # self.plt_Ety.setLabel('left', "y (pixel)")
        # self.plt_Ety.setLabel('bottom', "time (fs)")

        #   self.plt_Etyreal = pg.PlotWidget(title = "Ety real")
        # self.plt_Etyreal.setLabel('left', "y (pixel)")
        # self.plt_Etyreal.setLabel('bottom', "time (fs)")

        # self.plt_Efy1d = pg.PlotWidget(title = "Efy 1d")
        # self.plt_Efy1d.setLabel('left', "intensity (arb.u.)")
        # self.plt_Efy1d.setLabel('bottom', "omega (rad/fs)")

        #   self.plt_Ety1d = pg.PlotWidget(title = "Ety 1d")
        # self.plt_Ety1d.setLabel('left', "intensity (arb.u.)")
        # self.plt_Ety1d.setLabel('bottom', "time (fs)")
        # 
        # self.plt_Ety1dreal = pg.PlotWidget(title = "Ety 1d real")
        # self.plt_Ety1dreal.setLabel('left', "intensity (arb.u.)")
        # self.plt_Ety1dreal.setLabel('bottom', "time (fs)")
        # self.plt_Ety1dreal_line  = self.plt_Ety1dreal.plot(pen=pg.mkPen('r', width=2))

        # vbhb1.addWidget(self.plt_Efy)
        # vbhb1.addWidget(self.plt_Ety)
        # vbhb1.addWidget(self.plt_Etyreal)
        # 
        # vbhb2.addWidget(self.plt_Efy1d)
        # vbhb2.addWidget(self.plt_Ety1d)
        # vbhb2.addWidget(self.plt_Ety1dreal)
        
        
        # vbleft.addLayout(vbhb1)
        # vbleft.addLayout(vbhb2)
        
        ############################################################################################
        # all controls on the right side of GUI:
        vbright = QtGui.QVBoxLayout() 
        #sb.valueChanged.connect(self.update) # todo add this to all spinboxes to autoupdate when things change

        groupBox   = QtGui.QGroupBox("sampling")
        groupBoxvb = QtGui.QVBoxLayout() 
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spectral window points:', self)
        self.sampling_spectralpoints = pg.SpinBox(value=200, step=1, bounds=[None, None])
        self.sampling_spectralpoints.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.sampling_spectralpoints)
        #groupBoxvb.addLayout(vbhb)
        
        #vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spectral window (rad):', self)
        self.sampling_spectralwindow = pg.SpinBox(value=3, step=0.1, bounds=[None, None])
        self.sampling_spectralwindow.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.sampling_spectralwindow)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spatial window points:', self)
        self.sampling_spatialwindowpoints = pg.SpinBox(value=50, step=1, bounds=[None, None])
        self.sampling_spatialwindowpoints.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.sampling_spatialwindowpoints)
        #groupBoxvb.addLayout(vbhb)
        
        #vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spatial window:', self)
        self.sampling_spatialwindow = pg.SpinBox(value=0.2, step=0.05, bounds=[None, None])
        self.sampling_spatialwindow.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.sampling_spatialwindow)
        groupBoxvb.addLayout(vbhb)
        
        
        groupBox.setLayout(groupBoxvb) 
        vbright.addWidget(groupBox)
        

        vbrighthbpulses = QtGui.QHBoxLayout() 
        
        groupBox1  = QtGui.QGroupBox("pulse 1")
        groupBox1vb = QtGui.QVBoxLayout() 
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('omega_0 (rad/fs):', self)
        self.pulse1_omega0 = pg.SpinBox(value=2.35, step=0.1, bounds=[None, None])
        self.pulse1_omega0.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_omega0)
        groupBox1vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('omega FWHM (mrad/fs):', self)
        self.pulse1_omegafwhmmradfs = pg.SpinBox(value=800, step=10, bounds=[None, None])
        self.pulse1_omegafwhmmradfs.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_omegafwhmmradfs)
        groupBox1vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spec profile order:', self)
        self.pulse1_specprofileorder = pg.SpinBox(value=2, step=2, bounds=[2, None])
        self.pulse1_specprofileorder.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_specprofileorder)
        groupBox1vb.addLayout(vbhb)
       
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('CEP (pi rad):', self)
        self.pulse1_cep_pirad = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.pulse1_cep_pirad.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_cep_pirad)
        groupBox1vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_1 (fs^1):', self)
        self.pulse1_phi_1 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse1_phi_1.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_phi_1)
        groupBox1vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_2 (fs^2):', self)
        self.pulse1_phi_2 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse1_phi_2.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_phi_2)
        groupBox1vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_3 (fs^3):', self)
        self.pulse1_phi_3 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse1_phi_3.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_phi_3)
        groupBox1vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_4 (fs^4):', self)
        self.pulse1_phi_4 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse1_phi_4.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_phi_4)
        groupBox1vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('rel. energy:', self)
        self.pulse1_energy = pg.SpinBox(value=1, step=0.1, bounds=[None, None])
        self.pulse1_energy.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse1_energy)
        groupBox1vb.addLayout(vbhb)
        
        groupBox1.setLayout(groupBox1vb) 
        


        groupBox2  = QtGui.QGroupBox("pulse 2")
        groupBox2vb = QtGui.QVBoxLayout() 
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('omega_0 (rad/fs):', self)
        self.pulse2_omega0 = pg.SpinBox(value=2.35, step=0.1, bounds=[None, None])
        self.pulse2_omega0.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_omega0)
        groupBox2vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('omega FWHM (mrad/fs):', self)
        self.pulse2_omegafwhmmradfs = pg.SpinBox(value=800, step=10, bounds=[None, None])
        self.pulse2_omegafwhmmradfs.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_omegafwhmmradfs)
        groupBox2vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spec profile order:', self)
        self.pulse2_specprofileorder = pg.SpinBox(value=2, step=2, bounds=[2, None])
        self.pulse2_specprofileorder.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_specprofileorder)
        groupBox2vb.addLayout(vbhb)
       
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('CEP (pi rad):', self)
        self.pulse2_cep_pirad = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.pulse2_cep_pirad.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_cep_pirad)
        groupBox2vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_1 (fs^1):', self)
        self.pulse2_phi_1 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse2_phi_1.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_phi_1)
        groupBox2vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_2 (fs^2):', self)
        self.pulse2_phi_2 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse2_phi_2.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_phi_2)
        groupBox2vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_3 (fs^3):', self)
        self.pulse2_phi_3 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse2_phi_3.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_phi_3)
        groupBox2vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phi_4 (fs^4):', self)
        self.pulse2_phi_4 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.pulse2_phi_4.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_phi_4)
        groupBox2vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('rel. energy:', self)
        self.pulse2_energy = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.pulse2_energy.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.pulse2_energy)
        groupBox2vb.addLayout(vbhb)
        
        groupBox2.setLayout(groupBox2vb) 

        vbrighthbpulses.addWidget(groupBox1)
        vbrighthbpulses.addWidget(groupBox2)
        vbright.addLayout(vbrighthbpulses)


        groupBox   = QtGui.QGroupBox("spatial properties")
        groupBoxvb = QtGui.QVBoxLayout() 
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('waist (mm):', self)
        self.spatial_waist = pg.SpinBox(value=0.1, step=0.05, bounds=[None, None])
        self.spatial_waist.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.spatial_waist)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spatial profile order:', self)
        self.spatial_profileorder = pg.SpinBox(value=2, step=2, bounds=[2, None])
        self.spatial_profileorder.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.spatial_profileorder)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phase2:', self)
        self.spatial_phase2 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.spatial_phase2.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.spatial_phase2)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phase3:', self)
        self.spatial_phase3 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.spatial_phase3.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.spatial_phase3)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('phase4:', self)
        self.spatial_phase4 = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.spatial_phase4.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.spatial_phase4)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('spatial chirp:', self)
        self.spatial_spatialchirp = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.spatial_spatialchirp.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.spatial_spatialchirp)
        groupBoxvb.addLayout(vbhb)
        
        groupBox.setLayout(groupBoxvb) 
        vbright.addWidget(groupBox)
        
        
        
        groupBox   = QtGui.QGroupBox("Propagation:")
        groupBoxvb = QtGui.QVBoxLayout() 
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('SPM (pi rad):', self)
        self.propagation_spm = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.propagation_spm.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.propagation_spm)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('pulse front tilt (fs/um):', self)
        self.propagation_pulsefronttilt = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.propagation_pulsefronttilt.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.propagation_pulsefronttilt)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('pulse front quad (fs^2/um):', self)
        self.propagation_pulsefrontquad = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.propagation_pulsefrontquad.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.propagation_pulsefrontquad)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('pulse front cube (fs^3/um):', self)
        self.propagation_pulsefrontcube = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.propagation_pulsefrontcube.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.propagation_pulsefrontcube)
        groupBoxvb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('pulse front quart (fs^4/um):', self)
        self.propagation_pulsefrontquart = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.propagation_pulsefrontquart.valueChanged.connect(self.update)
        vbhb.addWidget(l)
        vbhb.addWidget(self.propagation_pulsefrontquart)
        groupBoxvb.addLayout(vbhb)
        
        # vbhb = QtGui.QHBoxLayout()
        # l = QtGui.QLabel('diffraction (Rayleighs):', self)
        # self.propagation_diffraction = pg.SpinBox(value=0, step=1, bounds=[None, None])
        # self.propagation_diffraction.valueChanged.connect(self.update)
        # vbhb.addWidget(l)
        # vbhb.addWidget(self.propagation_diffraction)
        # groupBoxvb.addLayout(vbhb)
        
        groupBox.setLayout(groupBoxvb) 
        vbright.addWidget(groupBox)

        self.runbtn = QtGui.QPushButton('update calculation', self)
        self.runbtn.clicked.connect(self.update)
        vbright.addWidget(self.runbtn)


        
        #hbmain.addLayout(vbleft)
        hbmain.addLayout(vbright)
        
        self.setLayout(hbmain)
        self.setGeometry(200, 40, 1000, 500)
        self.setWindowTitle('MockPulse')
        
    def update(self):
        #self.omega,self.y_mm,self.Efy=make_test_pulse( phi_2= self.pulse1_phi_2.value() )
        Nw = self.sampling_spectralpoints.value()
        Dw = self.sampling_spectralwindow.value()
        pulse1_omega_0 = self.pulse1_omega0.value()
        pulse2_omega_0 = self.pulse2_omega0.value()
        
        omega = pulse1_omega_0 + np.linspace(-Dw,Dw,Nw)
        t   = ft.conj_axis(omega)
        
        Ny    = self.sampling_spatialwindowpoints.value()
        Dy    = self.sampling_spatialwindow.value()
        y_mm  = np.linspace(-Dy,Dy,Ny)[:,None]
        
        w_mm = self.spatial_waist.value()
        
        
        pulse1_Ef = mygauss(omega-pulse1_omega_0, fwhm=self.pulse1_omegafwhmmradfs.value()*1e-3, power=self.pulse1_specprofileorder.value())
        pulse1_spectralphase = pulse_phase_ceo(omega-pulse1_omega_0, np.array([self.pulse1_cep_pirad.value()*np.pi, self.pulse1_phi_1.value(), self.pulse1_phi_2.value(), self.pulse1_phi_3.value(), self.pulse1_phi_4.value()]))
        pulse1_Ef = pulse1_Ef * np.exp(1j * pulse1_spectralphase)
        
        pulse2_Ef = mygauss(omega-pulse2_omega_0, fwhm=self.pulse2_omegafwhmmradfs.value()*1e-3, power=self.pulse2_specprofileorder.value())
        pulse2_spectralphase = pulse_phase_ceo(omega-pulse2_omega_0, np.array([self.pulse2_cep_pirad.value()*np.pi, self.pulse2_phi_1.value(), self.pulse2_phi_2.value(), self.pulse2_phi_3.value(), self.pulse2_phi_4.value()]))
        pulse2_Ef = pulse2_Ef * np.exp(1j * pulse2_spectralphase)

        
        Ef = self.pulse1_energy.value()*pulse1_Ef + self.pulse2_energy.value()*pulse2_Ef
        
        #Efy = Ef * np.exp(-(y_mm/w_mm)**2) 
        Ey =  np.exp(-(y_mm/w_mm)**self.spatial_profileorder.value())    #exp(-(x/waist).^(2*spat_order));
        Ey = Ey * np.exp(1j*self.spatial_phase2.value()/2 * y_mm**2) 
        Ey = Ey * np.exp(1j*self.spatial_phase3.value()/6 * y_mm**3)
        Ey = Ey * np.exp(1j*self.spatial_phase4.value()/24 * y_mm**4)
        
        Efy = Ef * Ey
        
        Efy = Efy * np.exp(1j * self.propagation_pulsefronttilt.value()*1e3  * ((omega-pulse1_omega_0) * y_mm**1 )) # linear pulse front tilt
        Efy = Efy * np.exp(1j * self.propagation_pulsefrontquad.value()*1e3  * ((omega-pulse1_omega_0) * y_mm**2 )) # quadratic pulse front distortion
        Efy = Efy * np.exp(1j * self.propagation_pulsefrontcube.value()*1e3  * ((omega-pulse1_omega_0) * y_mm**3 )) # cubic pulse front distortion
        Efy = Efy * np.exp(1j * self.propagation_pulsefrontquart.value()*1e3 * ((omega-pulse1_omega_0) * y_mm**4 )) # quartic pulse front distortion
        
        
        Ety = ft.trans(omega, -1, Efy, t)
        
        Ety = Ety * np.exp(1j * self.spatial_spatialchirp.value() * t * y_mm); # apply spatial chirp
        Ety = Ety * np.exp(1j * abs_sqd(Ety)/abs_sqd(Ety).max() * self.propagation_spm.value()*np.pi ); # apply SPM
        
        Efy = ft.trans(t, 1, Ety, omega)

        self.freq_plot.set_pulse_2D(omega=omega,y=y_mm,Ef=Efy)
        self.freq_plot.set_pulse(0,omega=omega,Ef=Efy[abs(y_mm).argmin()])

        Ety_plot = Ety #* np.exp(1j*t*pulse1_omega_0)
        self.temp_plot.set_pulse_2D(t=t, y=y_mm, Et=Ety_plot)
        self.temp_plot.set_pulse(0,t=t, Et=Ety_plot[abs(y_mm).argmin()])
        
       
        self.pulse_changed.emit(omega, y_mm, Efy)
        
        
       
