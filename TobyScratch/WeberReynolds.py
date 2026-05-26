import numpy as np
import matplotlib.pyplot as plt

# physical properties stored in a dict
water = {'Density':1000,'viscosity':0.001,'Surface Tension':0.07275} # in kg/m^3, Pa*s and N/m
isopro = {'Density':786,'viscosity':2.37e-3,'Surface Tension':2.17e-2} # in kg/m^3, Pa*s and N/m
limonene = {'Density':841,'viscosity':9.23e-3,'Surface Tension':2.59e-2} # in kg/m^3, Pa*s and N/m


#dict of Gediminas's nozzle sizes
v2 = {'l':1.7e-4,'w':2e-5}
v3 = {'l':1.32e-4,'w':3e-5}
v4 = {'l':1.6e-4,'w':3e-5}
v5 = {'l':1.68e-4,'w':2.5e-5}
v6 = {'l':1.7e-4,'w':2e-5}
v7 = {'l':1.68e-4,'w':2.5e-5}
v8 = {'l':1.39e-4,'w':2e-5}
v9 = {'l':1.52e-4,'w':2.5e-5}
v10 = {'l':1.34e-4,'w':2.5e-5}
v11 = {'l':1.42e-4,'w':1.5e-5}
v12 = {'l':1.4e-4,'w':1.5e-5}
v13 = {'l':1.57e-4,'w':1.5e-5}
IPA = {'l':2.6e-4,'w':3e-5}
Nozzles = [v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13]
Names = ['v2','v3','v4','v5','v6','v7','v8','v9','v10','v11','v12','v13']

def generateconstants(sub,leng,wid,flow):# in m, m, and ml/min
    #Calculate velocity from the length, width and flowrate
    vel = (flow*1e-6)/(leng*wid*60) 

    #Calculate the Reynolds number as length*velocity*density/dynamic viscosity
    Re = (leng*vel*sub['Density'])/sub['viscosity']

    #Calculate the Weber number as density*velosity^2*length/surface tension
    We = (sub['Density']*(vel**2)*leng)/sub['Surface Tension']

    #return the dimensionless constants
    return(Re,We,vel)

def generateconstants2(sub,radius,flow):
    vel = (flow*1e-6)/(np.pi*radius**2*60)

    Re = (radius*)

if __name__=="__main__":
    #Reynoldsw = []
    #Webersw = []
    #for Nozzle in Nozzles:
    #    constantsw = generateconstants(water,Nozzle['l'],Nozzle['w'],5)
    #    Reynoldsw.append(constantsw[0])
    #    Webersw.append(constantsw[1])

    #Plot reynolds vs weber
   # plt.xkcd()
    #plt.plot(Webersw,Reynoldsw,'*')
    #plt.xlabel('Weber number')
    #plt.ylabel('Reynolds number')
    #i=0
    #for Nozzle in Nozzles:
    #    plt.annotate(Names[i],[Webersw[i],Reynoldsw[i]],[Webersw[i]+20,Reynoldsw[i]-70])
    #    i+=1
    #plt.show()

    a,b,c = generateconstants(isopro,IPA['l'],IPA['w'],10)
    print(a,b,c) 
