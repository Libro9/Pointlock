import matplotlib.pyplot as plt
import numpy as np

def magfield(I,r):
	return (1.257e-6*I)/(2*np.pi*r)

x = np.linspace(-10,10)
y = np.linspace(-10,10)

r = np.sqrt(x**2 + y**2)
b = magfield(60,r)

bx = 

#XX,YY = np.meshgrid(x,y)
