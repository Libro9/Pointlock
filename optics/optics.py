from physdata import SI
import math
from math import pi
import numpy as np
from numpy import arcsin,cos,sin,sqrt
import itertools as it
import mathx
import pandas as pd

def optics800nm():
    return (200,300,125,-100,1500,100,175,400,500,-75,450,-50,450,600,-100,-150,773,-700,75,-50,515)

def grating_pair_dispersion(Lamb,lamb,theta_inc,order):
    """Calculate dispersion (phase per unit length) of a grating pair.
    
    Dispersion includes both passes i.e. four grating reflections/transmissions,
    *per unit grating separation* along the normal. To
    convert to per unit grating separation along incident beam, multiply by
    cos(theta_inc). All values in SI units. Taken from Walmsley et al. 2001 [1]_, 
    except for inclusion of factor of m in the additive term inside the
    brackets in the expression for phi_3, which I believe is a typo.
    
    Sign convention: incident and diffracted angles are as normally defined for a
    mirror i.e. for the zeroth order, theta_diff=theta_inc. Increasing m increases
    theta_diff.
        
    Args:
        Lamb: line spacing
        lamb: wavelength
        theta_inc: grating incident angle
        order: diffraction order
        
    Returns:
        tuple of second-order dispersion beta_2, third-order dispersion beta_3, 
        diffracted angle theta_diff, and phase beta.
    
    .. [1] Walmsley, I., Waxer, L. & Dorrer, C., The role of dispersion in ultrafast
        optics, Review of Scientific Instruments, 2001, 72, 1-29
    """
    theta_diff=arcsin(sin(theta_inc)+order*lamb/Lamb)
    beta = 2*pi/lamb*2*cos(theta_inc - theta_diff)/cos(theta_inc)
    beta_2 = -lamb**3*2/(2*pi*SI['c']**2*Lamb**2*cos(theta_diff)**3)
    beta_3 = 2*3*lamb**4/(4*pi**2*SI['c']**3*Lamb**2*cos(theta_diff)**3)*(1+order*lamb*sin(theta_diff)/(Lamb*cos(theta_diff)**2))
    return (beta_2,beta_3,theta_diff,beta)

def focal_len_lens(n,r1,r2,d):
    """Focal length of a lens with lensmaker's equation
    
    Args:
        n: refractive index
        r1: radius of curvature on incident side
        r2: radius of curvature on exit side
        d: minimum thickness between two surfaces
    """
    return 1/((n-1)*(1/r1-1/r2+(n-1)*d/(n*r1*r2)))
    
def propagate_Sziklas_Siegman_cylindrical_symmetry(ht,R,E,k,L,M,axis=None):
    """Paraxial propagate using Sziklas-Siegman transform with cylindrical symmetry.
    
    Sziklas-Siegman transform described in Sziklas & Siegman Appl. Opt.
    14, 1975, p1874. This function largely uses the notation in Hello & Vinet, J.
    Optics (Paris) 27, 1996, p265.

    Args:
        ht (:class:`.QDHT`): Hankel transform object
        R (numeric): aperture radius
        E  (numeric): electric field sampled at Hankel transform radial points
        k  (numeric): wavenumber
        L  (numeric): propagation distance
        M (numeric): aperture magnification factor
        axis (int): radial axis
    
    Returns:
        numeric: propagated electric field
    """
    if axis is None:
        axis=mathx.vector_dim(E)
    r=ht.points(R,axis)
    p=ht.conj_points(R,axis)
    # Eq. (12)       
    z0=L/(M-1)
    # Eq. (13)
    E=np.exp(-1j*k*r**2/(2*z0))*E
    # Propagate a distance L/M
    Et=ht.transform(E,R,axis)
    Et=np.exp(-1j*p**2/(2*k)*L/M)*Et
    E=ht.inv_transform(Et,R,axis)
    # Eq. (16)
    Rp=R*M
    rp=r*M
    # Eq. (15)
    E=np.exp(1j*k*rp**2/(2*(z0+L)))*E/M
    return E

def propagate_Sziklas_Siegman(ftds,E,k,L,M):
    # Eq. (12)
    z0=L/(M-1)
    # Eq. (13)
    rsqd=sum(ftd.x**2 for ftd in ftds)
    E=np.exp(-1j*k*rsqd/(2*z0))*E
    # Transform
    Et=E
    for ftd in ftds:
        Et=ftd.trans(Et)
    # Propagate a distance L/M
    Et*=np.exp(-1j*sum(ftd.k**2 for ftd in ftds)/(2*k)*L/M)
    # Inverse transform
    E=Et
    for ftd in ftds:
        E=ftd.inv_trans(E)
    # Eq. (16)
    rpsqd=rsqd*M**2
    # Eq. (15)
    E*=np.exp(1j*k*rpsqd/(2*(z0+L)))/M
    return E
    
def fresnel_reflection(n1,n2,incidence_angle=0):
    sr = sqrt(n2**2 - (n1*sin(incidence_angle))**2);
    r_s = (n1*cos(incidence_angle) - sr) / (n1*cos(incidence_angle) + sr)
    r_p = (n2**2*cos(incidence_angle) - n1*sr) / (n2**2.*cos(incidence_angle) + n1*sr)
    return r_s,r_p

def compound_forwards(f1,f2,d):
    """
    Get the forward focal length (mm) from a pair of optics.
    
    Args:
        f1: first focussing optic (mm)
        f2: second focussing optic (mm)
        d:  separation of the optics (m)
    """
    ffl = f1*((f2-(d*1e3))/((f1+f2)-(d*1e3)))*1e-3
    return ffl
    
def compound_backwards(f1,f2,d):
    """
    Get the back focal length (mm) from a pair of optics.
    
    Args:
        f1: first focussing optic (mm)
        f2: second focussing optic (mm)
        d:  separation of the optics (m)
    """
    bfl = f2*(((d*1e3)-f1)/((d*1e3)-(f1+f2)))*1e-3  
    return bfl
    
def effective_focus(f1,f2,d):
    """
    Get the effective focal length (mm) from a pair of optics.
    
    Args:
        f1: first focussing optic (mm)
        f2: second focussing optic (mm)
        d:  separation of the optics (m)
    """
    f=f1*f2*1e-3/(f1+f2-(d*1e3))
    return f
    
def lens_spacing(f1,f2,f):
    """
    Get the spacing needed for two optics achieve a given focal length.
    
    Args:
        f1: first focussing optic (mm)
        f2: second focussing optic (mm)
        f:   focal length (mm)
        """
    d = (f1+f2-(f1*f2/f))*1e-3
    return d
    
def get_focal_length(d,w0,lam,msq=1):
    """
    Get the focal length needed in mm from a diameter to a focal spot.
    
    Args:
        d:   initial spot diameter (mm)
        w0:  focal spot diameter (mm)
        lam: wavelenth (nm)
    """
    f = (np.pi * d * w0)/(msq*4*lam*1e-6)
    return f
    
def gaussian_focus(f,d,lam):
    """
    Get the focal spot size in mm from a focussing optic for a given beam.
    
    Args:
        f:   focal length (mm)
        d:   spot diameter (mm)
        lam: wavelenth (nm)
    """
    w0 = (4*lam*f*1e-6)/(np.pi * d)
    return w0
    
def compound_focus(f1,f2,f):
    """
    Get the mirror spacings for a compound lens with given optics.
    returns format (Spacing (m), distance to focus (m))
    
    Args:
        f1: first focussing optic (mm)
        f2: second focussing optic (mm)
        f:  effective focal length (mm)
    """
    d = lens_spacing(f1,f2,f)
    bf = compound_backwards(f1,f2,d)
    return (d,bf)

def get_compound(f,available_space=2.0,optics_list=[]):
    standard_lenses = np.array([-1000,-750,-500,-250,-100,-75,-50,50,75,100,250,500,750,1000,1500]) 
    lenses = standard_lenses if len(optics_list)==0 else optics_list
    a=it.permutations(lenses,2)
    c=np.array(list(a))
    a=it.permutations(lenses,2)
    
    b       = np.array([compound_focus(i[0],i[1],f) for i in a])
    bpos    = b.prod(axis=1)
    bsize   = b.sum(axis=1) 
    filters = (bpos>0) * (bsize>0) * (bsize<available_space)
    configs = pd.DataFrame(np.hstack((c[filters],b[filters])))
    configs.columns = ["Lens 1","Lens 2","Spacing (m)","Back Focal Length(m)"]
    return configs

def get_fibre_compound(d,fib_rad=0.450,lam=1800,msq=1.0,available_space=2,tube_length=0.50,optics_list=[]):
    f = get_focal_length(d,fib_rad*0.64,lam,msq)
    print("EFL Needed is {}".format(f))
    t = get_compound(f,available_space,optics_list)
    t=t[t["Back Focal Length(m)"]>(tube_length+0.1)]
    return t
