# import scan_dictionary

import numpy as np
import os
import sys

import utils
import glob
import scipy
import matplotlib
matplotlib.use('Qt5Agg')

import matplotlib.pyplot as plt
from scipy import ndimage
import warnings

from scipy.signal import savgol_filter
from scipy.optimize import curve_fit
from PIL import Image
import h5py as h5

from scana import *


class liquid_hhg_scan(scan):
    def __init__(self):
        super().__init__()
        self._lineout_list = None
        self._x_pixels = None
        self._lineouts_array = None
        self._lineouts_std_array = None

    def load_data_from_folder(self, folders, stages=None, files_blacklists=None, hold=False, cropto=None, keep_raw=True, dtype='int32'):
        #cropto allows for cropping of ss data before loading it all, to save memory
        super().load_data_from_folder(folders, stages=stages, files_blacklists=files_blacklists, hold=hold,
                                      ss_class=harmonic_spectrum, cropto=cropto, keep_raw=True, dtype=dtype)

    def load_data_from_paths(self, paths, type='pixelfly_series', hold=False):
        if type == 'pixelfly_series':
            if not hold: self._ss_data_list = [] # hold==True append to the current ss_data_list
            for path in paths:
                ss_data = harmonic_spectrum(filepath=path, filetype='pixelfly static series')
                self._ss_data_list.append(ss_data)

            self._length = len(self._ss_data_list)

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
            warnings.warn('Please provide either x_val or index to mask_from_one_point, not both')

        mask = self._ss_data_list[index].find_islands(harshness=harshness, blur_sigma=blur_sigma, enlarge_by=enlarge_by,
                                                      plot=plot, apply_as_mask=False, set_value=set_value)
        for ss_data in self._ss_data_list:
            ss_data.apply_mask(mask, set_value=set_value)

        return mask

    def mask_from_range(self, x_min = None, x_max=None, index_min=None, index_max=None, harshness=0.3, blur_sigma=3, enlarge_by=1, plot=False, set_value=0):
        if index_min is not None: # creates a mask from the points within range index_min:index_max
            pass
        elif x_min is not None: # creates a mask from the point with x values in range x_min:x_max
            index_min = self._scan_parameters.get_index_closest_to_value(x_min)
            index_max = self._scan_parameters.get_index_closest_to_value(x_max)
            if index_max<index_min:
                index_min, index_max = (index_max, index_min)
        else:
            warnings.warn('Please provide either x_vals or indices to mask_from_range, not both')

        merged_ss_for_mask = merge_harmonic_spectra(self._ss_data_list[index_min:index_max], calc_std=False, index=0)
        mask = merged_ss_for_mask.find_islands(harshness=harshness, blur_sigma=blur_sigma, enlarge_by=enlarge_by,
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

    def plot_lineouts(self, fig, ax, N=50, log=False):
        if self._scan_parameters is not None:

            x_axis = np.array(self._scan_parameters.get_values())
            y_axis = np.array(self._ss_data_list[0].get_energy_pixels())
            # print('x_axis')
            # print(x_axis)
            # print('y_axis')
            # print(y_axis)
            XY = np.meshgrid(x_axis, y_axis)
            # print(XY)
            # print(self._lineouts_array)
            # print(XY[0].shape, XY[1].shape)
            # print(self._lineouts_array.shape)
            utils.contour_custom(self._lineouts_array, XY, fig=fig, ax=ax, Nlevels=N, log=log,
                                 xlabel=self._scan_parameters.get_axis_label(), ylabel='Photon energy (pix)')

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


class IntensityScan(liquid_hhg_scan):
    def __init__(self):
        super().__init__()

    # def load_data_direct(self, data_list):
    #     pass

    def plot_data(self, fig=None, ax=None):
        super().plot_data(fig=fig, ax=ax)

    def HWP_to_normalised_power(self):
        self._scan_parameters.HWP_pos_to_normalised_power()

    def get_scan_params(self, stage='HWP', unit='um',round_to_nearest=None):
        super().get_scan_params(stage=stage, unit=unit, round_to_nearest=round_to_nearest)



class CEPScan(liquid_hhg_scan):
    def __init__(self):
        super().__init__()

    # def load_data_from_folder(self, folder):
    #     pass

    # def load_data_direct(self, data_list):
    #     pass

    def plot_data(self, fig, ax):
        pass

    def Wedge_to_CEP(self):
        self._scan_parameters.wedge_pos_to_CEP()

    def get_scan_params(self, stage='Wedge', unit='um', round_to_nearest=None):
        super().get_scan_params(stage=stage, unit=unit,round_to_nearest=round_to_nearest)


class EllipticityScan(liquid_hhg_scan):
    def __init(self):
        super().__init__()

    def QWP_to_ellipticity(self):
        self._scan_parameters.QWP_pos_to_ellipticity()

    def get_scan_params(self, stage='QWP', unit='deg', round_to_nearest=0.1):
        super().get_scan_params(stage=stage, unit=unit, round_to_nearest=round_to_nearest)

class StaticImageScan(liquid_hhg_scan):
    def __init__(self):
        super().__init__()

    # def load_data_from_folder(self, folder, stages=None, hold=False, files_blacklists=None, cropto=None):
    #     print(folder)
    #     paths = glob.glob('{}/*.mat'.format(folder))
    #     print(paths)

    #     if not hold:
    #         self._ss_data_list = []
    #     blacklisted = 0  # number of files alread blacklisted in the loop (used for progress bar)
    #     for idx, path in enumerate(paths):
    #         if idx + 1 in files_blacklists:
    #             blacklisted += 1
    #             continue
    #         index = path[len(folder) + 1:-37]  # this will need changing depending on file names
    #         utils.progress(idx - blacklisted, len(paths) - len(files_blacklist), 'Loading file {}...'.format(idx + 1))
    #         self._ss_data_list.append(harmonic_spectrum(data=load_image(path), index=index, cropto=croptp))

    #     self._length = len(self._ss_data_list)

    def sort_stage_pos(self, stage):
        positions = [ss_data._index for ss_data in self._ss_data_list]
        print(positions)
        position_groups = {}
        for idx, position in enumerate(positions):
            position_groups.setdefault(str(position), []).append(idx)
        self._uniquePts = position_groups

    def merge_USPs(self, calc_std=False):  # merges harmonic spectra with same stage positions
        print('Warning, overwriting data list!')
        tempBucket = []
        for pos, idxs in sorted(self._uniquePts.items(), key=lambda x: float(x[0])):
            print(pos, idxs)
            spectra_at_same_point = [self._ss_data_list[i] for i in idxs]
            tempBucket.append(merge_harmonic_spectra(spectra_at_same_point, calc_std=calc_std, index=pos))
        self._ss_data_list = tempBucket
        self._length = len(self._ss_data_list)

    def plot_data(self, fig=None, ax=None):
        x_val = []
        y_val = []
        for i in self._lineout_list:
            x_val.append(i._index)
            if not i._gaus_properties:  # check if peaks were found
                y_val.append([])
            else:
                y_val.append([x[1] for x in i._gaus_properties])
        maxpeaks = len(max(y_val, key=len))
        for j in y_val:
            missingno = maxpeaks - len(j)
            for k in range(missingno):
                j.append(0)
        print(len(x_val))
        print(len(y_val))
        invert_y_val = list(zip(*y_val))
        ax.plot(x_val, invert_y_val[0])
        # for l in invert_y_val:
        #     print(len(l))
        #     ax.plot(x_val,l)   


class harmonic_spectrum(ss_data):
    """docstring for harmonic_spectrum"""

    def __init__(self, data=None, index=None, filepath=None, stages=None, filetype='pixelfly .mat mat4py', cropto=None, dtype='int32', keep_raw=True):
        """stages is the name of the stages to be included in the data structure. 
        Typically used to load the scanned stage position in a scan. 
        If data is loaded directly, stages should be a dictionary also containing stage values.
        cropto can be used to crop the images when loading. This can be used to save memory when loading many spectra. syntaxs is ((vert0, vert1),(horiz0,horiz1))"""
        super(harmonic_spectrum, self).__init__()
        self._transposed = False
        self._stagePos = {}  # dictionary to contain all stage positions.
        self._index = None
        self._raw_std = None
        self._processed_std = None
        self._keep_raw = keep_raw # can only keep processed data to save memory

        if data is not None:
            self.load_direct(data, index)
            if stages is not None:
                if not isinstance(stages, dict):
                    raise ValueError(
                        "When loading data directly, stages must be a dictionary of stage names and values.")
                self._stagePos = stages
        if filepath is not None: self.load_from_file(filepath, stages=stages, filetype=filetype, dtype=dtype)

        if (data is not None) or (filepath is not None):
            if cropto is not None: # crop data upon loading
                self.crop_vert(cropto[0])
                self.crop_horiz(cropto[1])
                if keep_raw:
                    self._raw = self._processed.copy()
            if np.max(self._processed)==np.inf: # check that the dtype is appropriate
                warnings.warn('mage contains infinite in its current dtype')

    def load_direct(self, data, index):
        if self._keep_raw:
            self._raw = data
            self._processed = self._raw.copy()
        else:
            self._processed = data
            self._raw = [0]
        self._min_energy_pixel = 0  # lowest energy pixel on the camera, zero indexed, to track cropping
        self._shape = self._processed.shape
        self._index = index
        self._transposed = False

    def load_from_file(self, filepath, filetype='pixelfly .mat mat4py', stages=None, dtype='int32'):
        # print('loading...')
        if filetype == 'pixelfly .mat mat4py':
            mat = mat4py.loadmat(filepath)
            raw = np.array(mat['data']['pixelfly']['avg'], dtype=dtype)
            # print(mat.keys())
            if stages is not None:
                stageposs = mat['data']['stagespos']
                for stage in stages:  # for each of the stages to add to the data structure

                    try:
                        if stage == stageposs['stageInfo']['name']:  # if the stage matches the stage being searched for
                            self._stagePos[stage] = stageposs[
                                'stagePos']  # save the stage position to the class instance

                    except:
                        for stagepos in stageposs:  # check each of the files in the matlab file (stageposs is an array of stage data structures)
                            if stage == stagepos['stageInfo']['name']:  # if the stage matches the stage being searched for
                                self._stagePos[stage] = stagepos[
                                    'stagePos']  # save the stage position to the class instance
            index = int(re.search("(\\d+).mat$", filepath).group(1)) - 1

        elif filetype == 'pixelfly .mat scipy':  # load a pixelfly harmonic spectrum from a matlab file saved by experimentControl
            mat = scipy.io.loadmat(filepath)
            pixelfly = mat['data']['pixelfly']
            raw = np.array(pixelfly[0][0][0][0][0], dtype=int)  # navigate the .mat file to raw data
            if stages is not None:
                raise NotImplementedError("Loading of stage positions for scipy is not yet implemented")
            index = int(re.search("(\\d+).mat$", filepath).group(1)) - 1

        elif filetype == 'pixelfly static series': # image series from pixelfy acquirer (static images)
            # mat = scipy.io.loadmat(filepath)
            # raw = mat['raw']['image'][0,0]
            raw = load_image(filepath, raw=True)
            # raw = np.array(mat['raw']['image'], dtype='int16')
            index = 0

        else: print('Filetype selected was \'{}\', which doesn\'t exist!'.format(filetype))

        self.load_direct(raw, index)

    def reset_to_raw(self):
        if keep_raw:
            self._processed = self._raw.copy()
            self._min_energy_pixel = 0  # lowest energy pixel on the camera, zero indexed, to track cropping
            self._shape = self._processed.shape
            self._transposed = False
        else:
            warnings.warn('no raw data to reset to')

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
        self._shape = self._processed.shape

    def crop_vert(self, limits):
        self._processed = self._processed[limits[0]:limits[1]]
        if self._processed_std is not None:
            self._processed_std = self._processed_std[limits[0]:limits[1]]
        if not self._transposed:
            self._min_energy_pixel = self._min_energy_pixel + limits[0]

        self._shape = self._processed.shape

    def crop_horiz(self, limits):
        self._processed = self._processed[:, limits[0]:limits[1]]
        if self._processed_std is not None:
            self._processed_std = self._processed_std[:, limits[0]:limits[1]]
        if self._transposed:
            self._min_energy_pixel = self._min_energy_pixel + limits[0]
        self._shape = self._processed.shape

    def plot_raw(self, limits=None, N=5, fig=None, ax=None, log=False, xlabel='Energy (pixels)', ylabel='y'):
        if self._keep_raw:
            utils.contour_custom(self._raw, fig=fig, ax=ax, Nlevels=N, log=log, xlabel=xlabel, ylabel=ylabel)
        else:
            warnings.warn('No raw data to plot')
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

    def get_energy_pixels(self):
        if self._transposed:
            return np.arange(self._min_energy_pixel, self._min_energy_pixel + self._shape[1])
        else:
            return np.arange(self._min_energy_pixel, self._min_energy_pixel + self._shape[0])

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

    def threshold(self, threshold, set_value=0, std_set_value = 0, method='absolute'):
        if method=='fractional':
            threshold = threshold*np.max(self._processed)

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


def merge_harmonic_spectra(harmonic_spectra, index=None, calc_std=False):
    """Take a list of two or more harmonic spectrum objects and combine them into one harmonic spectrum object. 
    For attributes which should not be averaged, the first harmonic spectrum in harmonic_spectra's attributes are used."""
    ### load the processed and raw data

    processeds = np.array([spectrum.get_processed() for spectrum in harmonic_spectra])  # list of processed images
    raws = np.array([spectrum.get_raw() for spectrum in harmonic_spectra])  # list of raw images

    ### check that the stage positions are the same for every harmonic spectrum
    stages = harmonic_spectra[0].get_stage_positions().keys()  # all stages recorded in the first file
    for stage in stages:
        stage_positions = [spectrum.get_stage_positions()[stage] for spectrum in harmonic_spectra]
        if ~all(stage_position == stage_positions[0] for stage_position in stage_positions): warnings.warn(
            "Not all stage ({}) positions are the same. Positions are: {}. Using first value.".format(stage,
                                                                                                      stage_positions))

    harmonic_spectrum_out = harmonic_spectrum()  # output harmonic spectrum object

    ### add averages to output
    harmonic_spectrum_out._processed = np.mean(processeds, axis=0)
    if harmonic_spectra[0]._keep_raw:
        harmonic_spectrum_out._raw = np.mean(raws, axis=0)
        harmonic_spectrum_out._keep_raw = True
    else:
        harmonic_spectrum_out.raw = [0]
        harmonic_spectrum_out._keep_raw = False

    if calc_std:
        if len(raws) > 1:
            harmonic_spectrum_out._processed_std = np.std(processeds, axis=0)
            harmonic_spectrum_out._raw_std = np.std(raws, axis=0)
        else:
            harmonic_spectrum_out._processed_std = None
            harmonic_spectrum_out._raw_std = None
            warnings.warn('cannot calculate standard deviation as there is only one spectrum')
    else:
        harmonic_spectrum_out._processed_std = None
        harmonic_spectrum_out._raw_std = None

    harmonic_spectrum_out._stagePos = harmonic_spectra[0]._stagePos

    harmonic_spectrum_out._min_energy_pixel = harmonic_spectra[0]._min_energy_pixel
    harmonic_spectrum_out._transposed = harmonic_spectra[0]._transposed
    harmonic_spectrum_out._shape = harmonic_spectrum_out._processed.shape
    harmonic_spectrum_out._index = index
    # print(harmonic_spectrum_out._processed.shape, harmonic_spectrum_out._processed_std.shape)
    return harmonic_spectrum_out


class liq_scan_parameter_1d:
    def __init__(self, name, unit, values):
        super().__init__(name, unit, values)

   def QWP_pos_to_ellipticity(self):
        print(self._values)
        # self._values = (self._values+10)#*4*np.pi/360) # ellipticity = sin(2 \theta); np.sin input in rad
        # self._values[self._values>180] = self._values[self._values>180] -360
        self._values = np.sin((self._values+10)*4*np.pi/360) # ellipticity = sin(2 \theta); np.sin input in rad
        print(self._values)
        self._name = 'Ellipticity'
        self._unit = ''

    def wedge_pos_to_CEP(self):
        wl = 1.75  # wavelength in um
        n_p = 1.4415  # phase index FS at 1.75um
        n_g = 1.4643  # group index FS at 1.75um
        theta = 3  # wedge angle in degrees
        print(np.sin(theta * np.pi / 180))
        print(self._values)
        Ls = np.around(self._values, decimals=0) * np.sin(theta * np.pi / 180)  # wedge thicknesses in mm (relative)
        # Ls = Ls * 1000 # convert to um
        PLM = Ls * (n_g - n_p)  # path length mismatch in um
        CEP = 2 * PLM / wl  # CEP in 2 pi radians
        self._values = CEP - np.min(CEP)
        self._name = 'Relative CEP'
        self._unit = 'radians/pi'

    def HWP_pos_to_normalised_power(self):
        calibPoints = np.linspace(88.5, 130.5, 22)
        calibVals = np.array(
            [285, 295, 291, 280, 275, 252, 247, 235, 210, 193, 170, 150, 131, 115, 95, 78, 61, 45, 31, 21, 12, 6])
        polynomials = np.polyfit(calibPoints, calibVals, 6)
        fit_func = np.poly1d(polynomials)

        # fig, ax = plt.subplots()
        # ax.plot(calibPoints,calibVals)
        # newx = np.linspace(np.min(calibPoints),np.max(calibPoints),50)
        # ax.plot(newx, fit_func(newx))

        self._values = fit_func(self._values) / 285
        self._name = 'Power'
        self._unit = 'arb. u.'


def load_image(path, raw=True):
    mat_img = scipy.io.loadmat(path)

    if raw:
        np_img = mat_img['raw']['image'][0][0]
    else:
        np_img = mat_img['processed']['image'][0][0]

    if len(np_img.shape) == 4:
        np_img = np.mean(np_img, axis=3)
        np_img = np_img[:, :, 0]
    return np_img


def look_at_scan(name, load_from_raw=False, process=False, save=True, raw_points_to_plot=[],
                 processed_points_to_plot=[], processed_filepath=None, sort=True, savename=None, processing_dict=None):
    if processing_dict == None:
        ### a dictionary of commands for processing, should take the form of the default dictionary below
        process_commands = {'transpose': True, 'crop': True, 'islands': True, 'lineouts': True,
                            'convert stage position': True, 'convert pixels to energy': False}
    elif not isinstance(processing_dict, dict):
        raise ValueError(
            'Expected a dictionary of commands for processing - valid keys are transpose, crop, islands, lineouts, convert stage position, convert pixels to energy')
    else:
        process_commands = processing_dict

    scan_dict = scan_dictionary.scan_dict[name]
    scan_path = scan_dict['data_path']

    if scan_dict['background_path'] is not None:
        background_path = scan_dict['background_path']
        background = load_image(background_path)

    if processed_filepath is None: processed_filepath = os.path.join(scan_dictionary.processed_folder,
                                                                     name + '.obj')  # default path for processed data
    processed_filepath_npy = Path(processed_filepath[:-4] + '.npy')

    ### --------------------- load data from raw files---------------------

    if scan_dict['type'] == 'CEP':
        stage = 'Wedge'
    elif scan_dict['type'] == 'intensity':
        stage = 'HWP'
    elif scan_dict['type'] == 'static':
        stage = None
    else:
        raise AttributeError('type input is wrong, can be either CEP, intensity or static')

    if not load_from_raw:
        try:
            print('... loading file ...')
            with open(processed_filepath,
                      'rb') as filehandler:  # using with ensures that the file is always closed by its __exit__ function.
                scan = pickle.load(filehandler)  # load from pickle file
        except:
            load_from_raw = True
            print(
                'Processed filepath ({}) does not exist or cannot be unpickled... reloading data from raw files.'.format(
                    processed_filepath))

    if load_from_raw:  # reload the data from experimental control files
        if scan_dict['type'] == 'CEP':
            scan = CEPScan()
        elif scan_dict['type'] == 'intensity':
            scan = intensityScan()
        elif scan_dict['type'] == 'static':
            scan = StaticImageScan()
        else:
            raise AttributeError('type input is wrong, can be either CEP, intensity or static')
        print(scan_path)
        scan.load_data_from_folder(scan_path, stages=[stage], files_blacklists=scan_dict['blacklisted_files'])

    ### --------------------- proccessing ---------------------------

    # load_from_raw and process -> process
    # not load_from_raw and process -> reset to raw and process
    # load_from_raw and not process -> warn that processing has not been done and do it anyway
    # not load_from_raw and not process -> do nothing

    if (not (load_from_raw) and process):
        scan.reset_to_raw()

    if process or load_from_raw:
        if not process:
            print('Data has not been previously processed... processing now...')

        if sort:
            scan.get_scan_params(stage)
            scan.sort()
            scan.merge_USPs()  # (Unique Stage Positions)
            scan.sort()

        # background[background>1000] = 0
        # utils.contour_custom(background)
        # utils.contour_custom(background[150:700,800:900])
        # plt.show()
        if scan_dict['background_path'] is not None: scan.subtract_background(
            background, normalise_to_ROI = (150,700,800,900) )  # subtract a background if there is one

        command = process_commands.get('transpose')
        if command: scan.transpose()

        command = process_commands.get('crop')
        if command:
            scan.crop_horiz(scan_dict['harmonic_window'][0])
            scan.crop_vert(scan_dict['harmonic_window'][1])
            scan.remove_positive_outliers(scan_dict['positive_outlier_tolerance'], 0, 'percentile')
            scan.threshold(0)
        # scan.get_scan_params(stage)

        ## island finding
        if scan_dict['type'] == 'CEP':
            scan.find_islands(harshness=scan_dict['find_islands_harshness'])
            if sort: scan.Wedge_to_CEP()
        elif scan_dict['type'] == 'intensity':
            scan.get_scan_params('HWP')
            if sort: scan.HWP_to_normalised_power()
            # scan.mask_from_one_point(index = 0, harshness = scan_dict['find_islands_harshness'])
            pass

        command = process_commands.get('lineouts')
        if command:
            scan.calc_linouts(integration_axis=0)

        scan.normalise_to_mean()
        scan.linouts_to_array()

        # command = process_commands.get('convert pixels to energy')
        # if command: 
        #     raise NotImplementedError('This has not been done yet')
        # command = process_commands.get('smooth lineouts')
        # if command: 
        #     scan.smooth()

        command = process_commands.get('peak find')
        if command is not None:
            if command.get('induvidually',
                           False):  # confusingly, this checks to see if induvidually is true, and returns false if it doesn't exist
                par = command['parameters']
                if len(par) != len(scan._lineout_list):
                    raise ValueError(
                        'needs {0} sets of parameters, {1} provided'.format(len(par), len(scan._lineout_list)))
                for idx, val in enumerate(scan._lineout_list):
                    val.find_peaks(thres=par[idx][0], min_dist=par[idx][1], thres_abs=par[idx][2])
            else:
                scan.find_peaks()

        if command is not None:
            raw = False
            if command.get('refit raw', False):
                raw = True
            if command.get('induvidually', False):
                range_list = command['range list']
                if len(range_list) != len(scan._lineout_list):
                    raise ValueError(
                        'needs {0} lists of ranges, {1} provided'.format(len(range_list), len(scan._lineout_list)))
                for idx, val in enumerate(scan._lineout_list):
                    val.fit_gaussians(range_list=range_list[idx], raw=raw)
            else:
                scan.fit_gaussians(range_list=command['range list'], raw=raw)

        # scan.crop_horiz(scan_dict['harmonic_window'][0])
        # scan.crop_vert(scan_dict['harmonic_window'][1])
        # scan.remove_positive_outliers(6, 0, 'percentile')
        # scan.threshold(0)
        # scan.find_islands(harshness = 0.1)
        # scan.get_scan_params('HWP')
        # scan.HWP_to_normalised_power()

        # print(scan._uniquePts)
        # print(scan.get_stage_positions())

        # scan.calc_linouts(integration_axis = 0)

    ### ---------------- saving ---------------------
    if save:
        print('saving data...')
        np.save(processed_filepath_npy, scan.get_lineout_array())
        with open(processed_filepath,
                  'wb') as filehandler:  # using with ensures that the file is always closed by its __exit__ function.
            pickle.dump(scan, filehandler)

    ### ---------------- plotting ----------------------

    # for i,l in enumerate(scan._lineout_list):
    #     if i%6 == 0:
    #         plt.figure()
    #     ax = plt.subplot(3,2,i%6+1)
    #     plt.plot(l._x_axis,l._processed)
    #     # print(i, l._gaus_properties)
    #     for j,val in enumerate(l._gaus_fit_y): 
    #         plt.plot(l._gaus_fit_x[j],val)
    #     ax.title.set_text(l._index)
    #     # pts = list(map(int,scan._pks[i]))
    #     # x = np.linspace(0,800,len(scan._lineouts[i]))[pts]
    #     # y = scan._lineouts[i][pts]
    #     # if peaks:
    #     #     plt.plot(x,y,'xr',markersize = 15)
    #     # if fwhm:
    #     #     plt.errorbar(np.linspace(0,800,len(scan._lineouts[i]))[list(map(int,scan._pks[i]))],np.array(scan._lineouts[i][list(map(int,scan._pks[i]))])/2, xerr = np.array(scan._fwhm[i])/2, fmt='.')
    #     # if gauss:
    #     #     plt.plot(np.linspace(0,800,len(scan._gauss[i])),scan._gauss[i])
    #     if i%6 == 5:
    #         plt.show() 
    #     elif i == 10:
    #         plt.show()

    fig, ax = plt.subplots()
    # scan.plot_data(fig = fig, ax = ax)#
    # ax.set_xlabel("micrometer reading (10's of um)")
    # ax.set_ylabel("area under first curve")
    # plt.show()
    # scan.plot_processed()
    scan.plot_one_point(0, fig=fig, ax=ax)
    fig, ax = plt.subplots()
    scan.plot_one_point(1, fig=fig, ax=ax)
    fig, ax = plt.subplots()
    # ax = plt.subplot(2,2,1)
    # scan.plot_one_point(2, fig = fig, ax = ax)
    scan.plot_lineouts(fig=fig, ax=ax, log=True)
    fig, ax = plt.subplots()
    scan.plot_lineouts(fig=fig, ax=ax, log=False)
    plt.show()
    # ax = plt.subplot(2,2,3)344
    # scan.plot_one_point(4, fig = fig, ax = ax)
    # ax = plt.subplot(2,2,4)
    # scan.plot_one_point(5, fig = fig, ax = ax)
    # fig, ax = plt.subplots()

    # fig,ax = plt.subplots()
    # scan.plot_one_point(0, fig = fig, ax = ax)
    # fig,ax = plt.subplots()
    # ax.invert_xaxis()
    # scan.plot_lineouts(fig = fig, ax = ax, log = True)
    # fig,ax = plt.subplots()
    # ax.invert_xaxis()
    # scan.plot_lineouts(fig = fig, ax = ax, log = False)
    # plt.show()

    # ax.invert_xaxis()

    # print(scan._lineouts_array)


if __name__ == "__main__":
    # look_at_scan('intensity_120819_MCP2.5', load_from_raw = False, process = True, save = False , sort = True, savename = 'test')
    # look_at_scan('CEP_190819_ipa', load_from_raw = False, process = True, save = False , sort = True)
    # look_at_scan('CEP_221119_ipa_fullscan', load_from_raw=True, process=True, save=False, sort=True)

    look_at_scan('basti_CEP', load_from_raw = True, process = True, save = False , sort = True)

    ### dictionary of parameters for processing
    dct = {'transpose': True, 'crop': True, 'islands': True, 'lineouts': True}  #

    # look_at_scan('Marys_horizontal_scan', load_from_raw = True, process = True, save = False, sort = False, processing_dict = dct)
    # look_at_CEP_scan('CEP_280819_ipa_150mW', load_from_raw = False, reprocess = True, save = False, sort = True, processing_dict = dct)
