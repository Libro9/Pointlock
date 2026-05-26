import scana
import scan_dictionary
import utils

import numpy as np
import matplotlib.pyplot as plt
import os
import glob
import scipy

# name = '271119_ellipticity_scan'
name = '181219_ellipticity_scan'

scan_dict = scan_dictionary.scan_dict[name]
sort = True

# scan_path = os.path.join(scan_dictionary.vuv, '20191127','20191127_142802_QWP_scan_ArPressure_1200_mbar_jet_pressure_3pr5_bar_mcp_5cm')
# background_path = os.path.join(scan_dictionary.vuv, '20191127', 'bgrnd_series_of_3_qwp_scan_10s_3frames.mat')
# background_path = os.path.join(scan_dictionary.vuv, '20191127', 'bgrnd_series_of_3_qwp_scan_10s_after_scan_3frames')

scan_path = scan_dict['data_path']
background_path = scan_dict['background_path']

background = scana.load_image(background_path)
stage = 'QWP'

scan = scana.EllipticityScan()
scan.load_data_from_folder(scan_path, stages=[stage], files_blacklists=[x for x in range(276) if x not in [20,25,30,35,80,85,90,95,140,145,150,155,200,205,210,215]])#[x for x in range(167) if x not in [5,15,25,35,66,76,86,96]]
#scan_dict['blacklisted_files'][x for x in range(276) if x not in [15,25,35,75,85,95]]
# scan.load_data_from_folder(scan_path, stages=[stage], files_blacklists=[x for x in range(167) if x not in [*range(122)]])#[x for x in range(167) if x not in [5,15,25,35,66,76,86,96]]
#*range(0,166,6),*range(1,166,6),*range(2,166,6),*range(3,166,6),*range(4,166,6),*range(5,166,12),*range(11,166,24)]
# *range(0,166,6),*range(1,166,6),*range(2,166,6),*range(3,166,6),*range(4,166,6),*range(100,166)]
# background subtraction
scan.subtract_background(background)

if sort:
    scan.get_scan_params(stage)
    scan.sort()
    scan.merge_USPs()  # (Unique Stage Positions)
    scan.QWP_to_ellipticity()
    scan.sort()
    # scan.get_scan_params(stage)

# image processing of MCP images
scan.transpose()
scan.crop_horiz(scan_dict['harmonic_window'][0])
scan.crop_vert(scan_dict['harmonic_window'][1])
# scan.crop_horiz((0, 900))
# scan.crop_vert((450, 710))
scan.remove_positive_outliers(scan_dict['positive_outlier_tolerance'], 0, 'percentile')
# scan.find_islands(harshness=0.6)

# if sort:
# 	mask = scan.mask_from_one_point(x_val = 0.15, harshness = scan_dict['find_islands_harshness'], enlarge_by = 5, blur_sigma=5, plot=True)
# else:
# 	mask_path = os.path.join(scan_dictionary.processed_folder, name+'_sorted.npz')
# 	mask = np.load(mask_path)['mask']
# 	scan.apply_mask(mask, set_value=0)
# scan.mask_from_one_point(index = 85, harshness = scan_dict['find_islands_harshness'], enlarge_by = 5, plot=True)
scan.threshold(0)

# if sort: scan.QWP_to_ellipticity()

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
scan.plot_one_point(1)
scan.plot_one_point(2)
scan.plot_one_point(3)

np.savetxt('spectrum_for_Esben.csv', scan._ss_data_list[3].get_processed())
# scan.plot_one_point(7)

fig, ax = plt.subplots()
scan.plot_lineouts(fig=fig, ax=ax)
# scan.plot_data(fig=fig, ax=ax)

plt.show()
