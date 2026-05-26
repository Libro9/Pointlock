# import scan_dictionary

import numpy as np
import os
import sys

print(sys.path)

sys.path.insert(-1,'C:\\Users\\ogale\\Documents\\Python\\python_lab\\packages\\liquidHHG')

import utils
import glob
import re
import scipy
import mat4py
import matplotlib

matplotlib.use('Qt5Agg')
import matplotlib.pyplot as plt
from scipy import ndimage
import warnings
import pickle
from collections import OrderedDict
from pathlib import Path
from scipy.signal import savgol_filter
from scipy.optimize import curve_fit
import peakutils as pk
import threading
import multiprocessing
from matplotlib import animation
from PIL import Image
import h5py as h5


from scana import ss_data, scan, harmonic_lineout

### calibration - modified from Hortense's code
position = [30,50,70,90,100]
offset = [-880, -615, -355, -105, 0]

def line(position,a,b):
    return a*position+b

popt,_ = curve_fit(line,position, offset)
print(popt)

def pos_to_offset(position_value, popt = popt, ):
    offset_val = line(position_value, popt[0], popt[1])
    return offset_val

def Andor_eV_axis(pos):
    offset = pos_to_offset(pos)
    wl_axis = ((np.arange(2048)-1281 + offset)*(-0.0702247191011236))+(1240/24.8)
    return 1240/wl_axis


def tifftonp(file = 'Data_temp/VUV_grating.tiff'):
    """ Opening the images to be able to always work with np """
    pic = Image.open(file)
    data = np.asanyarray(pic)
    return data


def get_rotation_paths(folder):
    return glob.glob('{}\\*deg.tif'.format(folder))


def load_data_from_folder(self, folders, stages=None, files_blacklists=None, hold=False, ss_class=ss_data,
                          pathfinder = get_rotation_paths, **kwargs):

    if not hold:  # hold is to allow user to append data from one folder to the data already within the scan instance
        self._ss_data_list = []

    if not isinstance(folders, list):  # make sure that folders is iterable
        folders = [folders]
        if files_blacklists: files_blacklists = [files_blacklists]

    if files_blacklists:
        # make sure that the number of folders to look in is the same as the number of blacklists
        if len(folders) != len(files_blacklists): raise ValueError(
            "The number of folders given should be equal to the number of blacklists.")

        for folder, files_blacklist in zip(folders, files_blacklists):  # iterate over folders, loading ss_data
            paths = utils.get_experimentalControl_paths(folder)
            blacklisted = 0  # number of files alread blacklisted in the loop (used for progress bar)
            for idx, path in enumerate(paths):
                if idx + 1 in files_blacklist:
                    blacklisted += 1
                    continue
                utils.progress(idx - blacklisted, len(paths) - len(files_blacklist),
                               'Loading file {}...'.format(idx + 1))
                self._ss_data_list.append(ss_class(filepath=path, stages=stages, **kwargs))
    else:
        for folder in folders:  # iterate over folders, loading ss_data
            paths = pathfinder(folder)
            for idx, path in enumerate(paths):
                utils.progress(idx, len(paths), 'Loading file {}...'.format(idx + 1))
                self._ss_data_list.append(ss_class(filepath=path, stages=stages, **kwargs))

    self._length = len(self._ss_data_list)


class harmonic_spectrum(ss_data):
    """docstring for harmonic_spectrum"""

    def __init__(self, data=None, index=None, filepath=None, stages=None, filetype='tif_rot'):
        """stages is the name of the stages to be included in the data structure. Typically used to load the scanned stage position in a scan. If data is loaded directly, stages should be a dictionary also containing stage values"""
        super(harmonic_spectrum, self).__init__()
        self._transposed = False
        self._index = None
        self._processed_std = None

        if data is not None:
            self.load_direct(data, index)
            if stages is not None:
                if not isinstance(stages, dict):
                    raise ValueError(
                        "When loading data directly, stages must be a dictionary of stage names and values.")
                self._stagePos = stages
        if filepath is not None: self.load_from_file(filepath, stages=stages, filetype=filetype)
        pass

    def load_direct(self, data, index, stages, transposed = False):
        self._raw = data
        self._processed = self._raw.copy()
        self._bottom_left = (0, 0)  # index of the bottom left corner of the processed image on the raw image
        self._shape = self._processed.shape
        self._index = index
        self._transposed = transposed
        self._stagePos = stages

    def load_from_file(self, filepath, filetype='tif_rot', stages=None):
        # print('loading...')
        if filetype == 'tif_rot':
            raw = tifftonp(filepath)
            # print(mat.keys())
            self._stagePos = {'rot':int(filepath.split('\\')[-1].split('deg')[0])}

            index = 0 # indexing not yet implemented properly

        else: print('Filetype selected was \'{}\', which doesn\'t exist!'.format(filetype))

        self.load_direct(raw, index)

    def reset_to_raw(self):
        self._processed = self._raw.copy()
        self._bottom_left = (0, 0)  # index of the bottom left corner of the processed image on the raw image
        self._shape = self._processed.shape
        self._transposed = False

    def subtract_background(self, background, normalise_to_ROI = None):
        """
        normalise_to_ROI can be used to normalise the background subtraction to an area of the image where there are no harmonics.
        It should be a tuple (a, b, c, d), which are the indices processed[a:b,c:d]
        """
        ratio = 1
        if normalise_to_ROI is not None:
            processed_bgd_lvl = np.sum(self._processed[normalise_to_ROI[0]:normalise_to_ROI[1],normalise_to_ROI[2]:normalise_to_ROI[3]])
            background_bgd_lvl = np.sum(background[normalise_to_ROI[0]:normalise_to_ROI[1],normalise_to_ROI[2]:normalise_to_ROI[3]])
            ratio = processed_bgd_lvl/background_bgd_lvl
            print(ratio)
        self._processed = self._processed - (ratio*background)  # subtract the backgrounds

    def transpose(self):
        self._processed = self._processed.T  # transpose
        self._transposed = ~self._transposed

    def crop_vert(self, limits):
        self._processed = self._processed[limits[0]:limits[1]]
        if self._processed_std is not None:
            self._processed_std = self._processed_std[limits[0]:limits[1]]
        if self._transposed:
            self._bottom_left = (self._bottom_left[0] + limits[0], self._bottom_left[1])
        else:
            self._bottom_left = (self._bottom_left[0], self._bottom_left[1] + limits[0])
        self._shape = self._processed.shape

    def crop_horiz(self, limits):
        self._processed = self._processed[:, limits[0]:limits[1]]
        if self._processed_std is not None:
            self._processed_std = self._processed_std[:, limits[0]:limits[1]]
        if self._transposed:
            self._bottom_left = (self._bottom_left[0] + limits[0], self._bottom_left[1])
        else:
            self._bottom_left = (self._bottom_left[0], self._bottom_left[1] + limits[0])
        self._shape = self._processed.shape

    def plot_raw(self, limits=None, N=5, fig=None, ax=None, log=False, xlabel='Energy (pixels)', ylabel='y'):
        utils.contour_custom(self._raw, fig=fig, ax=ax, Nlevels=N, log=log, xlabel=xlabel, ylabel=ylabel)

    def plot_processed(self, XY=(None, None), limits=None, N=50, fig=None, ax=None, log=False):
        utils.contour_custom(self._processed, XY=XY, fig=fig, ax=ax, Nlevels=N, log=log, xlabel='Energy (pixels)', ylabel='y')

    def get_lineout(self, integration_axis):
        """Returns a harmonic_linenout object, calculated by integrating the processed harmonic spectrum along the given axis."""
        lineout = harmonic_lineout()
        lineout.load_direct(np.mean(self._processed, axis=integration_axis), index=self._index)
        if self._processed_std is not None:
            std2 = np.square(self._processed_std)
            lengths = np.sum(std2>0, axis =integration_axis) # number of standard deviations along the integration axis not equal to 0
            lineout._std = np.sqrt(np.sum(std2, axis =integration_axis))/lengths
        return lineout

    def pixel_to_energy(self):
        pass

    def getEnergyPixels(self):
        if self._transposed:
            return np.arange(self._bottom_left[0], self._bottom_left[0] + self._shape[0])
        else:
            return np.arange(self._bottom_left[1], self._bottom_left[1] + self._shape[1])

    def get_processed(self):
        return self._processed

    def remove_positive_outliers(self, tolerance=4, set_value=0, type='grad'):
        if type == 'grad':
            gradient = np.gradient(self._processed)
            gradient = np.sqrt(gradient[0]**2 + gradient[1]**2)
            print(gradient.shape)
            grad_med = np.median(gradient)
            grad_90p = np.percentile(gradient, 90)
            grad_thresh = grad_med + ((grad_90p - grad_med) * tolerance)
            mask = gradient > grad_thresh
        if type == 'percentile':
            med = np.median(self._processed)
            proc_95p = np.percentile(self._processed, 95)
            thresh = med + ((proc_95p - med) * tolerance)
            mask = self._processed > thresh
        print(self._processed.shape, mask.shape)
        self._processed[mask] = set_value

    def threshold(self, threshold, set_value=0, std_set_value = 0):
        self._processed[self._processed < threshold] = set_value
        if self._processed_std is not None:
            self._processed_std[self._processed < threshold] = std_set_value

    def find_islands(self, harshness=0.3, blur_sigma=3, enlarge_by=1, plot=False, apply_as_mask=True, set_value=0):

        img_temp = self._processed.copy()

        img_temp = ndimage.gaussian_filter(img_temp, blur_sigma)

        ### intial guess of threshold
        q1 = np.percentile(img_temp, 50)
        med = np.median(img_temp)
        mx = np.max(img_temp)
        img_temp = img_temp - med
        thresh = (mx - med) * 0.05
        # thresh = 40
        mask = img_temp > thresh

        # improved estimate
        for i in range(10):
            thresh = harshness * (np.mean(img_temp[mask]) + np.mean(img_temp[~mask]))
            mask = img_temp > thresh

        mask = utils.enlarge_islands(mask, enlarge_by)
        if plot:
            fig, (ax1, ax2, ax3) = plt.subplots(3, 1)
            limits = (np.percentile(self._processed, 5), np.percentile(self._processed, 99.5))
            limits_temp = (np.percentile(img_temp, 5), np.percentile(img_temp, 99.5))
            levels = np.linspace(limits[0], limits[1], 9)
            levels_temp = np.linspace(limits_temp[0], limits_temp[1], 9)
            ax1.contourf(self._processed, levels)
            ax2.contourf(img_temp, levels_temp)
            ax3.imshow(mask)

        if apply_as_mask:
            self.apply_mask(mask, set_value=set_value)
        return mask

    def apply_mask(self, mask, set_value=0, std_set_value=0):
        if self._processed.shape != mask.shape:
            raise ValueError(
                "Mask must have the same shape as the processed image in the ss_data class. Mask shape: {}. Image shape: {}".format(
                    mask.shape, self._processed.shape))
        self._processed[~mask] = set_value
        if self._processed_std is not None: self._processed_std[~mask] = std_set_value


    def get_shape(self):
        return self._processed.shape


class sHHG_scan(scan):
    def __init__(self):
        super().__init__()
        self._lineout_list = None
        self._x_pixels = None
        self._lineouts_array = None
        self._lineouts_std_array = None

    def load_data_from_folder(self, folders, stages=None, files_blacklists=None, hold=False, ss_class=harmonic_spectrum,
                              **kwargs):

        if not hold:  # hold is to allow user to append data from one folder to the data already within the scan instance
            self._ss_data_list = []

        if not isinstance(folders, list):  # make sure that folders is iterable
            folders = [folders]
            if files_blacklists: files_blacklists = [files_blacklists]

        if files_blacklists:
            # make sure that the number of folders to look in is the same as the number of blacklists
            if len(folders) != len(files_blacklists): raise ValueError(
                "The number of folders given should be equal to the number of blacklists.")

            for folder, files_blacklist in zip(folders, files_blacklists):  # iterate over folders, loading ss_data
                paths = get_rotation_paths(folder)
                blacklisted = 0  # number of files alread blacklisted in the loop (used for progress bar)
                for idx, path in enumerate(paths):
                    if idx + 1 in files_blacklist:
                        blacklisted += 1
                        continue
                    utils.progress(idx - blacklisted, len(paths) - len(files_blacklist),
                                   'Loading file {}...'.format(idx + 1))
                    self._ss_data_list.append(ss_class(filepath=path, stages=stages, **kwargs))
        else:
            for folder in folders:  # iterate over folders, loading ss_data
                paths = get_rotation_paths(folder)
                for idx, path in enumerate(paths):
                    utils.progress(idx, len(paths), 'Loading file {}...'.format(idx + 1))
                    self._ss_data_list.append(ss_class(filepath=path, stages=stages, **kwargs))

    def load_data_from_h5s(self, folder, stages=None, hold=False, ss_class=harmonic_spectrum, **kwargs):

        if not hold:  # hold is to allow user to append data from one folder to the data already within the scan instance
            self._ss_data_list = []

        paths = get_rotation_paths(folder)
        for idx, path in enumerate(paths):
            utils.progress(idx, len(paths), 'Loading file {}...'.format(idx + 1))

        fps = glob.glob('{}\\Img*.h5'.format(folder))

        for idx, fp in enumerate(fps):
            with h5.File(fp) as f:

                data_t = np.array(f['Data'][:,:,:]) # load data. crop first, to save memory
                # data_t = data_t[:,:,mask] # cropping with a mask doesn't work until it is a numpy array, so must be done after

                if idx == 0:
                    data = np.zeros((len(fps), *data_t.shape))
                    positions = np.array(f['Settings']['Axes']['Positions'])
                    positions=positions[0][0] # sort out format of the axes positions
                    print('Positions are: {}'.format(positions))

            data[idx] = data_t

        data = data.mean(axis=0)
        print('hmm')
        print(data)
        print(data.shape)


        for idx in range(data.shape[0]):
            hs = ss_class(stages = {stages:positions[idx]})
            hs.load_direct(data[idx], idx) #indexing will not work with hold=True yet
            self._ss_data_list.append(hs) 


    def plot_data(self, fig, ax):
        pass

    def load_background(self, background):
        self._background = background

    # def subtract_background(self, background = None):
    #     if background is not None: self.load_background(background) # if a background is given then first load the background
    #     self._processed = self._processed - self._background

    def calc_linouts(self, integration_axis=0):
        # for idx, ss in enumerate(self._ss_data_list):
        #     self._lineout_list[idx] = ss.getLineout()

        self._lineout_list = list(map(lambda ss: ss.get_lineout(integration_axis=integration_axis), self._ss_data_list))
        self.linouts_to_array()

    def linouts_to_array(self):
        self._length = len(self._ss_data_list)
        print(self._lineout_list[0].get_length(), self._length)
        self._lineouts_array = np.zeros((self._lineout_list[0].get_length(), self._length))
        for idx, lineout in enumerate(self._lineout_list):
            self._lineouts_array[:, idx] = lineout.get_processed()

        if self._lineout_list[0]._std is not None: # get the standard deviations of the lineout array if they exist
            self._lineouts_std_array = np.zeros((self._lineout_list[0].get_length(), self._length))
            for idx, lineout in enumerate(self._lineout_list):
                self._lineouts_std_array[:, idx] = lineout.get_stds()

    def mask_from_one_point(self, x_val = None, index=None, harshness=0.3, blur_sigma=3, enlarge_by=1, plot=False, set_value=0):
        if index is not None: # creates a mask from the point with index==index
            pass
        elif x_val is not None: # creates a mask from the point with x value closest to x_val
            index = self._scan_parameters.get_index_closest_to_value(x_val)
        else:
            warnings.warn('Please provide either x_val or index to mask_from_one_point')

        mask = self._ss_data_list[index].find_islands(harshness=harshness, blur_sigma=blur_sigma, enlarge_by=enlarge_by,
                                                      plot=plot, apply_as_mask=False, set_value=set_value)
        for ss_data in self._ss_data_list:
            ss_data.apply_mask(mask, set_value=set_value)

        return mask

    def get_lineout_array(self):
        if self._lineouts_array is not None:
            return self._lineouts_array
        else:
            warnings.warn('Lineout array has not yet been calculated, returning None from get_lineout_array().')
            return None

    def get_lineout_std_array(self):
        if self._lineouts_std_array is not None:
            return self._lineouts_std_array
        else:
            warnings.warn('Lineout array has not yet been calculated, returning None from get_lineout_array().')
            return None

    def plot_lineouts(self, fig, ax, N=50, log=False, y_axis=None, ylabel = 'Photon energy (pix)'):
        if self._scan_parameters is not None:

            x_axis = np.array(self._scan_parameters.get_values())
            if y_axis is None:
                y_axis = np.array(self._ss_data_list[0].getEnergyPixels())

            XY = np.meshgrid(x_axis, y_axis)
            utils.contour_custom(self._lineouts_array, XY, fig=fig, ax=ax, Nlevels=N, log=log,
                                 xlabel=self._scan_parameters.get_axis_label(), ylabel=ylabel)

        else:
            utils.contour_custom(self._lineouts_array, fig=fig, ax=ax, Nlevels=N, log=log, ylabel='Photon energy (pix)')

    def __getattr__(self, name):
        def method(*args, **kwargs):
            print("tried to handle unknown method " + name)
            if args:
                print("it had arguments: " + str(args))
            if kwargs:
                print("it had keyword arguments: " + str(kwargs))
            try:
                return list(map(lambda ss_data: getattr(ss_data, name)(*args, **kwargs), self._ss_data_list))
            except:
                return list(map(lambda lineout: getattr(lineout, name)(*args, **kwargs), self._lineout_list))

        return method


class sHHG_scan2D(sHHG_scan):
    def __init__(self):
        super().__init__()
        self._stages = None # list of stage names

    def load_data_from_h5s(self, folder, stages=None, hold=False, ss_class=harmonic_spectrum, **kwargs):

        if not hold:  # hold is to allow user to append data from one folder to the data already within the scan instance
            self._ss_data_list = []

        paths = get_rotation_paths(folder)
        for idx, path in enumerate(paths):
            utils.progress(idx, len(paths), 'Loading file {}...'.format(idx + 1))

        fps = glob.glob('{}\\Img*.h5'.format(folder))

        for idx, fp in enumerate(fps):
            with h5.File(fp) as f:

                data_t = np.array(f['Data'][:,:,:]) # load data. crop first, to save memory
                # data_t = data_t[:,:,mask] # cropping with a mask doesn't work until it is a numpy array, so must be done after

                if idx == 0:
                    data = np.zeros((len(fps), *data_t.shape))
                    positions = np.array(f['Settings']['Axes']['Positions'])
                    positions0=positions[0][0] # sort out format of the axes positions
                    positions1=positions[1][0] # sort out format of the axes positions
                    print('Positions are: {} in one axis and {} in the other'.format(positions0, positions1))

            data[idx] = data_t

        # data = data.mean(axis=0)  
        data = np.median(data, axis=0)  

        len0 = len(positions0)
        len1 = len(positions1)

        self._stages = stages

        self._ss_data_list = [[] for dummy in range(len0)]
        for idx in range(data.shape[0]):
            idx0 = idx%len(positions0)
            idx1 = idx//len(positions0)
            hs = ss_class()
            hs.load_direct(data[idx], idx, {stages[0]:positions0[idx0], stages[1]:positions1[idx1]}) #indexing will not work with hold=True yet
            self._ss_data_list[idx0].append(hs) 

    def plot_one_point(self, i0, i1, fig=None, ax=None, **kwargs):
        self._ss_data_list[i0][i1].plot_processed(fig=fig, ax=ax, **kwargs)

    def fix_one_parameter(self, stage, idx):
        if self._stages[0] == stage:
            stage_idx = 0
            reduced_data_list = self._ss_data_list[idx]
        elif self._stages[1] == stage:
            stage_idx = 1
            reduced_data_list = [l[idx] for l in self._ss_data_list]

        else:
            warnings.warn('{} is not one of the listed stages. Stages are: {}'.format(stage, self._stages))

        reduced_scan = sHHG_scan()
        reduced_scan._stages = stage
        reduced_scan.load_data_direct(reduced_data_list)

        return reduced_scan


if __name__ == '__main__':

    folder = 'C:\\Users\\ogale\\Documents\\Python\\SolidHHGArtemis\\data\\2022-01-27\\Rotation_Scan_MgO_30000trans_min22deg'
    paths = get_rotation_paths(folder)
    # print(paths)
    # print([filepath.split('\\')[-1].split('deg')[0] for filepath in paths])

    for path in paths [0:3]:
        print(path)
        hs = harmonic_spectrum(filepath=path)
        fig, ax = plt.subplots()

        hs.plot_processed(fig=fig, ax=ax)
        # print(path.split('\\'))
        ax.set_title(path.split('\\')[-1])
    # plt.show()


    rs = rot_scan() 
    rs.load_data_from_folder(folder, stages='rot')
    print(rs._ss_data_list)
    rs.calc_linouts()
    rs.get_lineout_array()

    fig, ax = plt.subplots()

    rs.get_scan_params('rot', 'deg')
    rs.sort()

    rs.plot_lineouts(fig, ax)
    plt.show()

    # print(glob.glob('C:\\Users\\ogale\\Documents\\Python\\SolidHHGArtemis\\data\\2022-01-27\\*'))

