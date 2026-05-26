import numpy as np
import fourier as ft
import mathx
from mathx.phase import *


k=np.linspace(-20,20,1e3)
gk=np.exp(-0.5*k**2)
fk=2*np.exp(-0.5*(k-1)**2+1.5j)

x=ft.conj_axis(k)
ftd=ft.FTD(x=x,k=k)
g=ftd.inv_trans(gk)
f=ftd.inv_trans(fk)

def test_optimal_linear_phase():
    assert np.allclose(optimal_linear_phase(x,f*g.conj()),[1,1.5])

def test_straight_line_phase_scale():
    fp=apply_straight_line_phase_scale(x,f,g)
    assert (abs(fp-g)**2).sum()<1e-10

def test_unwrap_paint_fill():
    x=np.linspace(-10,10,10)
    y=np.linspace(-10,10,11)[:,None]
    z=np.linspace(-10,10,12)[:,None,None]
    rsqd=x**2+y**2+z**2
    phi_uw=rsqd/30
    phi_w=mathx.wrap_to_pm(phi_uw,np.pi)
    w=np.exp(-rsqd/300)
    phi_p=phi_w.copy()
    unwrap_paint_fill(phi_p,w)
    assert np.allclose(phi_uw,phi_p)

def test_unwrap_axes():
    x=np.linspace(-10,10,10)
    y=np.linspace(-10,10,11)[:,None]
    #z=np.linspace(-10,10,12)[:,None,None]
    z=0
    rsqd=x**2+y**2+z**2
    phi_uw=rsqd/30
    phi_w=mathx.wrap_to_pm(phi_uw,np.pi)
    w=np.exp(-rsqd/300)
    raveled_index=w.argmax()
    phi_p=unwrap_axes(phi_w,raveled_index,[-2,-1])
    assert abs(wrap_to_pm(phi_p-phi_w,np.pi)).max()<1e-6
    index=np.unravel_index(raveled_index,w.shape)
    assert abs(np.diff(phi_p,axis=-2)).max()<np.pi
    assert abs(np.diff(phi_p,axis=-1)).max()<np.pi
    assert np.allclose(phi_uw,phi_p)




