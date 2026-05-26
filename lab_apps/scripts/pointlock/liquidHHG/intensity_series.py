import scana
import scan_dictionary
import utils

import numpy as np
import matplotlib.pyplot as plt
import os
import glob
import scipy
from scipy.special import erfinv
from scipy.io import savemat

class phys():
    def __init__(self):
        self.e = 1.60217662e-19
        self.c = 299792458
        self.eps = 8.85418782e-12
        self.m_e = 9.10938356e-31
        print(2/(self.c*self.eps))

    def lambda_to_omega(self, l):
        return 2*self.c*np.pi/l

    def podermotive_energy(self, intensity, l):
        print(self.lambda_to_omega(l)/1e12)
        res = (2*self.e*self.e*intensity)/(self.c*self.eps*self.m_e*4*(self.lambda_to_omega(l)**2))
        print(res)
        return self.to_eV(res)

    def to_eV(self, E):
        return E/self.e
ph = phys()





coeff = [-5.29194209e-02,  6.66780912e+01]
y = np.arange(1020)*coeff[0] + coeff[1]
y = 1240/y

print(y)
y = np.load(os.path.join(scan_dictionary.energy_calib_folder, '35.npy'))
print(y)
print(len(y))
recalculate = True

N=20

relative_peak_intensities_old = np.array([0.012501,0.018488,0.024835,0.034711,0.043543,0.059041,0.075233,
0.095711,0.11981,0.14985,0.18259,0.23002,0.2787,0.33282,0.40397,0.48371,0.57805,0.69229,0.83086,1]) # provided by Esben
peak_intensities_old = 325*relative_peak_intensities_old/np.max(relative_peak_intensities_old) #*10^14 W/cm^2

peak_intensities = np.load('peak_intensities_TW_cm2.npy') # calculated by convoluting with the bessel function of the apperture

# plt.plot(peak_intensities_old,peak_intensities)
# plt.xlabel('Esben\'s method')
# plt.ylabel('Oli\'s method')
# plt.plot(np.linspace(0,300,30),np.linspace(0,300,30), 'r--')
# plt.show()




if recalculate:
	# # get the paths of the iris scan from 19/08/2019 (after CEP scan)
	# folder_path = os.path.join(scan_dictionary.vuv, '20190819')
	# data_paths = glob.glob('{}/1720_afterScan_20s_MCPH5cm_HCF_1100mbarArgon_intensity_series_*mW_3frames.mat'.format(folder_path))
	# print(data_paths)
	# background_path = os.path.join(folder_path, '15s_background.mat')

	# get the paths of the iris scan from 27/11/2019 (after CEP scan)


	folder_path = os.path.join(scan_dictionary.vuv, '20191127','Iris_scan')
	data_paths = glob.glob('{}/*0mW_3frames*.mat'.format(folder_path))[:N]
	print(data_paths)
	background_path = os.path.join(scan_dictionary.vuv, '20191127', 'bgrnd_series_of_3_qwp_scan_10s_3frames.mat')


	scan = scana.IntensityScan()
	scan.load_data_from_paths(data_paths)


	# background subtraction
	# mat_img = scipy.io.loadmat(background_path)
	# background = mat_img['image']
	background = scana.load_image(background_path)
	scan.subtract_background(background)

	# image processing of MCP images
	scan.transpose()
	scan.crop_horiz((0, 900))
	scan.crop_vert((600, 800))
	scan.remove_positive_outliers(6, 0, 'percentile')
	# scan.find_islands(harshness=0.2,plot=True)
	scan.threshold(0)

	# """
	f = np.load('iris_scancutoff_scaling.npz')
	harmonics = (f['hamonics'])
	thresholds = (f['thresholds'])
	peak_ints = np.load('peak_intensities_TW_cm2.npy')
	tile = True
	if tile:
		# fig, axs = plt.subplots(7,1)
		fig, axs = plt.subplots(len(data_paths),1)

	plt.subplots_adjust(wspace=0, hspace=0)
	# for idx in np.arange(7):#np.arange(len(data_paths)):
	for idx in np.arange(len(data_paths)):
		if tile:
			ax = axs[idx]
			axs[idx].get_yaxis().set_visible(False)
			axs[idx].get_xaxis().set_visible(False)
		else:
			fig, ax = plt.subplots()
		scan.plot_one_point(idx, XY=(y[0:900], np.arange(200)), fig=fig, ax=ax, log=True)
		peak_int = peak_ints[idx]
		harmonic_index = np.argmin((thresholds-peak_int)**2)
		ax.axvline(harmonics[harmonic_index]*1240/1800, linestyle = '--')
		print(data_paths[idx],harmonics[harmonic_index]*1240/1800)
	plt.show()
	# """
	# calculate lineouts
	scan.calc_linouts()


	harmonic_integrals = np.array(scan.integrate_bands([97, 170, 236, 294, 345, 398, 443, 481, 514, 552, 590, 623]))
	# np.save('iris_scan_harmonic_integrals', harmonic_integrals)


	# scan._scan_parameters = scana.scan_parameter_1d('Power after iris', 'mW', np.array(range(110,310,10))[:N])
	scan._scan_parameters = scana.scan_parameter_1d('Peak intensity', '$\times 10^{14}$ W/cm^2', np.array(peak_intensities)[:N])
	fig, ax = plt.subplots()
	scan.plot_lineouts(fig=fig, ax=ax)
	# ax.set_xlabel('File number')
	# scan.plot_data(fig=fig, ax=ax)
	# scan.movietime('iris_scan')

	processed_filepath_np = os.path.join(scan_dictionary.processed_folder, 'iris_scan.npz')

	# np.savez(processed_filepath_np, lineout = scan.get_lineout_array(), lineout_std = None, xvals = peak_intensities, mask = None)

else:
	harmonic_integrals = np.load('iris_scan_harmonic_integrals.npy')

harmonic_labels = ['H' +str(x) for x in range(21,47,2)[:N]]


print(peak_intensities)
print(harmonic_integrals)

# downselection
# keep = range(0, 11)#[0,3,5,7,9]#range(0,11,2)
# harmonic_integrals = np.transpose([harmonic_integrals[:,idx] for idx in keep])
# harmonic_integrals = harmonic_integrals-np.min(harmonic_integrals)
# harmonic_labels = [harmonic_labels[idx] for idx in keep]
# peak_intensities = [peak_intensities[idx for idx in keep]

#plotting
fig, ax = plt.subplots()
ax.plot(peak_intensities[:N], harmonic_integrals/np.max(harmonic_integrals), marker = 'X',markersize =7, ls='--')
ax.set_xlabel('Peak intensity ($10^{14} W/cm^2$)')
ax.set_ylabel('Harmonic intensity (arb. u.)')
ax.set_xlim(0,200)
ax.set_ylim(0,1.1)


ax.legend(harmonic_labels)

print(peak_intensities)
#print(harmonic_integrals)

# savemat('iris_scan.mat', {'peak_intensities1014Wcm2':peak_intensities, 'harmonic_integrals':harmonic_integrals, 'harmonic_labels':harmonic_labels})

thresholds = [utils.get_value_at(peak_intensities[:N],harmonic_integrals[:,i]/np.max(harmonic_integrals), 0.07) for i in range(harmonic_integrals.shape[1])]

fig, ax = plt.subplots()
ax.plot(range(21,43,2), thresholds)
ax.set_xlabel('Harmonic order')
ax.set_ylabel(r'Intensity threshold [TW/$\mathrm{cm^2}$]')
ax.set_xticks(range(21,43,2))


ax.plot(3.17*ph.podermotive_energy(np.array(thresholds)*1e16, 1800e-9)/(1240/1800)+22, thresholds, '--')

print(np.array(range(21,43,2)))
print(thresholds)

plt.show()
