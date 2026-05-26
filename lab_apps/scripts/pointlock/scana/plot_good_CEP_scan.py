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
 
print(scan_dictionary.processed_folder	)

font = {'family' : 'normal',
        'weight' : 'normal',
        'size'   : 12}
plt.rc('font', **font)

xlim = 50
lim_pix = 850
log = False	

def fit_diag_line(x, y, data, c0, m0, window=3):
	ys_out = []
	for idx in range(len(x)):
		y_guess=m0*x[idx]+c0
		# y_guess_idx = np.argmin((y-y_guess)**2)
		# ys_local = y[y_guess_idx-window:y_guess_idx+window]
		# print(x.shape, y.shape, data.shape)

		y_mask = (y<(y_guess+(0.5*window)))*(y>(y_guess-(0.5*window)))
		ys_local = y[y_mask]
		data_local = data[y_mask][:,idx]

		plot = False
		if plot:
			plt.figure()
			plt.plot(ys_local, data_local)
			plt.plot(ys_local, savgol_filter(data_local,7,3))

		max_pos_idx = np.argmax(savgol_filter(data_local,7,3))
		max_pos_y = ys_local[max_pos_idx]
		ys_out.append(max_pos_y)

	return ys_out


# img = np.load('L:\\reddragon\\data-rep\\VUV\\20190819\\20190819_151820_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_280mW before iris_180mWafter_2\\processed_data\\CEP_190819_ipa.npy')
img = np.load(os.path.join(scan_dictionary.processed_folder,'CEP_190819_ipa.npy'))
# img = np.load('E:\\liquid HHG\\20190819\\20190819_151820_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_280mW before iris_180mWafter_2\\processed_data\\CEP_190819_ipa.npy')
x = np.linspace(0,2.0456,31)/0.85
y = np.arange(img.shape[0])
offset = 4.125
y = 1240/np.linspace(46.5 - offset,13.5 - offset,1020)

yold = 1240/np.linspace(73.25454545,2.41363636, 1020) #calibrated 12/19

coeff = [-5.29194209e-02,  6.66780912e+01]
y = np.arange(1020)*coeff[0] + coeff[1]
y = 1240/y

fig, [ax0, ax1] = plt.subplots(2,1, figsize=(7.5,6))
utils.contour_custom(img[0:lim_pix,:], XY = (x, y[0:lim_pix]), fig = fig, ax = ax0, xlabel = 'Estimated CEP [rads/pi]', ylabel = 'Energy [eV]', cmap ='inferno', log=log)


# fig, ax = plt.subplots()
# utils.contour_custom(img[0:lim_pix,:], XY = (x, y[0:lim_pix]), fig= fig, ax = ax, xlabel = 'Estimated CEP (rads/pi)', ylabel = 'Energy (eV)')

cs = ['red','green', 'blue', 'purple']

### find and plot gradients of harmonics in scan

#starting guesses for harmonic centres at start and end of scan
startpoint_idxs = [455, 496, 529, 562, 592, 621, 653, 678, 702, 726]
endpoint_idxs = [541, 579, 608, 641, 667, 692, 720, 744, 762, 784]
startpoints = [y[startpoint_idx] for startpoint_idx in startpoint_idxs] 
endpoints = [y[endpoint_idxs] for endpoint_idxs in endpoint_idxs] 

# startpoints = [argmin(y[])]
x0s = np.zeros(len(startpoints))
ms = np.zeros(len(startpoints))
for idx, (start, end) in enumerate(zip(startpoints,endpoints)):
	print(idx)
	# print(start, end) 

	peak_ys = fit_diag_line(x,y[:900],img[:900],start,(end-start)/2.4, window = 2)
	poly = np.polyfit(x,peak_ys,1)
	
	print(poly[1])

	x0s[idx] = poly[1]
	ms[idx] = poly[0]

	ax0.add_line(matplotlib.lines.Line2D((0,2.4),(poly[1],poly[1]+2.4*poly[0])))
	ax0.plot(x,peak_ys, 'x')


ax1.plot(x0s+ms, ms, 'x')
ax1.set_xlabel('Energy [eV]')
ax1.set_ylabel('Gradient')


### plot figure for paper

N_lineouts = 2 #number of lineouts to plot, either 1, 2, or 3

fig1 = plt.figure(figsize = (9,5))

rotated = False # rotated linouts on figure
scat = False
no_lines = True # remove all axlines for Clement

if rotated:
	if N_lineouts==1:
		# for two axes - one for CEP and a single harmonic lineout
		ax1 = fig1.add_axes([0.1, 0.1, 0.65, 0.8])
		ax2 = fig1.add_axes([0.75, 0.1, 0.1, 0.8])
		cax = fig1.add_axes([0.1, 0.91, 0.65, 0.03]) 
		scat_ax = ax2.twiny()

	elif N_lineouts==2:
		# for three axes - one for CEP and two harmonic lineouts
		ax1 = fig1.add_axes([0.1, 0.1, 0.57, 0.8])
		ax2 = fig1.add_axes([0.67, 0.1, 0.09, 0.8])
		ax3 = fig1.add_axes([0.76, 0.1, 0.09, 0.8])
		cax = fig1.add_axes([0.1, 0.91, 0.57, 0.03]) 

	elif N_lineouts==3:
		# for three axes - one for CEP, two harmonic lineouts, and scattering
		ax1 = fig1.add_axes([0.1, 0.1, 0.49, 0.8])
		ax2 = fig1.add_axes([0.60, 0.1, 0.08, 0.8])
		ax3 = fig1.add_axes([0.68, 0.1, 0.08, 0.8])
		ax4 = fig1.add_axes([0.76, 0.1, 0.08, 0.8])
		cax = fig1.add_axes([0.1, 0.9, 0.49, 0.03])
		fig1.text(0.63,0.85, '$\mathrm{\pi}$') 
		fig1.text(0.69,0.85, '$1.5\mathrm{\pi}$') 

else:	
	if N_lineouts==1:
		# for two axes - one for CEP and a single harmonic lineout
		ax1 = fig1.add_axes([0.1, 0.1, 0.42, 0.8])
		ax2 = fig1.add_axes([0.6, 0.1, 0.3, 0.8])
		cax = fig1.add_axes([0.1, 0.91, 0.42, 0.03]) 
		scat_ax = ax2.twinx()

	elif N_lineouts==2:
		# for three axes - one for CEP and two harmonic lineouts
		ax1 = fig1.add_axes([0.1, 0.1, 0.41, 0.8])
		fig1.text(0.07,0.9, 'a', weight = 'bold')
		full_height = False
		if full_height:
			ax2 = fig1.add_axes([0.63, 0.1, 0.3, 0.38])
			ax3 = fig1.add_axes([0.63, 0.52, 0.3, 0.38])
			fig1.text(0.87,0.34, '$\mathrm{\pi}$') 
			fig1.text(0.87,0.75, '$1.5\mathrm{\pi}$')
		else:
			ax2 = fig1.add_axes([0.63, 0.2, 0.3, 0.28])
			ax3 = fig1.add_axes([0.63, 0.52, 0.3, 0.28])
			fig1.text(0.87,0.34, '$\mathrm{\pi}$') 
			fig1.text(0.87,0.65, '$1.5\mathrm{\pi}$')

			fig1.text(0.9,0.43, 'c', weight = 'bold')
			fig1.text(0.9,0.75, 'b', weight = 'bold')


		cax = fig1.add_axes([0.51, 0.1, 0.02, 0.8]) 
		# axbrace = fig1.add_axes(([0.1, 0.9, 0.41, 0.03])) 
		if scat:
			scat_ax = ax2.twinx()


	elif N_lineouts==3:
		# for three axes - one for CEP, two harmonic lineouts, and scattering
		ax1 = fig1.add_axes([0.1, 0.1, 0.39, 0.8])
		ax2 = fig1.add_axes([0.63, 0.1, 0.3, 0.25])
		ax3 = fig1.add_axes([0.63, 0.39, 0.3, 0.25])
		cax = fig1.add_axes([0.48, 0.1, 0.02, 0.8]) 
		scat_ax = fig1.add_axes([0.63, 0.68, 0.3, 0.25])
		scat_ax.xaxis.set_ticklabels([])
		fig1.text(0.87,0.25, '$\mathrm{\pi}$') 
		fig1.text(0.87,0.54, '$1.5\mathrm{\pi}$') 


x = x-x[16]+1
if rotated:
	utils.contour_custom(img[0:lim_pix,:]/np.max(img), XY = (x, y[0:lim_pix]), fig = fig1, ax = ax1, log=log, xlabel = 'Estimated CEP (rads/pi)', ylabel = 'Energy (eV)', cmap ='inferno', cax=cax, orientation="horizontal", ticks = [0,0.5,1], ticklocation = 'top')
	if not no_lines: ax1.axvline(x[16], c='green', linestyle='--')
	ax1.set_yticks(np.linspace(20,50,4))
	ax1.set_ylabel('Energy [eV]')
	ax1.set_xlabel('CEP [radians/$\pi$]')
else:
	utils.contour_custom(np.transpose(img[0:lim_pix,:]/np.max(img)), XY = (y[0:lim_pix],x), fig = fig1, ax = ax1, log=log, xlabel = 'Estimated CEP (rads/pi)', ylabel = 'Energy (eV)', cmap ='inferno', cax=cax, orientation="vertical", ticks = [0,0.5,1], ticklocation = 'right')
	if not no_lines: ax1.axhline(x[16], c='green', linestyle='--')
	ax1.set_xticks(np.linspace(20,50,4))
	ax1.set_xlim(20,xlim)
# ax1.plot(y, img[:,22], c  = cs[3])
	ax1.set_xlabel('Energy [eV]')
	ax1.set_ylabel('CEP [radians/$\pi$]')
	
from scipy.io import savemat
mdic = {"x": x, "y": y[0:lim_pix], "z": img[0:lim_pix,:]/np.max(img)}
savemat("3e_forMary.mat", mdic)

if rotated:
	x_to_plot = img[:lim_pix,16]/np.max(img)
	y_to_plot = y[:lim_pix]
	# ax2.set_ylabel('Energy (eV)')
	ax2.set_xlabel('Relative flux')
else:
	y_to_plot= img[:lim_pix,16]/np.max(img)
	x_to_plot = y[:lim_pix]
	ax2.set_xlabel('Energy [eV]')
	ax2.set_ylabel('Relative flux')

	# # draw braces on plot using package curlyBrace - not yet working
	# from curlyBrace import curlyBrace
	# axbrace.set_xlim(ax1.get_xlim())
	# axbrace.get_xaxis().set_visible(False)
	# axbrace.get_yaxis().set_visible(False)
	# axbrace.axis('off')
	# curlyBrace(fig, axbrace, (19.5, 2.1), (23.5,2.1), 0.1, bool_auto=True, str_text='I', color='black', lw=2, int_line_num=1, fontdict=font)
	# curlyBrace(fig, axbrace, (23.5,2.1), (32.5, 2.1), 0.1, bool_auto=True, str_text='II', color='black', lw=2, int_line_num=1, fontdict=font)
	# curlyBrace(fig, axbrace, (32.5,2.1), (50.5, 2.1), 0.06, bool_auto=True, str_text='III', color='black', lw=2, int_line_num=1, fontdict=font)
	# ax1.axvline(19.5, c='white', linestyle='--')
	if not no_lines: 
		ax1.axvline(23.5, c='white', linestyle='--')
		ax1.axvline(35, c='white', linestyle='--')

		ax2.axvline(20.9, c='gray', linestyle='--')
		ax2.axvline(28.3, c='gray', linestyle='--')
		ax2.axvline(37.3, c='gray', linestyle='--')
	# ax2.axvline(28.5, c='gray', linestyle='--')
ax2.plot(x_to_plot, y_to_plot, c='green')

# print(x[16])
# ax2.yaxis.tick_right()
# ax2.yaxis.set_label_position("right")

if rotated:
	ax2.set_ylim(ax1.get_ylim())
	ax2.set_xlim(0,1)
else:
	ax2.set_xlim(ax1.get_xlim())
	ax2.set_ylim(0,1)

if N_lineouts in [2,3]:
	# ax2.set_xlabel('')

	if rotated:
		if not no_lines: ax1.axvline(1.5, c='blue', linestyle='--') #x[22]
		ax2.yaxis.set_ticklabels([])
		ax2.xaxis.set_ticklabels([])
		ax3.xaxis.set_ticklabels([])
		x_to_plot = img[:lim_pix,22]/np.max(img)
		y_to_plot = y[:lim_pix]
		ax3.set_ylim(ax1.get_ylim())
		ax3.set_xlim(0,1)
	else:
		if not no_lines: ax1.axhline(1.5, c='blue', linestyle='--') #x[22]
		ax3.xaxis.set_ticklabels([])
		ax2.set_yticks([0, 0.5, 1])
		ax3.set_yticks([0, 0.5, 1])
		y_to_plot= img[:lim_pix,22]/np.max(img)
		x_to_plot = y[:lim_pix]
		ax3.set_xlim(ax1.get_xlim())
		ax3.set_ylim(0,1)
		ax3.set_ylabel('Relative flux')
		if not no_lines: 
			ax3.axvline(20.9, c='gray', linestyle='--')
			ax3.axvline(28.3, c='gray', linestyle='--')
			ax3.axvline(37.3, c='gray', linestyle='--')

	ax3.plot(x_to_plot, y_to_plot, c='blue')



path = 'L:\\reddragon\\data-rep\\VUV\\collision_probabilities\\p_no_col_8pt0_corr.dat'

f = np.loadtxt(path)
energies = f[:,0]
ps = f[:,1]

path = 'L:\\reddragon\\data-rep\\VUV\\collision_probabilities\\traj_8pt0.dat'

f2 = np.loadtxt(path)
# energies2 = f2[:,0]
traj = f2[:,1]


if scat:
	if rotated:
		scat_ax.plot(ps, 10.4+(energies), '--', c='black', linewidth=2)
		scat_ax.set_xlim(0, 0.12)
	else:
		scat_ax.plot(10.4+(energies), ps, '--', c='black', linewidth=2)
		scat_ax.set_ylim(0, 0.12)
		scat_ax.set_ylabel('$p_{n.s.}$')



# plt.savefig('CEP.png', dpi=1000)

plt.show()
