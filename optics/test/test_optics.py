import numpy as np
import mathx
from math import pi
from optics import *
from qdht import QDHT
import pyqtgraph as pg
from fourier import FTD

def test_grating_pair_dispersion():
    # Experimental test on 7/12/2016. Moved Red Dragon grating 0.05 mm, chirp
    # changed by 360+/-50 fs as measured on SPIDER
    theta_inc=-30*pi/180
    Lamb=1/1400e3
    lamb=800e-9
    beta2p,beta3p,theta_diff,betap=grating_pair_dispersion(Lamb,lamb,theta_inc,1)
    assert np.isclose(sin(theta_diff),sin(theta_inc)+lamb/Lamb)
    # about 8 degrees
    theta_defl=theta_diff+theta_inc 
    beta2=beta2p*cos(theta_inc)
    beta3=beta3p*cos(theta_inc)
    assert -400<beta2*0.05e-3*1e30<300
    
def test_propagate_Sziklas_Siegman_cylindrical_symmetry():
    ##
    # Will check the Gaussian beam focusing formula w_foc=f*lamb/(pi*w_coll)
    lamb=632e-9
    w_coll=2e-3
    R=w_coll*3
    ht=QDHT(20)
    r=ht.points(R)
    f=0.3
    k=2*np.pi/lamb
    w_foc_theor=f*lamb/(np.pi*w_coll)
    R_foc=w_foc_theor*3
    M=R_foc/R
    # Sample beam at lens
    E_bef_lens=GaussianBeam(lamb,w_0=w_coll).E(f,r)
    E_aft_lens=E_bef_lens*np.exp(-1j*k*r**2/(2*f))
    # Propagate to focus
    E_foc=propagate_Sziklas_Siegman_cylindrical_symmetry(ht,R,E_aft_lens,k,f,M)
    r_foc=ht.points(R_foc)
    E_foc_theory=GaussianBeam(lamb,w_0=w_foc_theor).E(0,r_foc)*(w_coll/w_foc_theor)
    E_foc_theory=E_foc_theory*np.exp(1j*np.angle(E_foc[0]/E_foc_theory[0]))
    assert np.allclose(E_foc,E_foc_theory,atol=0.01)
    
def test_propagate_Sziklas_Siegman():
    ##
    lamb=632e-9
    w_coll=2e-3
    R=w_coll*5
    ftdx=FTD(X=2*R,x_m=0,k_m=0,N=100)
    ftdy=FTD(X=2*R,x_m=0,k_m=0,N=100,axis=-2)
    x=ftdx.x
    y=ftdy.x
    r=(x**2+y**2)**0.5
    k=2*np.pi/lamb
    f=0.3
    w_foc_theor=f*lamb/(np.pi*w_coll)
    R_foc=w_foc_theor*3
    M=R_foc/R
    x0i=abs(x).argmin()
    y0i=abs(x).argmin()
    # Sample beam at lens
    E_bef_lens=GaussianBeam(lamb,w_0=w_coll).E(f,r)
    E_aft_lens=E_bef_lens*np.exp(-1j*k*r**2/(2*f))
    # Propagate to focus
    E_foc=propagate_Sziklas_Siegman([ftdx,ftdy],E_aft_lens,k,f,M)
    r_foc=M*r
    E_foc_theory=GaussianBeam(lamb,w_0=w_foc_theor).E(0,r_foc)*(w_coll/w_foc_theor)
    E_foc_theory=E_foc_theory*np.exp(1j*np.angle(E_foc[y0i][x0i]/E_foc_theory[y0i][x0i]))
    print(abs(E_foc-E_foc_theory).max())
    assert np.allclose(E_foc,E_foc_theory,atol=0.01)
    ##
    # pg.plot(r,abs(E_bef_lens))
    # plot=pg.plot(r_foc,abs(E_foc),pen=pg.mkPen('b',width=2))
    # plot.plot(r_foc,abs(E_foc_theory),pen='r')
    # 
    # plot=pg.plot(r_foc,np.angle(E_foc),pen=pg.mkPen('b',width=2))
    # plot.plot(r_foc,np.angle(E_foc_theory),pen='r')
    ##
if __name__=="__main__":
    test_grating_pair_dispersion()
    test_propagate_Sziklas_Siegman_cylindrical_symmetry()
    test_propagate_Sziklas_Siegman()
