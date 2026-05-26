import numpy as np
import os
import scipy.io
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import scipy
from scipy import signal
from scipy import ndimage
from mpl_toolkits.axes_grid1 import make_axes_locatable
import glob
import sys


def pixel_to_mm(pixel, pos_of_pix_0):
    pix_width_of_MCP = 926 - 49
    mm_width_of_MCP = 40
    return pos_of_pix_0 - ((pixel * mm_width_of_MCP)/pix_width_of_MCP)

def pos_to_wavelength(pos, calib_pos, calib_wavelength, lines_per_mm = 1200, r = 210, order = 1):
    """
    positions in mm
    lines_per_mm is lines/mm
    r is working distance in mm
    order is diffraction order"""

    d = 1/lines_per_mm # spacing in mm
    delta_lambda = (d* (pos - calib_pos)/(r*order)) # difference from calibration wavelength in mm
    wl_out = calib_wavelength + (delta_lambda * 1000000) # convert to nm and add cailb wl
    return wl_out

def pixel_to_wavelength(pixel, calib_pixel, calib_wavelength, grad = 2.0429*0.01):
    return calib_wavelength - (pixel - calib_pixel)*grad

class axis:
    def __init__(self, name, unit, values):
        self._name = name
        self._unit = unit
        self._values = values

    def getValues(self):
        return self._values

    def length(Self):
        return len(self._values)

    def axisLabel(self):
        return '{} ({})'.format(self._name, self._unit)

    def WedgePosToCEP(self):
        wl = 1.75 # wavelength in um
        n_p = 1.4415 # phase velocity FS at 1.75um
        n_g = 1.4643 # group velocity FS at 1.75um
        theta = 4 # wedge angle in degrees
        Ls = self._values*np.sin(theta*np.pi/180) # wedge thicknesses in mm (relative)
        Ls = Ls * 1000 # convert to um
        PLM = Ls*(n_g - n_p) # path length mismatch in um
        CEP = 2*PLM/wl # CEP in 2 pi radians 
        self._values = CEP
        self._name = 'Relative CEP'
        self._unit = 'radians/pi'

    def HWPPosToNormalisedPower(self, calib_points = None, calib_vals = None):
        if calib_points == None: calib_points = np.linspace(88.5,130.5,22)
        if calib_vals == None: calib_vals = np.array([285,295,291,280,275,252,247,235,210,193,170,150,131,115,95,78,61,45,31,21,12,6])
        polynomials = np.polyfit(calib_points, calib_vals, 6)
        fit_func = np.poly1d(polynomials)

cdict =     {'red':       ((0.0,     1.0, 1.0),
                   (0.16667, 0.0, 0.0),
                   (0.33333, 0.5, 0.5),
                   (0.5,     0.0, 0.0),
                   (0.66667, 1.0, 1.0),
                   (1,       1.0, 1.0)),
                  
     'green':     ((0.0,     0.0, 0.0),
                   (0.16667, 0.0, 0.0),
                   (0.33333, 1.0, 1.0), 
                   (0.5,     0.5, 0.5),
                   (0.66667, 1.0, 1.0),
                   (0.83333, 0.0, 0.0),
                   (1.0,     1.0, 1.0)),
         
     'blue':      ((0.0,     1.0, 1.0),
                   (0.33333, 1.0, 1.0),
                   (0.5,     0.0, 0.0),
                   (0.83333, 0.0, 0.0),
                   (1.0,     1.0, 1.0))}

cdict =     {'red':       ((0.0,     0.0, 0.0),
           (0.16667, 0.0, 0.0),
           (0.33333, 0.5, 0.5),
           (0.5,     0.0, 0.0),
           (0.66667, 1.0, 1.0),
           (1,       1.0, 1.0)),
          
'green':     ((0.0,     0.0, 0.0),
           (0.16667, 0.0, 0.0),
           (0.33333, 1.0, 1.0), 
           (0.5,     0.5, 0.5),
           (0.66667, 1.0, 1.0),
           (0.83333, 0.0, 0.0),
           (1.0,     1.0, 1.0)),
 
'blue':      ((0.0,     0.0, 0.0),
           (0.33333, 1.0, 1.0),
           (0.5,     0.0, 0.0),
           (0.83333, 0.0, 0.0),
           (1.0,     1.0, 1.0))}

Alps1 = LinearSegmentedColormap('Alps1', cdict)


def rebin_data():
    pass

def get_experimentalControl_paths(scan_path):
    paths = [*glob.glob('{}/[0-9].mat'.format(scan_path)),\
     *glob.glob('{}/[0-9][0-9].mat'.format(scan_path)),\
      *glob.glob('{}/[0-9][0-9][0-9].mat'.format(scan_path))] #returns the list of matlab files which are numbers in numeric order
    return paths

def remove_outliers(array, tolerance = 1, set_value = 0):
    iqr = np.percentile(array, 75) - np.percentile(array, 25)
    med = np.median(array)
    lower_bound = med - (iqr*tolerance)
    upper_bound = med + (iqr*tolerance)
    array_out = array.copy()
    array_out[array_out < lower_bound] = set_value
    array_out[array_out > upper_bound] = set_value
    return array_out

def find_islands(img, blur_sigma = 7, thresh_pc = 0.05, plot = False):

    img_temp = img.copy()
    img_temp = ndimage.gaussian_filter(img_temp, blur_sigma)
    # q1 = np.percentile(img_temp,50)
    q1 = np.mean(img_temp)
    mx = np.max(img_temp)
    img_temp = img_temp - q1
    thresh = (mx-q1)*thresh_pc
    mask = img_temp > thresh

    if plot: 
        fig, (ax1, ax2, ax3) = plt.subplots(3,1) 
        limits =(np.percentile(img,95), np.percentile(img,99.5))
        limits_temp =(np.percentile(img_temp,95), np.percentile(img_temp,99.5))
        levels = np.linspace(limits[0],limits[1], 9)
        levels_temp = np.linspace(limits_temp[0],limits_temp[1], 9)
        ax1.contourf(img, levels)
        ax2.contourf(img_temp, levels_temp)
        ax3.imshow(mask)
    return mask


def enlarge_islands(mask, amount): # increases the size of islands on an 'island mask'
    mask_out = np.array(mask, dtype = 'i4')
    convolutionMat = np.zeros((2*amount + 1, 2*amount + 1))
    convolutionMat[amount,:] = np.ones(2*amount + 1) 
    convolutionMat[:,amount] = np.ones(2*amount + 1) # is now a matrix with only a cross of 1s
    convolutionMat = np.ones((2*amount + 1, 2*amount + 1))
    mask_out = ndimage.convolve(mask_out, convolutionMat)
    mask_out = mask_out > 0
    return mask_out


def contour_custom(data, XY = (None, None), fig = None, ax = None, Nlevels = 50, log = False, xlabel = '', ylabel = '', cmap = Alps1, cax = None, **cbarkwargs):
    cmap = 'inferno'
    if fig is None:
        fig, ax = plt.subplots(1,1)

    if XY[0] is None:
        if log:
            contourf = ax.contourf(np.log10(data), Nlevels, cmap = cmap)
        else:
            contourf = ax.contourf(data, Nlevels,cmap = cmap)
    else:
        # print(XY)
        X,Y = XY
        # print(X)
        # print(Y)
        if log:
            contourf = ax.contourf(X,Y, np.log10(data), Nlevels, cmap = cmap)
        else:
            contourf = ax.contourf(X,Y, data, Nlevels, cmap = cmap)

    divider = make_axes_locatable(ax) # see https://stackoverflow.com/questions/32462881/add-colorbar-to-existing-axis
    if cax is None:
        cax = divider.append_axes('right', size='5%', pad=0.05)
    cbar = fig.colorbar(contourf, cax=cax, **cbarkwargs)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)

    return fig, ax, cbar


def progress(count: int, total: int, status: str = '') -> None: #progress bar
    """
    Function which prints a progress bar to sys.stdout
    :param count:
    :param total:
    :param status:
    """
    bar_len = 60
    filled_len = int(round(bar_len * count / float(total)))

    percents = round(100.0 * count / float(total), 1)
    bar = '=' * filled_len + '-' * (bar_len - filled_len)
    sys.stdout.write('\r [%s] %s%s ...%s\r' % (bar, percents, '%', status))
    sys.stdout.flush()

def gaus(x,a,x0,sigma,c):
    return a*np.exp(-(x-x0)**2/(2*sigma**2))+c    
    
def energy_from_harmonic_peak_pixels(pixels, energy_spacing):
    """ Function to find the energies of harmonics in a harmonic spectrum using the spacing of successive harmonic peaks using: 

        (pix_n - pix_n-1) / (pix_n+1 - 2*pix_n + pix_n-1 ) = E_n+1/(2 * Delta_E)"""
    energies = np.zeros_like(pixels)

    for i in range(1, len(pixels)-1):
        energies[i+1] = -2*energy_spacing*(pixels[i] - pixels[i-1])/(pixels[i+1] - 2*pixels[i] + pixels[i-1])

    energy_matrix = np.zeros((len(pixels)-2, len(pixels)))

    for i in range(len(pixels) - 2):
        start_energy = energies[i + 2] - ((2 + i)*energy_spacing)
        final_energy = start_energy + ((len(pixels) - 1)*energy_spacing)

        energy_matrix[i] = np.linspace(start_energy,final_energy, len(pixels))

    return energies, energy_matrix

def func_to_method(class_instance, name, q, *args, **kwargs):
    out = getattr(class_instance, name)(*args, **kwargs)
    q.put(class_instance)

def get_value_at(xs, ys, val):
    """
    find the x value y become Y.
    First finds two closest points, (x1,y1) and (x2,y2) and then liearly interpolates between them.
    y must be ascending.
    """
    arg1 = np.argmin(np.abs(ys - val))
    x1 = xs[arg1]
    y1 = ys[arg1]
    if y1 < val:
        arg2 = arg1+1
    else:
        arg2 = arg1-1
    x2 = xs[arg2]
    y2 = ys[arg2]

    out = x1 + ((val-y1)*(x2-x1)/(y2-y1)) # x1 + dx/dy*(Y-y1) 
    return out
