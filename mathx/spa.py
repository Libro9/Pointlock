"""Stationary phase approximations"""
from scipy.special import airy
import numpy as np
from mathx import uniformly_spaced_vector as usv
import fourier
##
def approximate_phase_inflexion(g,gp,phi,phip,phippp):
    """Approximate oscillatory integral around inflexion point of phase.
    
    See ICFO #1 p58, or Austin et al. PRA 86 023813 (2012).
    All arguments at inflexion point. By assumption, the second derivative of
    the phase is zero.
    
    Args:
        g: pre-exponential factor
        gp: derivative of g
        phi: phase
        phip: first derivative of phase
        phippp: third derivative of phase

    Returns:
        r: the integral
    """
    a=(2/phippp)**(1/3)
    x=phip*a
    # From profiling, I know that for large inputs most time is spent (unsuprisingly) in evaluation the Airy function.
    # Could it be made faster by not computing the B functions?
    Ai,Aip,_,_=airy(x)
    r=2*np.pi*a*np.exp(1j*phi)*(g*Ai+a*gp*Aip/1j)
    return r
    
def integrate_quadratic_phase(x,f,alpha,axis=None):
    """Integral of f(x)exp(i*alpha*x^2/2) using 'beam propagation' method.
    
    We use the idea of the Sziklas-Siegman transform for propagating beams with
    a large quadratic wavefront at the sampling rate required by the field without
    the quadratic wavefront.
    
    Notation and equation numbers refer to
    Hello & Vinet, J. Optics (Paris) 27, 1996, p265,
    with k=1 (arbitrarily).
    """
    if axis is None:
        axis=usv.get_axis(x)
    deltax=usv.delta(x,axis)
    num_x=np.shape(x)[axis]
    X=deltax*num_x # range of X
    # Choose this so eq. (13) cancels out the phase factor
    z0=1/alpha
    # Choose magnification so that propagated (scaled) domain matches the "far
    # field" size. Derivation in Dane's RT6 p137.
    M=z0/(z0-X*deltax/(2*np.pi))
    L=z0*(M-1)
    # Propagate a distance L/M 
    kx=fourier.conj_axis(x)
    ft=fourier.trans(x,-1,f,kx,axis)
    ft=ft*np.exp(-1j*kx**2/2*L/M)
    f=fourier.trans(kx,1,ft,x,axis)
    # Eq. (16)
    xp=x*M
    deltaxp=deltax*M
    f=f*np.exp(1j*xp**2/(2*(z0+L)))/M**0.5
    # The quadratic phase is now gone, so we can evaluate the integral by summing
    return f.sum(axis,keepdims=True)*deltaxp
    
    
    
    
    

