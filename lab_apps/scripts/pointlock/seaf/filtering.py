import logging
from collections import OrderedDict
from functools import reduce
import numpy as np
import fourier as ft
import mathx
from mathx import uniformly_spaced_vector as usv
from .constants import *

logger=logging.getLogger(__name__)

trace_categ_to_keys=OrderedDict([('individual',(('A',),('B','calib'),('B','shear'))),('calib',(('AB','calib'),)),('shear',(('AB','shear'),))])
trace_key_to_categ={}
for trace_categ,keys in trace_categ_to_keys.items():
    for key in keys:
        trace_key_to_categ[key]=trace_categ
trace_categs=list(trace_categ_to_keys.keys())
trace_plot_key_to_categ={('A',):'individual',('AB','calib'):'calib',('AB','shear'):'shear'}
trace_categ_to_plot_key={}
for key,trace_categ in trace_plot_key_to_categ.items():
    trace_categ_to_plot_key[trace_categ]=key
    
class Rect:
    """
    Attributes:
        cen (2-ndarray): centre (x,y)
        size (2-ndarray): (width,height)
    """
    def __init__(self,cen=(0,0),size=(1,1)):
        self.cen=np.asarray(cen)
        self.size=np.asarray(size)
        
    def set_ll_size(self,ll,size):
        """Set lower left and size.
        Args:
            ll (2-sequence): (x,y) of lower left corner
            size (2-sequence): (width,height)
        """
        ll=np.asarray(ll)
        size=np.asarray(size)
        self.cen=ll+size/2
        self.size=size
        
    @property
    def ll(self):
        return self.cen-self.size/2
    
    @property
    def ur(self):
        return self.cen+self.size/2
    
    def kwargs(self):
        return dict(cen=self.cen.tolist(),size=self.size.tolist())
        
    def inside(self,*xs):
        return reduce(np.logical_and,(abs(x-cen)/size<0.5 for x,cen,size in zip(xs,self.cen,self.size)))
        
    def usv_slice(self,axis,x):
        start=int(np.clip(np.floor(usv.get_frac_ind(x,self.ll[axis])),0,len(x)))
        end=int(np.clip(np.ceil(usv.get_frac_ind(x,self.ur[axis]))+1,0,len(x)))
        return slice(start,end)

class Filterer:
    def __init__(self,input,rects=None,finalize=True):
        self.input=input
        if rects is None:
            rects={}
        self.rects={trace_categ:Rect(**rects.pop(trace_categ,{})) for trace_categ in trace_categs}
        self.transformed={}
        self.cropped={}
        self.filtered={}
        if finalize:
            self.process_input_axes()
   
    def get_config(self):
        return dict(rects={trace_categ:rect.kwargs() for trace_categ,rect in self.rects.items()})
    
    def process_input_axes(self):
        logger.debug('process_input_axes')
        # Update axes
        self.xi=self.input.x_trace
        self.yi=self.input.y_trace
        self.kxi=ft.conj_axis(self.xi,axis=-1)
        self.kyi=ft.conj_axis(self.yi,axis=-2)
        # Transform all
        for key in trace_keys:
            self.transform(key)        
        self.process_filtered_axes()
        
    def process_input(self,key):
        self.transform(key)
        self.filter(key)
    
    def transform(self,key):
        if key in self.input.traces:
            self.transformed[key]=ft.trans_ND((self.xi,self.yi),(-1,-1),self.input.traces[key],(self.kxi,self.kyi),(-1,-2))
        else:
            self.transformed.pop(key,None)
                
    def process_filtered_axes(self):
        logger.debug('process_filtered_axes')
        ref_categ='shear'
        self.slices={trace_categ:[[]]*2 for trace_categ in trace_categs}
        for axis,ki in enumerate((self.kxi,self.kyi)):
            ref_slice=self.rects[ref_categ].usv_slice(axis,ki)
            self.slices[ref_categ][1-axis]=ref_slice
            before=round((ref_slice.stop-ref_slice.start)/2)
            after=ref_slice.stop-ref_slice.start-before
            for trace_categ in set(trace_categs).difference(('shear',)):
                rect=self.rects[trace_categ]
                center=int(np.clip(np.round(usv.get_frac_ind(ki,rect.cen[axis])),before,len(ki)-after))
                start=center-before
                stop=center+after
                self.slices[trace_categ][1-axis]=slice(start,stop)                
        self.kxs={}
        self.kys={}
        for trace_categ,slices in self.slices.items():
            self.kys[trace_categ]=self.kyi[slices[0]]
            self.kxs[trace_categ]=self.kxi[slices[1]]
        self.x=ft.conj_axis(self.kxs[trace_categ],self.xi[0],'start')
        self.y=ft.conj_axis(self.kys[trace_categ],self.yi[0],'start')
        for key in trace_keys:#self.transformed.keys():
            self.filter(key,internal=True)
        
    def filter(self,key,internal=False):
        if key in self.transformed:
            trace_categ=trace_key_to_categ[key]
            transformed=self.transformed[key]
            kx=self.kxs[trace_categ]
            ky=self.kys[trace_categ]
            # Crop
            cropped=transformed[[...,]+self.slices[trace_categ]]
            # Filter
            filtered_trans=cropped*self.rects[trace_categ].inside(kx,ky)
            if key==('AB','calib'):
                self.ky_centroid_calib=mathx.moment(ky.squeeze(),(abs(filtered_trans)**2).sum(-1),1)
                logger.debug('ky_centroid_calib=%s',self.ky_centroid_calib)
            # Inverse transform
            filtered=ft.trans_ND((kx,ky),(1,1),filtered_trans,(self.x,self.y),(-1,-2))
            if key in trace_mode_to_keys['individuals']:
                filtered=filtered.real
            # Done
            self.cropped[key]=cropped
            self.filtered[key]=filtered
        else:
            self.cropped.pop(key,None)
            self.filtered.pop(key,None)
