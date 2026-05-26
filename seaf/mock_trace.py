import os,pickle,logging
import numpy as np
import fourier as ft
import mathx
from math import pi
from mathx import uniformly_spaced_vector as usv
from physdata import c2pi_nmpfs,SI
from optics import Gaussian_pulse_IFWHM_on_T0
from .constants import *
from .shear_cal import ShearCalFit
from .mock_pulse import make_test_pulse,make_test_pulse_funky

logger=logging.getLogger(__name__)

class MockTrace:
    def __init__(self,shear_cal_fits=None,channels=None,opened=None,anc_IFWHM=200,thetas_mrad=[33,33],pulse=None,T_work=1e3,omega_work=8,Y_mm_work=0.3):
        """
        Args:
            shear_cal_fits (tuple): ShearCalibrationFit objects for A and B
            channels (dict): contains two dicts:
                blockers: keys A, B, TP
                filters: keys A, B
            anc_IFWHM (float): ancilla FWHM duration
            thetas_mrad (2-sequence of floats): ancilla angles w.r.t optical axis, both
                positive
            opened (dict): value of servo position above which beam is considered unblocked
                for TP, ancA and ancB
                
        Attributes:
            omega (shape n): frequency axis for performing calculations (rad/fs)
            t (shape  n): corresponding time axis (fs)
            y_mm (shape mx1): position (mm)
            y (shape mx1): pixels
            x (shape n): pixels
            image (shape mxn): spectrometer image
            ancillae_blocked (bool): if ancillae are blocked after the crystal
        """
        if shear_cal_fits is None:
            shear_cal_fits=(ShearCalFit(),)*2
        if channels is None:
            channels=dict(blockers=dict(TP=0,A=1,B=2),filters=dict(A=3,B=4))
        if opened is None:
            opened=dict(TP=0,A=0,B=0)
        if pulse is None:
            pulse=make_test_pulse()
        self.position=np.zeros(6)
        self.shear_cal_fits=shear_cal_fits
        self.channels=channels
        self.anc_IFWHM=anc_IFWHM
        self.thetas_mrad=mathx.reshape_vec(thetas_mrad,-3)
        self.opened=opened
        self.ancillae_blocked=True
        
        self.online=True
        
        Dt=2*pi/omega_work
        self.t=np.arange(-T_work/2,T_work/2,Dt)
        self.omega=ft.conj_axis(self.t,0.5,offset_type='start')
        self.ft=ft.FTD(x=self.t,k=self.omega,sign=1)
        self.y_mm=np.linspace(-Y_mm_work/2,Y_mm_work/2,200)[:,None]
        self._set_test_pulse(*pulse)
        self.w_anc=0.1
        self.update()
        
    def _set_test_pulse(self,omega=None,y_mm=None,Efy=None):
        Ef=mathx.interp1d_polar(omega,Efy,bounds_error=False,fill_value=0,axis=-1)(self.omega)
        Ef=mathx.interp1d_polar(y_mm.squeeze(),Ef,bounds_error=False,fill_value=0,axis=-2)(self.y_mm.squeeze())
        Et=self.ft.inv_trans(Ef)
        norm_fac=1/abs(Et).max()
        self.Et=Et*norm_fac
        self.Ef=Ef*norm_fac
    
    def set_test_pulse(self,*args,**kwargs):
        self._set_test_pulse(*args,**kwargs)
        self._update()
        
    def set_target(self,channel,position):
        self.position[channel]=position
        self._update()
    
    def set_ancillae_blocked(self,value):
        self.ancillae_blocked=value
        self._update()    
    
    def get_position(self,channel):
        return self.position[channel]
        
    def wait_until_at_target(self,extra_time=0):
        return
        
    def _update(self):
        self.update_needed=True
        
    def update(self):
        self.shear_xs=[self.position[self.channels['filters'][name]] for name in ('A','B')]
        # shear runs along -3
        self.opened_anc=mathx.reshape_vec(np.array([self.position[self.channels['blockers'][name]]>self.opened[name] for name in ('A','B')]),-3)
        self.opened_TP=self.position[self.channels['blockers']['TP']]>self.opened['TP']
        self.lamb_anc=mathx.reshape_vec(np.array([shear_cal_fit.eval(x) for shear_cal_fit,x in zip(self.shear_cal_fits,self.shear_xs)]),-3)
        self.omega_anc=c2pi_nmpfs/self.lamb_anc
        logger.debug('omega_anc=%g,%g, Omega=%g'%(tuple(self.omega_anc)+(self.omega_anc[1]-self.omega_anc[0],)))
        T0_anc=self.anc_IFWHM/Gaussian_pulse_IFWHM_on_T0
        # Prepare ancillae
        self.Et_anc=np.exp(-(self.y_mm/self.w_anc)**2-0.5*(self.t/T0_anc)**2-1j*self.t*self.omega_anc+1j*2*np.pi*np.random.rand(2,1,1))
        self.Ef_anc=self.ft.trans(self.Et_anc)
        # tilt
        signs=np.array([-1,1])[:,None,None]
        self.Ef_anc*=np.exp(1j*self.y_mm*self.omega*self.thetas_mrad/(SI['c']*1e-9)*signs)
        # blockers
        self.Ef_anc*=self.opened_anc
        self.Et_anc=self.ft.inv_trans(self.Ef_anc)
        
        Et=self.Et*self.opened_TP
        self.Et_upcon=Et*self.Et_anc
        self.Ef_upcon=self.ft.trans(self.Et_upcon)*self.omega
        self.If_sig=abs(self.Ef_upcon.sum(-3)+(not self.ancillae_blocked)*self.Ef_anc.sum(-3))**2
        
        self.image_0=self.If_sig
        self.y=np.arange(0,len(self.y_mm))[:,None]
        self.x=np.arange(0,len(self.omega))
        self.spec_cal=dict(omega=self.omega,corr_fac=np.ones(self.x.shape))
        
        self.update_needed=False
        
    def make_config(self,include_shear_cal=False):
        opened_closed={name:(self.opened[name]+1,self.opened[name]-1) for name in blocker_names}
        spec_cal_filename=os.path.join(os.path.expanduser('~'),'mock_SEAFSPIDER_spec_cal.p')
        print('Writing spec_cal to ',spec_cal_filename)
        pickle.dump(self.spec_cal,open(spec_cal_filename,'wb'))
        input=dict(channels=self.channels,opened_closed=opened_closed,spec_cal=spec_cal_filename)
        if include_shear_cal:
            input['shear_cal']={name:shear_cal.kwargs() for name,shear_cal in zip(('A','B'),self.shear_cal_fits)}
        config=dict(input=input,result=dict(micron_per_pix=usv.delta(self.y_mm)*1e3))
        return config
        #with open(os.path.join(os.path.expanduser('~')'data.yml', 'w') as outfile:

        
    
