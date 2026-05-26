import matplotlib.pyplot as plt
import numpy as np
from numpy import ma
import math

#permeability of vacuum
u_o = 1.25663706E-6

#current 1
I_1 = -60

#size of measured area in m
size = 0.08
density = 21

#set the limit for restricting too long arrows
lim = 3e-4

wire_pos_x = [0]
wire_pos_y = [0]

array = np.linspace(-size,size,density)

X, Y = np.meshgrid(array, array)
r_1 = ((X)**2 + (Y)**2)**0.5

B_1 = (u_o*I_1)/(2*3.1416*r_1)

B_x_1 = B_1*(Y)/r_1
B_y_1 = B_1*(X)/r_1

U_1 = -B_x_1
V_1 = B_y_1


U = U_1
V = V_1

U = U.tolist()
V = V.tolist()

for i in range(len(U)):
    for j in range(len(U)):
        U[i][j] = U[i][j] + 19.485e-6

for i in range(len(U)):
    for j in range(len(V)):
        if ((U[i][j])**2 + (V[i][j])**2)**0.5 > lim:
            U[i][j] = 0
            V[i][j] = 0

Q = plt.quiver(X, Y, U, V, pivot='tail')
plt.scatter(wire_pos_x, wire_pos_y, color='r', s=50)
plt.axis([-size,size,-size,size+0.01])
plt.xlabel('distance in metres')
plt.ylabel('distance in metres')
qk = plt.quiverkey(Q, 0.8, 0.88, 0.0001, r'0.1mT', labelpos='E',
                   coordinates='figure')
                   
plt.show()
