from __future__ import division
import numpy as np
import matplotlib.pyplot as plt
import math
import random
def align(upper_x, lower_x, upper_y, lower_y, function):
        # Move the x and y coordinates of the reference using a golden section search
        power = np.zeros((2,2))
        Target = False
        offset = [125,125]
        target_x = 0.00000000001
        target_y = 0.00000000001
        # determine initial bounds
        d_x = ((math.sqrt(5)-1)/2)*(upper_x - lower_x)
        d_y = ((math.sqrt(5)-1)/2)*(upper_y - lower_y)
        x1 = lower_x + d_x
        x2 = upper_x - d_x
        y1 = 9
        y1 = lower_y + d_y
        y2 = upper_y - d_y
        while not Target:
            # determine power at each point
            offset = [x1,y1]
            power[0,0] = function(offset) # interface with power meter
            offset = [x1,y2]
            power[0,1] = function(offset)
            offset = [x2,y1]
            power[1,0] = function(offset)
            offset = [x2,y2]
            power[1,1] = function(offset)
            print(power)
            # determine coordinates of highest power and replace bounds accordingly
            if np.unravel_index(np.argmax(power),power.shape)[0] == 0:
                #print('yarp')
                lower_x = x2
                x2 = x1
                d_x = ((math.sqrt(5)-1)/2)*(upper_x-lower_x)
                x1 = lower_x + d_x
            else:
                #print('narp')
                upper_x = x1
                x1 = x2
                d_x = ((math.sqrt(5)-1)/2)*(upper_x-lower_x)
                x2 = upper_x - d_x
            if np.unravel_index(np.argmax(power),power.shape)[1] == 0:
                lower_y = y2
                y2 = y1
                d_y = ((math.sqrt(5)-1)/2)*(upper_y-lower_y)
                y1 = lower_y + d_y
            else:
                upper_y = y1
                y1 = y2
                d_y = ((math.sqrt(5)-1)/2)*(upper_y-lower_y)
                y2 = upper_y - d_y
            if (upper_x-lower_x)<target_x and (upper_y-lower_y)<target_y:
                Target = True
        return [(upper_x+lower_x)/2, (upper_y+lower_y)/2]

def twodgauss(guess):
    #center = [15,3]
    #width = 4.2
    exponent = -(((guess[0] - center[0])**2 + (guess[1] - center[1])**2)/(2*width**2))
    amplitude = 1/(2*np.pi*width**2)
    return amplitude*np.exp(exponent)

if __name__ == '__main__':
    x = np.linspace(0,250)
    y = np.linspace(0,250)
    z = np.zeros((len(x),len(y)))
    
    global center
    global width
    center = [random.randint(0,250),random.randint(0,250)]
    width = random.uniform(1,5)


    for i in range(len(x)):
        for j in range(len(y)):
            z[j][i] = twodgauss([x[i],y[j]])
           
    peak = align(200,50,0,250,twodgauss)
    print(peak)
    print(center)


    XX,YY = np.meshgrid(x,y)

    plt.figure()
    CS = plt.contour(XX, YY, z)
    plt.clabel(CS, inline = 1, fontsize = 10)
    plt.plot(peak[0],peak[1],'k+',markersize = 20)
    plt.show()
