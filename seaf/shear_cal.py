import logging
import numpy as np

logger=logging.getLogger(__name__)

class ShearCalFit:
    def __init__(self,lamb_0=800,a=1,x_0=0):
        # Force to be floats - numpy.float64 causes errors in pyyaml export
        self.lamb_0=float(lamb_0)
        a=float(a)
        if a<=0:
            logger.warning('shear fit quadratic coefficient <=0, setting to 0')
            a=0.0
        self.a=a
        self.x_0=float(x_0)
    
    def eval(self,x):
        return self.lamb_0-self.a*(x-self.x_0)**2
        
    def kwargs(self):
        return dict(lamb_0=self.lamb_0,a=self.a,x_0=self.x_0)
        
    def get_plot_data(self):
        if self.a==0:
            rng=1
        else:
            rng=(self.lamb_0*0.05/self.a)**0.5
        x=self.x_0+np.linspace(-1,1)*rng
        y=self.eval(x)
        return x,y
        
    def inverse(self,lamb):
        if lamb>self.lamb_0:
            raise ValueError('lamb (%.1f) > lamb_0 (%.1f)'%(lamb,self.lamb_0))
        return self.x_0+((self.lamb_0-lamb)/self.a)**0.5
        
    @classmethod
    def fit(cls,x,lamb):
        p=np.polyfit(x,lamb,2)
        a=-p[0]
        x_0=-p[1]/(2*p[0])
        lamb_0=np.polyval(p,x_0)
        return cls(lamb_0,a,x_0)
    
        

        
    
