"""Stationary phase approximations"""
from scipy.special import airy
import numpy as np
from mathx.spa import *
##
def test_approximate_phase_inflexion():
    ## Zero derivative
    g0=2
    g1=0
    S0=4
    S1=5
    S3=6
    w=10
    t=np.linspace(-50,50,5e6)
    S=S0+S1*t+S3*t**3/6
    f=(g0+g1*t)*np.exp(1j*S-0.5*(t/w)**2)
    intf_num=np.trapz(f,t)
    intf_spa=approximate_phase_inflexion(g0,g1,S0,S1,S3)
    assert np.isclose(intf_num,intf_spa,rtol=1e-2)
    ##
    g0=0
    g1=2
    S0=4
    S1=5
    S3=6
    w=10
    t=np.linspace(-50,50,5e6)
    S=S0+S1*t+S3*t**3/6
    f=(g0+g1*t)*np.exp(1j*S-0.5*(t/w)**2)
    intf_num=np.trapz(f,t)
    intf_spa=approximate_phase_inflexion(g0,g1,S0,S1,S3)
    assert np.isclose(intf_num,intf_spa,rtol=1e-2)
    
def test_integrate_quadratic_phase():
    ##
    def ffun(x):
        # Offset Gaussian
        return np.exp(-((x-1)/1)**2)
    xc=np.linspace(-5,7) # Coarse mesh
    fc=ffun(xc)
    xf=np.linspace(-5,7,2e4) # Fine mesh
    ff=ffun(xf)
    # Test a range of values for alpha - can even do positive imaginary numbers
    for alpha in (-0.1,0.1,-1,1,5,-5,-50,50,-100,100,1j,50j,2j-50):
        rc=integrate_quadratic_phase(xc,fc,alpha)
        yf=ff*np.exp(1j*alpha*xf**2/2)
        rf=yf.sum()*(xf[1]-xf[0])
        assert np.isclose(rc,rf)
##
if __name__=="__main__":
    test_approximate_phase_inflexion()
    test_integrate_quadratic_phase()
