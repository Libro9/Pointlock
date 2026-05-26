import logging,itertools
import numpy as np
from scipy.interpolate import interp1d
from scipy.integrate import cumtrapz
import mathx
import mathx.phase
from optics.ssi import multishear_recon_complex

logger=logging.getLogger(__name__)

class Reconstructor:
    """
    Attributes:
        D_filt: E(omega-omega_A-Omega)*conj[E(omega-omega_A)]
        Gamma_filt: arg(D_filt)
    """
    def __init__(self,input,filterer,algorithm=None,y_0_change_threshold=5,If_source=('A',)):
        """
        Args:
            input:
            filterer:
            algorithm:
            y_0_change_threshold:
            If_source: ('A',) or ('AB','shear')
        """
        if algorithm is None:
            algorithm='integration'
        self.filterer=filterer
        self.input=input
        self.algorithm=algorithm
        self.y_0=None
        self.y_0_change_threshold=y_0_change_threshold
        self.If_source=tuple(If_source)
        
    def reconstruct(self):
        x=self.filterer.x
        self.omega_filt=mathx.interp1d_frac_ind(self.input.spec_cal['omega'],x)
        omega_A=self.input.omega_A
        Omega=self.input.Omega
        C=np.asarray(self.input.Cs)[:,None,None]
        self.y=self.filterer.y
        logger.debug('Starting reconstruction, filtered axes %dx%d',len(x),len(self.y))
        # Reconstruction axis
        if self.algorithm=='integration':
            Domega=self.input.Omega/3
        elif self.algorithm=='multishear':
            Domega=self.input.Omega
        self.omega=np.arange(self.omega_filt.min(),self.omega_filt.max(),Domega)-omega_A
        logger.debug('self.omega.shape=%s',self.omega.shape)
        # Amplitude
        corr_fac=mathx.interp1d_frac_ind(self.input.spec_cal['corr_fac'],x)
        if self.If_source==('A',):
            self.If_filt_src=np.maximum(self.filterer.filtered[('A',)].real,0)
            self.omega_If_filt=self.omega_filt-omega_A
        elif self.If_source==('AB','shear'):
            ab=abs(self.filterer.filtered[('AB','shear')])
            if ab.ndim==3:
                ab=ab[0]
            self.If_filt_src=ab
            self.omega_If_filt=self.omega_filt-omega_A-self.input.Omega/2
        else:
            raise ValueError('Unknown If_source %s.',self.If_source)
        self.If_filt=self.If_filt_src*corr_fac/self.omega_filt**2
        self.If=interp1d(self.omega_If_filt,self.If_filt,fill_value=0,bounds_error=False)(self.omega)
        # Centroid
        self.omega_centroid=mathx.moment(self.omega_If_filt,self.If_filt.sum(-2),1)
        self.omega_centroid_ind=abs(self.omega-self.omega_centroid).argmin()
        self.y_centroid=mathx.moment(self.y.squeeze(),self.If_filt.sum(-1),1)
        # To avoid resetting the results sequence every time because of a change in
        # y axis, only adjust y_0 if centroid has moved by more than threshold
        if self.y_0 is None or abs(self.y_centroid-self.y_0)>self.y_0_change_threshold:
            self.y_0=self.y_centroid
        assert np.isfinite(self.y_0)
        self.y_0_ind=abs(self.y-self.y_0).argmin()
        logger.debug('omega_centroid: %g rad/fs (#%d), y_centroid=%g, y_0_ind=%d',self.omega_centroid,self.omega_centroid_ind,self.y_centroid,self.y_0_ind)
        # phase and frequency axis
        self.D_filt=self.filterer.filtered[('AB','shear')]*self.filterer.filtered[('AB','calib')].conj()
        self.D_filt*=np.exp(-1j*self.y*self.filterer.ky_centroid_calib*Omega*C/(2*omega_A))
        if self.algorithm=='integration':
            ephi=self.reconstruct_integration()
        elif self.algorithm=='multishear':
            ephi=self.reconstruct_multishear()
        Ef=self.If**0.5*ephi
        # Subtract linear phase of each central row
        omegap=self.omega-self.omega_centroid
        Ef_0=Ef[...,[self.y_0_ind],:]
        linear_phase=mathx.eval_iterated(lambda Ef:mathx.phase.optimal_linear_phase(omegap,Ef),[Ef_0],[-1])
        logger.debug('linear_phase=%s',linear_phase)
        Ef*=np.exp(-1j*(linear_phase[0]*omegap+linear_phase[1]))
        ## Zero 'average' phase of each central row - no, this doesn't work with a big PFT
        # Ef_0=Ef[...,[self.y_0_ind],:]
        # Ef_0*=np.exp(-1j*np.angle((Ef_0*abs(Ef_0)).sum()))
        # Ef*=np.exp(-1j*np.angle((Ef*Ef_0.conj()).sum(-1,keepdims=True)))
        # Zero phase at central frequency of each row
        Ef*=np.exp(-1j*np.angle(Ef[...,[self.omega_centroid_ind]]))
        self.phif=mathx.unwrap(np.angle(Ef),self.omega_centroid_ind,axis=-1)
        
        def listify(x):
            if isinstance(x,list):
                return x
            else:
                return [x]
        datetimes=tuple(itertools.chain.from_iterable(listify(self.input.datetimes[key]) for key in (('A',),('AB','calib'),('AB','shear'))))
        datetimes = [t for t in datetimes if t]
        self.input_datetime_range=min(datetimes),max(datetimes)
        
    def reconstruct_integration(self):
        assert self.input.Cs==[1]        
        Omega=self.input.Omega
        omega_A=self.input.omega_A
        self.omega_phif_filt=self.omega_filt-omega_A-Omega/2
        self.omega_centroid_phif_filt_ind=abs(self.omega_phif_filt-self.omega_centroid).argmin()
        Gamma_filt=np.angle(self.D_filt)
        Gamma_filt_omega_centroid=Gamma_filt[...,[self.omega_centroid_phif_filt_ind]]
        Gamma_filt_omega_centroid_unwrapped=mathx.unwrap(Gamma_filt_omega_centroid,self.y_0_ind,-2)
        self.Gamma_filt=Gamma_filt+Gamma_filt_omega_centroid_unwrapped-Gamma_filt_omega_centroid        
        logger.debug('self.omega_filt.shape=%s, self.Gamma_filt.shape=%s',self.omega_filt.shape,self.Gamma_filt.shape)
        # Integrate - negate omega because of definition of Gamma_filt
        phif_filt=cumtrapz(self.Gamma_filt[0],self.omega_filt,initial=0)/(-Omega)
        
        
        phif=interp1d(self.omega_phif_filt,phif_filt,fill_value=0,bounds_error=False)(self.omega)
        return np.exp(1j*phif)
        
    def reconstruct_multishear(self):
        omega_A=self.input.omega_A
        self.D=interp1d(self.omega_filt-omega_A,self.D_filt,fill_value=0,bounds_error=False)(self.omega)
        D=self.D.swapaxes(-3,-2)
        C=-np.asarray(self.input.Cs)[:,None]
        print('Dshape={}'.format(D.shape))
        ephi,eeta,resids,self.slices,eGamma=multishear_recon_complex(D,C)
        self.Gamma=np.angle(eGamma.swapaxes(-3,-2))
        self.resids=[resid.swapaxes(-3,-2).squeeze() for resid in resids]
        ephi=ephi[...,:,[-1],:].swapaxes(-3,-2)
        # Zeroth dimension is shear. If only three dimensions total, then get rid
        # of it.
        if ephi.ndim==3:
            ephi=ephi[0]
        return ephi
        
    def get_config(self):
        return dict(algorithm=self.algorithm,y_0_change_threshold=self.y_0_change_threshold,If_source=self.If_source)
        
        
    
        
        
