import os,pickle
import numpy as np
import fourier as ft
import mathx
from math import pi
from mathx import uniformly_spaced_vector as usv
from physdata import c2pi_nmpfs,SI
from optics import Gaussian_pulse_IFWHM_on_T0
from .constants import *

def make_test_pulse(omega_0=1,w_mm=0.15,pft=0,phi_2=0,phi_3=0):
    omega=omega_0+np.linspace(-0.5,0.5,100)
    y_mm=np.linspace(-0.2,0.2,50)[:,None]
    Efy=np.exp(-0.5*((omega-omega_0-y_mm*0)/0.2)**2-(y_mm/w_mm)**2+1j*omega*y_mm*pft+0.5j*phi_2*(omega-omega_0)**2+1j/6*phi_3*(omega-omega_0)**3)
    return omega,y_mm,Efy

def make_test_pulse_funky(omega_0_1=1, w_mm=0.15, pft=0, phi=[0,0]):
    omega=omega_0+np.linspace(-0.5,0.5,100)
    y_mm=np.linspace(-0.2,0.2,50)[:,None]
    Efy=np.exp(-0.5*((omega-omega_0-y_mm*0)/0.2)**2-(y_mm/w_mm)**2+1j*omega*y_mm*pft+0.5j*phi_2*(omega-omega_0)**2+1j/6*phi_3*(omega-omega_0)**3)
    return omega,y_mm,Efy
    
