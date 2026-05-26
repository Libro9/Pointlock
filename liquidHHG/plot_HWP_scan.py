import numpy as np
from pathlib import Path
import utils
import matplotlib.pyplot as plt
from matplotlib import patches
from scipy.signal import savgol_filter
import scan_dictionary
import os
import matplotlib
from mpl_toolkits.axes_grid1 import make_axes_locatable

step = 1

class phys():
    def __init__(self):
        self.e = 1.60217662e-19
        self.c = 299792458
        self.eps = 8.85418782e-12
        self.m_e = 9.10938356e-31
        # print(2/(self.c*self.eps))

    def lambda_to_omega(self, l):
        return 2*self.c*np.pi/l

    def podermotive_energy(self, intensity, l):
        # print(self.lambda_to_omega(l)/1e12)
        res = (2*self.e*self.e*intensity)/(self.c*self.eps*self.m_e*4*(self.lambda_to_omega(l)**2))
        # print(res)
        return self.to_eV(res)

    def to_eV(self, E):
        return E/self.e
ph = phys()

if step == 1:

	norm = False

	name = 'intensity_120819_MCP2.5'
	y = np.load(os.path.join(scan_dictionary.energy_calib_folder, '25.npy'))
	title = '12/08/19'
	bounds = [(13.1,14.3), (14.3,15.5), (15.5, 16.8), (16.8,18.3), (18.3, 19.6), (19.6,20.9), (20.9,22.4)]
	harmonics = range(19, 33, 2)
	processed_filepath_np = os.path.join(scan_dictionary.processed_folder, name+'_sorted.npz')
	scan_dict = scan_dictionary.scan_dict[name]
	y = y[scan_dict['harmonic_window'][0][0]:scan_dict['harmonic_window'][0][1]]
	thresh_val = 2e-3
	f = np.load(processed_filepath_np)
	img = f['lineout']
	x = f['xvals']
	x = x/max(x)*66.04*15/18*((1/1.25)**2)

	name = 'intensity_290719_MCP3pt5'
	y = np.load(os.path.join(scan_dictionary.energy_calib_folder, '35.npy'))
	title = '29/07/19'
	bounds = [(15.7,16.9), (16.9,18.2), (18.2, 19.6), (19.6,20.9), (20.9,22.4), (22.4,23.6), (23.6,24.8)]
	harmonics = range(23, 37, 2)
	processed_filepath_np = os.path.join(scan_dictionary.processed_folder, name+'_sorted.npz')
	scan_dict = scan_dictionary.scan_dict[name]
	y = y[scan_dict['harmonic_window'][0][0]:scan_dict['harmonic_window'][0][1]]
	thresh_val = 0.06
	f = np.load(processed_filepath_np)
	img = f['lineout']
	x = f['xvals']
	x = x/max(x)*66.04*15/18*((1/1.25)**2)

	name = 'iris_scan'
	y = np.load(os.path.join(scan_dictionary.energy_calib_folder, '35.npy'))
	title = '29/07/19'
	bounds = [(15.7,16.9), (16.9,18.2), (18.2, 19.6), (19.6,20.9), (20.9,22.4), (22.4,23.6), (23.6,24.8)]
	harmonics = range(23, 37, 2)

	bounds = [(15.7,16.9), (16.9,18.2), (18.2, 19.6), (19.6,20.9), (20.9,22.4), (22.4,23.6), (23.6,24.8), (24.8,26.2), (26.2,27.6), (27.6,29.0), (29.0,30.4)]
	harmonics = range(23, 45, 2)

	processed_filepath_np = os.path.join(scan_dictionary.processed_folder, name+'.npz')
	y = y[:900]
	thresh_val = 0.13
	x = np.load('peak_intensities_TW_cm2.npy')
	f = np.load(processed_filepath_np)
	img = f['lineout']



	if norm:
		img = img/np.sum(img, axis = 0)


	cs = ['red','green', 'blue', 'purple']


	if np.max(img)==np.inf:
		print('inf')
	fig, [ax1, ax2] = plt.subplots(2,1,figsize = (4,5))
	print(img.shape)

	utils.contour_custom(img/np.max(img), XY = (x, y), fig = fig, ax = ax1, xlabel = '', ylabel = 'Energy (eV)', cmap ='hot', ticks = [0,0.5,1], log =True)
	utils.contour_custom(img/np.max(img), XY = (x, y), fig = fig, ax = ax2, xlabel = 'Power (arb. u.)', ylabel = 'Energy (eV)', cmap ='hot', ticks = [0,0.5,1], log =False)


	def integrate_bands(img, bounds, Es):
		harmonic_integrals =[]
		for idx, (E0, E1) in enumerate(bounds):
			pix0 = np.argmin(np.abs(Es - E0)) # find pixels value corresponding to energy bound
			pix1 = np.argmin(np.abs(Es - E1))
			integral = np.sum(img[pix0:pix1], axis = 0)
			harmonic_integrals.append(integral)
		return harmonic_integrals


	harmonic_integrals = np.array(integrate_bands(img, bounds, y)).T


	fig, [ax1, ax2] = plt.subplots(2,1)
	ax1.semilogy(x, harmonic_integrals/np.max(harmonic_integrals), marker = 'X',markersize =7, ls='--')
	ax1.set_xlabel('Peak intensity (arb. u.)')
	ax1.set_ylabel('Harmonic intensity (arb. u.)')
	# ax.set_xlim(0,200)
	# ax.set_ylim(0,1.1)
	ax1.legend(harmonics)


	thresholds = [utils.get_value_at(x,harmonic_integrals[:,i]/np.max(harmonic_integrals), thresh_val) for i in range(harmonic_integrals.shape[1])]
	np.savez(name+'cutoff_scaling.npz', hamonics=harmonics, thresholds=thresholds)

elif step==2:

	names = ['intensity_120819_MCP2.5', 'intensity_290719_MCP3pt5', 'iris_scan']
	harmonics = []
	thresholds = []
	for name in names:
		f = np.load(name+'cutoff_scaling.npz')
		harmonics.append(f['hamonics'])
		thresholds.append(f['thresholds'])

	harmonics = np.array(harmonics).T
	thresholds = np.array(thresholds).T

fig, ax2 = plt.subplots()
print(harmonics)
print(thresholds)

for h, t in zip(harmonics, thresholds):
	ax2.plot(h,t, 'X')
	print(h, t)
ax2.set_xlabel('Harmonic order')
ax2.set_ylabel(r'Intensity threshold [TW/$\mathrm{cm^2}$]')
# ax2.set_xticks(harmonics)



ax2.plot((3.17*ph.podermotive_energy(np.arange(0,80)*1e16, 1800e-9)+10.6)/(1240/1800), np.arange(0,80), '--')
if True:
	ax2.set_xlim(0,100)
	ax2.set_ylim(0,300)
	ax2.axvline(69,linestyle = '--')
	ax2.plot([69], [27.8], 'X')
	ax2.plot([69], [27.8*0.75/0.5], 'X')

	ax2.plot([64/1240*1800],[280], 'X')

	ax2.legend(['HWP scan (MCP2.5)', 'HWP scan (MCP3.5)', 'iris scan', '$I_p+3.17U_p$', 'CEP scan cutoff', 'CEP scan', 'CEP scan?', 'Krypton CEP'])
else:
	ax2.set_xlim(0,50)
	ax2.set_ylim(0,20)
	ax2.legend(['HWP scan (MCP2.5)', 'HWP scan (MCP3.5)', 'iris scan', '$I_p+3.17U_p$'])


ax3 = ax2.twiny()
ax3.set_xlim(ax2.get_xlim()[0]*1240/1800,ax2.get_xlim()[1]*1240/1800)
ax3.set_xlabel('Photon energy (eV)')

print('******************')
print(harmonics,thresholds)
print(27.8*0.75/0.5)
print(64/1240*1800)
plt.show()
