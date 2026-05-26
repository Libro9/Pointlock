"""Tried subclassing np.ndarray to have properties of a uniformly spaced vector.
WOrked in principle but extremely complicated i.e.
http://docs.scipy.org/doc/numpy-1.10.1/user/basics.subclassing.html
http://stackoverflow.com/questions/26598109/preserve-custom-attributes-when-pickling-subclass-of-numpy-array
Also arrays stay as USV i.e. if t is USV the cos(t) is, which is not what you
want. So would need logic to decided if the operation breaks the USV rule.
Decided it's more trouble than it's worth.
"""

import numpy as np
from . import reshape_vec

class UniformlySpacedVector(np.ndarray):
    def __new__(cls,**kwargs):
        dim=kwargs.pop('dim',-1)
        if 'vector' in kwargs:
            obj=reshape_vec(kwargs.pop('vector'),dim).view(cls)
        elif 'array' in kwargs:
            obj=array.view(cls)
        else:
            if all(k in kwargs for k in('zero','N','Delta')):
                zero=np.array(kwargs.pop('zero'))
                N=kwargs.pop('N')
                Delta=np.array(kwargs.pop('Delta'))
            elif all(k in kwargs for k in ('zero','last','Delta')):
                zero=np.array(kwargs.pop('zero'))
                last=np.array(kwargs.pop('last'))
                Delta=kwargs.pop('Delta',1)
                N=set(round((last-zero)/Delta).flatten().tolist())
                if len(N)!=1:
                    raise ValueError('N must be same for all sub-vectors')
                N=N.pop()
            elif all(k in kwargs for k in('zero','N','last')):
                zero=np.array(kwargs.pop('zero',0))
                last=np.array(kwargs.pop('last'))
                N=kwargs.pop('N')
                Delta=(last-zero)/(N-1)
            else:
                raise ValueError('Unknown argument combination')
            obj=np.asarray(zero+reshape_vec(np.arange(N),dim)*Delta).view(cls)
        if len(kwargs)>0:
            raise ValueError('Unused arguments '+str(list(kwargs.keys())))
        obj.dim=dim
        return obj
    def __array_finalize__(self,obj):
        if obj is None:
            return
        self.dim = getattr(obj,'dim',-1)   
    def __reduce__(self):
        # Get the parent's __reduce__ tuple
        pickled_state = super(UniformlySpacedVector, self).__reduce__()
        # Create our own tuple to pass to __setstate__
        new_state = pickled_state[2] + (self.dim,)
        # Return a tuple that replaces the parent's __setstate__ tuple with our own
        return (pickled_state[0], pickled_state[1], new_state)

    def __setstate__(self, state):
        self.dim = state[-1]  # Set the info attribute
        # Call the parent's __setstate__ with the other tuple elements.
        super(UniformlySpacedVector, self).__setstate__(state[0:-1])
        
             
    @property
    def zero(self):
        r=np.asarray(self.take([0],self.dim))
        if r.size==1:
            r=np.asscalar(r)
        return r
    @property
    def N(self):
        return self.shape[self.dim]
    @property
    def Delta(self):
        r=np.asarray(self.take([1],self.dim)-self.take([0],self.dim))
        if r.size==1:
            r=np.asscalar(r)
        return r
    def __str__(self):
        return str(self.zero)+'+(0,...,'+str(self.N-1)+')*'+str(self.Delta)+',dim=%d'%self.dim
