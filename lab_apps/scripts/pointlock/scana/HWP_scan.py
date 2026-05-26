import scana
import scan_dictionary
import utils

import numpy as np
import matplotlib.pyplot as plt
import os
import glob
import scipy

from sys import getsizeof
import sys
import matplotlib
matplotlib.use('TKAgg')

def get_size(obj, seen=None):
    """Recursively finds size of objects"""
    size = sys.getsizeof(obj)
    if seen is None:
        seen = set()
    obj_id = id(obj)
    if obj_id in seen:
        return 0
    # Important mark as seen *before* entering recursion to gracefully handle
    # self-referential objects
    seen.add(obj_id)
    if isinstance(obj, dict):
        size += sum([get_size(v, seen) for v in obj.values()])
        size += sum([get_size(k, seen) for k in obj.keys()])
    elif hasattr(obj, '__dict__'):
        size += get_size(obj.__dict__, seen)
    elif hasattr(obj, '__iter__') and not isinstance(obj, (str, bytes, bytearray)):
        size += sum([get_size(i, seen) for i in obj])
    return size


# name = 'intensity_120819_MCP2.5'
name = 'intensity_290719_MCP3pt5'
# name = 'intensity_290719_MCP5'

scan_dict = scan_dictionary.scan_dict[name]
sort = True

scan_path = scan_dict['data_path']
background_path = scan_dict['background_path']

background = scana.load_image(background_path)
stage = 'HWP'

scan = scana.IntensityScan()

cropto = (scan_dict['harmonic_window'][0],scan_dict['harmonic_window'][1])
print(cropto)
scan.load_data_from_folder(scan_path, stages=[stage], cropto=cropto, files_blacklists=scan_dict['blacklisted_files'], keep_raw=False, dtype='float32')#[x for x in range(167) if x not in [5,15,25,35,66,76,86,96]]
# scan.load_data_from_folder(scan_path, stages=[stage], cropto=cropto, files_blacklists=[x for x in range(81) if x not in range(1,81,5)], keep_raw=False, dtype='float32')
# scan.load_data_from_folder(scan_path, stages=[stage], cropto=cropto, files_blacklists=[[x for x in range(66) if x not in [20,25]],[*range(282)]], keep_raw=False, dtype='float32')

for idx in range(len(scan._ss_data_list)):
	scan._ss_data_list[idx]._raw = [0]

scan.subtract_background(background[scan_dict['harmonic_window'][0][0]:scan_dict['harmonic_window'][0][1]][:,scan_dict['harmonic_window'][1][0]:scan_dict['harmonic_window'][1][1]])
print(getsizeof(scan._ss_data_list[0]._raw))
print(get_size(scan._ss_data_list[0]))
print(getsizeof(scan._ss_data_list[0]._processed))
print(getsizeof(scan._ss_data_list[0]._processed)+getsizeof(scan._ss_data_list[0]._raw))

print(scan._ss_data_list[0]._processed.shape)
if sort:
    scan.get_scan_params(stage)
    scan.sort()
    scan.merge_USPs()  # (Unique Stage Positions)
    scan.HWP_to_normalised_power()
    scan.sort()

# image processing of MCP images
scan.transpose()
# scan.remove_positive_outliers(scan_dict['positive_outlier_tolerance'], 0, 'percentile')
scan.find_islands(harshness=0.1)


scan.threshold(0)
# mask = scan.mask_from_one_point(x_val = scan_dict['mask_x'], harshness = scan_dict['find_islands_harshness'], enlarge_by = scan_dict['enlarge_by'], blur_sigma=5, plot=True)

# mask = scan.mask_from_range(x_min=0.7, x_max=1, harshness = scan_dict['find_islands_harshness'], enlarge_by = scan_dict['enlarge_by'], blur_sigma=5, plot=True)
# mask = scan.mask_from_range(x_min=0.7, x_max=1, harshness = 0.2, enlarge_by = 10, blur_sigma=5, plot=True)
mask = None

# calculate lineouts
scan.calc_linouts()


if sort:
	sorted_string = '_sorted'
else: 
	sorted_string = '_unsorted'

processed_filepath_np = os.path.join(scan_dictionary.processed_folder, name+sorted_string+'.npz')

if sort:
	xvals = scan._scan_parameters._values
	lineout_std = scan.get_lineout_std_array()
else:
	xvals = None
	lineout_std = None

# np.savez(processed_filepath_np, lineout = scan.get_lineout_array(), lineout_std = lineout_std, xvals = xvals, mask = mask)


scan.plot_one_point(0)
# scan.plot_one_point(5)
# scan.plot_one_point(10)
# scan.plot_one_point(20)

fig, ax = plt.subplots()
scan.plot_lineouts(fig=fig, ax=ax, log=False)

print('length')
print(scan._lineout_list)

np.save('HWP_scan_5cm_150721.npy', scan.get_lineout_array())
np.savez('HWP_scan_5cm_150721.npz', lineout = scan.get_lineout_array(), lineout_std = lineout_std, xvals = xvals, mask = mask)

# # scan.plot_data(fig=fig, ax=ax)

print('shapes')
print(scan._ss_data_list[0]._processed.shape,scan._ss_data_list[0]._shape)


# harmonic_integrals = scan.integrate_bands([97, 170, 236, 294, 345, 398, 443, 481, 514, 552, 590, 623])
# np.save('HWP_scan_harmonic_integrals', harmonic_integrals)


# 	# scan._scan_parameters = scana.scan_parameter_1d('Power after iris', 'mW', np.array(range(110,310,10))[:N])
# 	scan._scan_parameters = scana.scan_parameter_1d('Peak intensity', '$\times 10^{18}$ W/cm^2', np.array(peak_intensities)[:N])
# 	fig, ax = plt.subplots()
# 	scan.plot_lineouts(fig=fig, ax=ax, log=True)
# 	# ax.set_xlabel('File number')
# 	# scan.plot_data(fig=fig, ax=ax)
# 	# scan.movietime('iris_scan')
# else:
# 	harmonic_integrals = np.load('iris_scan_harmonic_integrals.npy')



plt.show()
