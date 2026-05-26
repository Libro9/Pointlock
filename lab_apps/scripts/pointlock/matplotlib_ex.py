"""
matplotlib extensions - mainly simple helper functions
@author Dane R. Austin
"""
import matplotlib.pyplot as plt
import numpy as np

def set_edge_color(axes,edge,color):
    """Set color of the frame edge, ticks, tick labels, and label of an axis."""
    if edge in ('left','right'):
        axis_str='y'
        axis=axes.yaxis
    elif edge in ('top','bottom'):
        axis_str='x'
        axis=axes.xaxis
    else:
        raise ValueError('Unknown edge '+str(edge))
    #Don't set this because when twinx/y is used, the spine of the topmost axes
    #covers the underneath one unless its visibility is manually set to False 
    #e.g. with ax.spines['left'].set_visible(False)
    #axes.spines[edge].set_color(color)
    axes.tick_params(axis=axis_str,colors=color)
    axis.label.set_color(color)
    
def imshow(x,y,im,**kwargs):
    yb=np.asscalar(y[-1])
    yt=np.asscalar(y[0])
    if not kwargs.has_key('origin'):
        kwargs['origin']=None
    if kwargs['origin'] is None:
        origin=plt.rcParams['image.origin']
    else:
        origin=kwargs['origin']
    if origin=='lower':
        yb,yt=yt,yb
    extent=(np.asscalar(x[0]),np.asscalar(x[-1]),yb,yt)
    plt.imshow(im,extent=extent,**kwargs)
    
def sup_bottom_label(text,fig=None,x=0.5,y=0,**kwargs):
    if fig is None:
        fig=plt.gcf()
    fig.text(x,y,text,va='bottom',ha='center',**kwargs)
    
def sup_left_label(text,fig=None,x=0,y=0.5,**kwargs):
    if fig is None:
        fig=plt.gcf()
    fig.text(x,y,text,va='center',rotation='vertical',**kwargs)
    
def sup_top_label(text,fig=None,x=0.5,y=1,**kwargs):
    if fig is None:
        fig=plt.gcf()
    fig.text(x,y,text,va='top',ha='center',**kwargs)
    
def sup_right_label(text,fig=None,x=1,y=0.5,**kwargs):
    if fig is None:
        fig=plt.gcf()
    fig.text(x,y,text,ha='right',va='center',rotation='vertical',**kwargs)
    
if __name__ == "__main__":
    x=np.arange(10)
    y=np.arange(20)[:,None]
    plt.figure()
    imshow(x,y,x+5*y,origin='lower')
    plt.title('origin=lower')
    plt.figure()
    imshow(x,y,x+5*y)
    plt.title('origin not specified')
    plt.figure()
    imshow(x,y,x+5*y,origin='upper')
    plt.title('origin=upper')
