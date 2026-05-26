"""Calculate properties of prism pairs i.e. for pulse compression

Prisms are assumed to be identical and with antiparallel apexes (i.e. perfectly
aligned).

Common definitions:
    * beta: angle w.r.t. 2nd face normal of line connecting apexes
    * w_1: incident beam width
    * w_i: beam width inside prism
    * w_2: refracted beam width
    * p_1: projected beam width on first face
    * p_2: projected beam width on second face
"""
import math
import numpy as np
from . import prism
from physdata import SI
from scipy.misc import derivative

def cosine(n,theta_1,alpha,beta):
    """Plane wave delay per unit length between prism apexes.
    
    Returns cos(theta_2-beta), the optical path distance per unit apex separation.
    """
    theta_2=prism.refract(n,theta_1,alpha)
    return np.cos(theta_2-beta)

def phase(n,theta_1,alpha,beta,lamb=None,omega=None):
    """Phase retardation of prism pair
    
    Args:
        n (float or function of lamb)
        lamb or omega: can specify either
    
    Returns:
        phase retardation per unit length apex separation
    """
    if lamb is None:
        lamb=2*math.pi*SI['c']/omega
    if callable(n):
        n=n(lamb)
    k=2*math.pi/lamb
    return cosine(n,theta_1,alpha,beta)*k
    
def angle(n,theta_1,alpha,l,w_1,return_all=False):
    """Calculate required prism pair angle for given beam width.
    
    Returns beta & theta_2. If return_all is true, also includes thetap_1,
        thetap_2,w_i,p_2,gamma
    """ 
    thetap_1,thetap_2,theta_2=prism.refract(n,theta_1,alpha,True)
    w_i=w_1*np.cos(thetap_1)/np.cos(theta_1) # internal beam width
    p_2=w_i/np.cos(thetap_2) # width projected on 2nd face
    gamma=np.arcsin(p_2*np.cos(theta_2)/l) # angle between line joining apexes and ray from first apex
    beta=theta_2+gamma
    
    ret=beta,theta_2
    if return_all:
        ret+=thetap_1,thetap_2,w_i,p_2,gamma
    return ret

def dispersion(nlamb,theta_1,alpha,beta,lamb_0,order=2):
    omega_0=2*math.pi*SI['c']/lamb_0
    return derivative(lambda omega:phase(nlamb,theta_1,alpha,beta,omega=omega),omega_0,omega_0/100.,order,order=2*order+1)
    
if __name__=="__main__":
    from optics import refractive_index_fun
    nlamb=refractive_index_fun(book='SiO2')
    #theta_1=math.radians(48.5)
    alpha=math.radians(69.1)
    l=1
    w_1=2e-3
    lamb_0=600e-9
    lamb_x=500e-9
    n_0=nlamb(lamb_0)
    theta_1=np.arcsin(np.sin(alpha/2)*n_0)
    beta,theta_2x,_,_,w_i,p_2,gamma_x=angle(nlamb(lamb_x),theta_1,alpha,l,w_1,True)
    theta_20=prism_refract(n_0,theta_1,alpha)
    disp_2=dispersion(nlamb,theta_1,alpha,beta,lamb_0) 
    disp_3=dispersion(nlamb,theta_1,alpha,beta,lamb_0,3) 
    print(disp_2*l*1e30,math.degrees(beta),math.degrees(theta_20),math.degrees(theta_2x),disp_3*l*1e45)
    
    lamb=np.linspace(700,900)*1e-9
    omega=2*math.pi*SI['c']/lamb
    import pyqtgraph_extended as pg
    pg.close_all()
    pg.plot(lamb*1e9,np.degrees(prism_refract(nlamb(lamb),theta_1,alpha)),labels={'left':'theta_2','bottom':'lambda (nm)'})
    pg.plot(omega/1e15,cosine(nlamb(lamb),theta_1,alpha,beta),labels={'left':'cos','bottom':'omega (rad/fs)'})
    pg.plot(omega/1e15,phase(nlamb,theta_1,alpha,beta,lamb)-omega/SI['c'],labels={'left':'phase','bottom':'omega (rad/fs)'})
