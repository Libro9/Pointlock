import logging
from PyQt5 import QtGui, QtWidgets,QtCore
import numpy as np
import fourier
import hardware.qt.mock
from . import *
logger=logging.getLogger(__name__)
c2pi=2*np.pi*2.998e2

class MockSetup(QtCore.QObject):
    """Very basic pulse and SPIDER trace generator.
    TODO add features"""
    pulse_changed=QtCore.pyqtSignal()
    
    def __init__(self,config={},parent=None):
        QtCore.QObject.__init__(self,parent)
        # Generate spectrometer object - has its own controls for range, num. points,
        # noise, discretization etc
        self.spectrometer=hardware.qt.mock.Spectrometer(config.pop('spectrometer',{}))
        self.set_pulse()
        if len(config)>0:
            logger.warning('Unused config keys %s'%str(config.keys()))
        
    def set_pulse(self,t_fwhm_tl=30,omega_1=2.3546,omega_anc_mean=None,Omega=0.03,tau=200,
        phi2=0,phi3=5000):
        if omega_anc_mean is None:
            omega_anc_mean=omega_1
        # Generate pulse
        t=np.linspace(-1e3,1e3,1e4)
        omega_anc=np.array([-0.5,0.5])[:,None]*Omega+omega_anc_mean
        Et=np.exp(-0.5*(t/(t_fwhm_tl/1.6651))**2-1j*omega_1*t)
        Dt=t[1]-t[0]
        ftd_f=fourier.FTD(x=t,k_m=max(omega_1,np.pi/Dt),sign=1)
        self.omega_f=ftd_f.k
        omegap=self.omega_f-omega_1
        self.Ef_f=ftd_f.trans(Et)
        self.Ef_f*=np.exp(0.5j*omegap**2*phi2+1j/6*omegap**3*phi3)
        Et=ftd_f.inv_trans(self.Ef_f)
        # Generate SPIDER traces
        Et12=Et*np.exp(-1j*omega_anc*t)
        self.lamb_f=c2pi/self.omega_f
        self.Sf_f=abs(self.Ef_f+self.Ef_f*np.exp(1j*self.omega_f*tau))**2
        ftd_u=fourier.FTD(x=t,k_m=max(omega_1+omega_anc_mean,np.pi/Dt),sign=1)
        omega_u=ftd_u.k
        Ef12_u=ftd_u.trans(Et12) 
        self.Sf_u=abs(Ef12_u[0]+Ef12_u[1]*np.exp(1j*omega_u*tau))**2
        self.lamb_u=c2pi/omega_u
        self.set_mode(0)

    def set_mode(self,mode):
        try:
            if mode==self.mode:
                return
        except:
            pass
        if mode==FUNDAMENTAL:
            self.spectrometer.set_input(self.lamb_f,self.Sf_f)
        else:
            self.spectrometer.set_input(self.lamb_u*2,self.Sf_u)
        self.mode=mode
        
    def get_config(self):
        return dict(spectrometer=self.spectrometer.get_config())
