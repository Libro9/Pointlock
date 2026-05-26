import scana
import scan_dictionary
import utils

import numpy as np
import matplotlib.pyplot as plt
import os
import glob
import scipy
import mat4py
from scipy.optimize import curve_fit
from scipy import asarray as ar,exp
import matplotlib
matplotlib.use('TKAgg')

font = {'family' : 'normal',
        'weight' : 'normal',
        'size'   : 12}
plt.rc('font', **font)

# name = '271119_ellipticity_scan'
name = '181219_ellipticity_scan'

scan_dict = scan_dictionary.scan_dict[name]
scan_path = scan_dict['data_path']
# instruction_path = os.path.join(scan_path, 'Instruction File', 'ScanQWPOnly_atpeak.mat')

# mat = mat4py.loadmat(instruction_path)
# positions = np.array(mat['scanparameters']['Data']['QWP']['positions'])
# print(positions)


unsorted_filepath = os.path.join(scan_dictionary.processed_folder, name+'_unsorted.npz')
print(unsorted_filepath)
data = np.load(unsorted_filepath)

# y = 1240/np.linspace(73.25454545,2.41363636, 1020)

coeff = [-5.29194209e-02,  6.66780912e+01]
y = np.arange(1020)*coeff[0] + coeff[1]
y = 1240/y

# print(y.shape, data['lineout'].shape)
# y = range(0,1020)

norm = 1#np.max(np.sum(data['lineout']))
mean_over_energy = np.nanmean(data['lineout'],axis=0)
mean_over_energy = mean_over_energy[:-2]

xvals0 = np.arange(len(mean_over_energy))

### plot contour plots for unsorted points
fig, [ax1, ax2] = plt.subplots(2,1)
utils.contour_custom(data['lineout'][:800][:,:-2], XY=(xvals0,y[0:800]), fig=fig, ax=ax1)
ax2.errorbar(xvals0,mean_over_energy/max(mean_over_energy),yerr=np.zeros_like(mean_over_energy))

### sort the unsorted data
length = scan_dict['length']
remainder = len(mean_over_energy)%length

mean_over_energy = np.append(mean_over_energy, np.full((length-remainder), np.nan)) #pad with NaNs to fill up to complete cycles

mean_over_energy = mean_over_energy.reshape(len(mean_over_energy)//length,length) # reshape so that rows and columns correspond to repeats and positions
average = np.nanmean(mean_over_energy, axis=0) # find the means
std = np.nanstd(mean_over_energy, axis=0) # find standard error of FWHM the mean

sorted_filepath = os.path.join(scan_dictionary.processed_folder, name+'_sorted.npz')
sorted_data = np.load(sorted_filepath)
xvals = sorted_data['xvals']
xvals =np.tan(np.arcsin(xvals)*0.5)

def gaus(x,a,x0,sigma,c):
    return a*exp(-(x-x0)**2/(2*sigma**2))+c

popt,pcov = curve_fit(gaus,xvals,average,p0=[1,0,0.2,0])


# fig, [ax1, ax2] = plt.subplots(2,1)
# ax1.plot(xvals,gaus(xvals,*popt),'r:')
# ax1.legend(['{:.2f}exp(-(x-{:.2f})^2/(2*{:.2f}^2))+{}; FWHM = {:.2f}'.format(*popt,2.355*popt[2])])
# ax1.errorbar(xvals, average, yerr=std, label ='data')
# ax2.plot(np.arange(length), mean_over_energy.transpose())


def errorplot_harmonic(ax, pix0, pix1, lineouts, length, xvals, plot = True):

	lin = lineouts[pix0:pix1]
	mean_over_energy = np.nanmean(lin,axis=0)
	remainder = len(mean_over_energy)%length
	mean_over_energy = np.append(mean_over_energy, np.full((length-remainder), np.nan))
	mean_over_energy = mean_over_energy.reshape(len(mean_over_energy)//length,length)
	# print(mean_over_energy.shape)

	average = np.nanmean(mean_over_energy, axis=0)
	std = np.nanstd(mean_over_energy, axis=0)
	norm =np.max(average)

	popt,pcov = curve_fit(gaus,xvals,average,p0=[np.max(average),0,0.2,0])
	perr = np.sqrt(np.diag(pcov))

	print(popt[2]*2.355)
	# xvals = np.arange(len(average))
	# print(xvals.shape, average.shape, std.shape)
	if plot: 
		kwargs =  {'capsize':2, 
		    'elinewidth':1,
		    'markeredgewidth':1}
		ax.errorbar(xvals, average/norm, yerr=std/norm,marker='o', ms=2, linestyle='', **kwargs)
	return popt[2]*2.355, perr

harmonic_labels = ['h' +str(x) for x in range(29,55,2)]
harmonic_positions =[(90,165), (165,230), (230,290), (290,342), (345,393), (395,430), (430, 475), (475,515), (515,550), (550,583), (583,612), (612,640), (640,666)]

include = [0,4,11,12]
print(0 in include)
FWHMs = []
perrs =[]
for idx, (pix0, pix1) in enumerate(harmonic_positions):
	print(idx, idx in include)
	FWHMs.append(errorplot_harmonic(ax2, pix0, pix1, data['lineout'][:,:-2], length, xvals, plot= idx in include)[0])
	perrs.append(errorplot_harmonic(ax2, pix0, pix1, data['lineout'][:,:-2], length, xvals, plot= idx in include)[1][2]*2.355*0.5)

# ax2.legend([harmonic_labels[idx] for idx in include])

print(FWHMs)
# fig, ax3 = plt.subplots()
# ax3.plot(range(29,53,2), [FWHM/2 for FWHM in FWHMs[:-1]],'x')
# ax3.set_xlabel('Harmonic order')
# ax3.set_ylabel('Ellipticity Threshold (HWHM)')
# plt.show()





# plt.figure()
# ax0 = plt.subplot(311)

# widths = [3.5]
# heights = [3.5*0.54,3.5*0.54,3.5*0.54]
# gridSpec = dict(width_ratios=widths, height_ratios=heights)
# fig, [ax0, ax1, ax4] = plt.subplots(3,1, figsize = (3.5,3.5*1.6),gridspec_kw=gridSpec)

# width = 3.5*1.6

fig = plt.figure(figsize = (3.5,3.5*1.6))

ax0= fig.add_axes([0.17, 0.63, 0.73, 0.32])
ax1= fig.add_axes([0.17, 0.4, 0.68, 0.23])
ax4= fig.add_axes([0.17, 0.08, 0.68, 0.23])

# ax1 = fig.add_axes([0.45, 0.72, 0.16, 0.16])

data_sorted = data['lineout'][:,:-2]
print(data_sorted.shape)

data_sorted = np.append(data_sorted, np.full((data_sorted.shape[0],(length-remainder)), np.nan),axis = 1)

print(data_sorted.shape)

data_sorted = data_sorted.reshape(data_sorted.shape[0],data_sorted.shape[1]//length,length)
print(data_sorted.shape)

mask = y[0:900]<40.01
data_sorted = data_sorted[mask]
utils.contour_custom(np.nanmean(data_sorted,axis =1)/np.max(np.nanmean(data_sorted,axis =1)), XY=(xvals,y[0:900][mask]), fig=fig, ax=ax0, cmap ='inferno', **{'ticks': np.linspace(0,1,3)})
# ax0.

# ax1 = plt.subplot(3,3,4)
# ax1 = plt.subplot(3,1,2)


# errorplot_harmonic(ax1, 90, 165, data['lineout'][:,:-2], length, xvals, plot= True)
# # ax2 = plt.subplot(3,3,5)
# errorplot_harmonic(ax1, 395, 430, data['lineout'][:,:-2], length, xvals, plot= True)
# # ax3 = plt.subplot(3,3,6)
# errorplot_harmonic(ax1, 612, 640, data['lineout'][:,:-2], length, xvals, plot= True)
# errorplot_harmonic(ax1, 0, 900, data['lineout'][:,:-2], length, xvals, plot= True) # total
errorplot_harmonic(ax1, 345, 393, data['lineout'][:,:-2], length, xvals, plot= True) # h37


# ax1._shared_x_axes.join(ax1, ax0)

xticks = np.linspace(-0.2,0.2,5)
# ax1.set_xlim(-0.286, 0.3)
ax0.set_xticks(xticks)
ax1.set_xticks(xticks)
# ax0.xaxis.tick_top()
ax1.xaxis.set_ticks_position('both')
ax1.tick_params(direction='in')

ax0.set_xticklabels([])
# ax4.set_yticks([0.12,0.13])
ax4.set_yticks([0.11,0.12,0.13])
ax4.set_ylim([0.109,0.1301])
# ax4.set_ylim(0.115,0.13)
ax4.tick_params(axis='y', pad=1)
from matplotlib.ticker import MultipleLocator
ax4.yaxis.set_minor_locator(MultipleLocator(0.002))
# ax1.set(adjustable='box-forced', aspect='equal')

# ax1.set_title('HH31')
# ax2.set_title('HH41')
# ax3.set_title('HH53')


# ax1.legend(['HH31','HH41','HH53'], loc=1, frameon=True, mode = None, handletextpad=0.0, borderpad=0.25)#, borderaxespad=0., bbox_to_anchor=(1, 1))

# ax4 = plt.subplot(313)
print(perrs)
kwargs =  {'capsize':2, 
    'elinewidth':1,
    'markeredgewidth':1}
ax4.errorbar(range(29,53,2), [FWHM/2 for FWHM in FWHMs[:-1]], yerr=perrs[:-1], marker='x',markersize=8, linestyle='',**kwargs)
ax4.set_xlabel('Harmonic order')
ax4.set_ylabel('Threshold ellpiticity', labelpad=1)

ax1.set_xlabel('Ellipticity')
ax0.set_ylabel('Photon energy (eV)', labelpad=7)
ax1.set_ylabel('Relative intensity', labelpad=8)


popt,pcov = curve_fit(gaus,xvals,average/max(average),p0=[1,0,0.2,0])
ax1.plot(xvals,gaus(xvals,*popt),'r:')
print(popt)
ax1.annotate("", xy=(0.13, 0.45), xytext=(0, 0.45),
             arrowprops=dict(arrowstyle="<->"))
ax1.axvline(x=0,linestyle ='--',color=(0,0,0))
ax1.axhline(y=0.5,linestyle ='--',color=(0,0,0))
ax1.text(0.64, 0.33, '$\epsilon_{th}$', horizontalalignment='center', verticalalignment='center', transform=ax1.transAxes)

fig,ax = plt.subplots(figsize =(3,3))

fig1 = plt.figure(figsize = (3,3))

ax1 = fig1.add_axes([0.1, 0.1, 0.8, 0.5])
ax2 = fig1.add_axes([0.1, 0.6, 0.8, 0.3])
figcax, cax = plt.subplots()
utils.contour_custom(np.transpose(np.nanmean(data_sorted,axis =1)/np.max(np.nanmean(data_sorted,axis =1))), XY=(y[0:900][mask], xvals), cax = cax, fig=fig, ax=ax1, cmap ='inferno', **{'ticks': np.linspace(0,1,3)})

ax1.get_xaxis().set_visible(True)
ax1.get_yaxis().set_visible(False)
ax1.set_xticks([20,30,40])

ax2.plot(y[0:900][mask], np.mean(np.nanmean(data_sorted,axis =1)/np.max(np.nanmean(data_sorted,axis =1)), axis=1))
ax2.get_xaxis().set_visible(False)
ax2.get_yaxis().set_visible(False)
ax2.set_xlim(ax1.get_xlim())
ax2.set_xticks([20,30,40])
ax1.set_xlabel('eV')


plt.show()

'''


# # ax2.plot(data['xvals'],np.sum(data['lineout'][40:105]/np.max(np.sum(data['lineout'][40:105])),axis=0))
# ax2.plot(data['xvals'],np.sum(data['lineout'][110:175]/np.max(np.sum(data['lineout'][110:175])),axis=0))
# ax2.plot(data['xvals'],np.sum(data['lineout'][190:230]/np.max(np.sum(data['lineout'][190:230])),axis=0))
# ax2.plot(data['xvals'],np.sum(data['lineout'][407:450]/np.max(np.sum(data['lineout'][407:450])),axis=0))
# ax2.plot(data['xvals'],np.sum(data['lineout'][450:490]/np.max(np.sum(data['lineout'][450:490])),axis=0))
# ax2.legend(['total','h27','h29','h37','h39'])

fig, ax = plt.subplots()

int_over_ellip = np.sum(data['lineout'],axis=1)
ax.plot(y[0:900],int_over_ellip)

fig, ax = plt.subplots()
utils.contour_custom(np.log10(fractional_error),XY = (data['xvals'],y[0:900]), fig=fig, ax=ax)

fig, ax = plt.subplots()
utils.contour_custom(data['lineout_std'],XY = (data['xvals'],y[0:900]), fig=fig, ax=ax)

plt.show()	
'''
