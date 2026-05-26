import numpy as np

def translation(x,y,z):
    return np.matrix([[1,0,0,x],
                      [0,1,0,y],
                      [0,0,1,z],
                      [0,0,0,1]])

# def row_reflected(m,row):
#     r=m.copy()
#     r[n,:]*=-1
#     return r
#     

    
