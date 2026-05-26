import numpy as np
import os
import glob
import re
import scipy.io
import mat4py

vuv = os.path.abspath('L:\\reddragon\\data-rep\\VUV')

scan_dict = {'intensity_2.5_030719_bgd2': os.path.join(vuv,'20190703/20190703_125815__WP_Polarizer_idler_IPA_420mw_800mbar_MCPH_2pt5_iris_open_wedge_in_cutoffScan_2'),
             'CEP_forward_back_050719_bgdf': os.path.join(vuv,'20190705/20190705_171633_Wedge_Polarizer_idler_IPA_420mw_1300mbar_MCPH_2pt5_iris_clipped_cutoffScan')}
bgd_dict = {'bgd2_030719': os.path.join(vuv,'20190703/Background_after_second_scan'),
            'bgdf_050719': os.path.join(vuv,'20190705/Background_at_start_of_final_scan_20s_5frames')}

def gaus(x,a,x0,sigma):
    return a*np.exp(-(x-x0)**2/(2*sigma**2))

class dataset:
    def __init__(self,scan_name,bgd_name):
        self.load_mat4py(scan_name)
        self.bgd_subtract(bgd_name)
    
    def load_scipyio(self,scan_name):
        tempnum = 0
        self.num_scans = 0
        for i in filter(lambda x:not x.endswith('_scanparam.mat'), glob.glob('{}/*.mat'.format(scan_name))):
            numstr = re.search("(\\d+).mat$",  i)
            tempnum = int(numstr.group(1))
            if tempnum > self.num_scans:
                self.num_scans = tempnum
        self._ssData_list = []
        for idx in np.arange(self.num_scans):
            try: mat = scipy.io.loadmat(scan_name + '/' + str(idx + 1) + '.mat')
            except: print('no scan!'); break

            pixelfly = mat['data']['pixelfly']
            raw = np.array(pixelfly[0][0][0][0][0], dtype = int)
            raw = raw.T
            raw = raw[400:800, 0:800]
            data = ssData(raw)
            self._ssData_list.append(data)
        print(mat)

    def load_mat4py(self,scan_name):
        tempnum = 0
        self.num_scans = 0
        for i in filter(lambda x:not x.endswith('_scanparam.mat'), glob.glob('{}/*.mat'.format(scan_name))):
            numstr = re.search("(\\d+).mat$",  i)
            tempnum = int(numstr.group(1))
            if tempnum > self.num_scans:
                self.num_scans = tempnum
        self._ssData_list = []
        for idx in np.arange(self.num_scans):
            mat = mat4py.loadmat(scan_name + '/' + str(idx +1) + '.mat')
        print(mat)


    def bgd_subtract(self, bgd_name):
        mat_bgd = scipy.io.loadmat(bgd_name + '.mat')
        raw_bgd = mat_bgd['raw']['image'][0][0]
        if len(raw_bgd.shape) == 4:
            raw_bgd = np.mean(raw_bgd, axis = 3)
            raw_bgd = raw_bgd[:,:,0]
        raw_bgd = raw_bgd.T
        raw_bgd = raw_bgd[400:800, 0:800]
        for i in self._ssData_list:
            i.subtractBackground(raw_bgd)

    def crop_islands(self, blur_sigma = 7, thresh_pc = 0.02, plot = False, enlargement = 10):
        for i in self._ssData_list:
            i.cropToIslands(blur_sigma,thresh_pc,plot,enlargement)

    def find_peaks(self):
        for i in self._ssData_list:
            i.peak_find()

    def fit_gauss(self):
        collector = []
        listcollector = []
        for idx,val in enumerate(z): 
            if val!=int(max(x)):
                peak_value = max(y[val:z[idx+1]])
                mean=x[val:z[idx+1]][y[val:z[idx+1]].argmax()]
                sigma=mean - np.where(y > peak_value * np.exp(-.5))[0][0]
                popt,pcov = curve_fit(gaus,x[val:z[idx+1]],y[val:z[idx+1]],p0 = [peak_value,mean,sigma],max_nfev = 50000,bounds = (0,2000))
                collector.append([2*np.sqrt(2*np.log(2))*popt[2],popt[0]*popt[2]*np.sqrt(2*np.pi)])# fwhm of gaussian is 2root2ln2*sigma
                print(collector)
                listcollector.append(gaus(x[val:z[idx+1]],*popt))
        self._fwhm.append(collector)
        print(self._fwhm)
        self._gauss.append([item for sublist in listcollector for item in sublist])

        self._pks = [[] for x in self._lineouts]
        self._fwhm = []
        self._gauss = []
        for idx,lin in enumerate(self._lineouts):
            lin_0 = lin
            if fltr:
                lin_0 = savgol_filter(lin,win_length, npoly)
            indexes = pk.indexes(lin_0,thres = thres, min_dist = min_dist, thres_abs = thres_abs)
            self._pks[idx] = indexes#pk.interpolate(np.linspace(0,800,len(lin)),lin,indexes)
            if fwhm or gauss:
                x = np.linspace(0,800,len(lin))
                y = lin
                pyk = indexes
                z = []
                for idx,val in enumerate(pyk):
                    if len(pyk) == 1:
                        z.append(0)
                        z.append(int(max(x)))
                    elif idx == 0:
                        z.append(0)
                    elif idx == len(pyk)-1:
                        z.append(int((pyk[idx-1]+val)/2))
                        z.append(int(max(x)))
                    else:
                        z.append(int((pyk[idx-1]+val)/2))
                pyk_1 = np.array(pyk) - np.array(z[:-1])
                #for idx,val in enumerate(z):
                    # if val!=max(x):
                        # print(idx,val,z, max(x))
                        # print(z[idx+1])
                        # print(len(x[val:z[idx+1]]))
                        # print(pyk_1[idx])
                if fwhm:
                    self._fwhm.append([FWHM(x[val:z[idx+1]],y[val:z[idx+1]],pyk_1[idx]) for idx,val in enumerate(z) if val!=int(max(x))])   
                if gauss:
                    collector = []
                    listcollector = []
                    for idx,val in enumerate(z): 
                        if val!=int(max(x)):
                            peak_value = max(y[val:z[idx+1]])
                            mean=x[val:z[idx+1]][y[val:z[idx+1]].argmax()]
                            sigma=mean - np.where(y > peak_value * np.exp(-.5))[0][0]
                            popt,pcov = curve_fit(gaus,x[val:z[idx+1]],y[val:z[idx+1]],p0 = [peak_value,mean,sigma],max_nfev = 50000,bounds = (0,2000))
                            collector.append([2*np.sqrt(2*np.log(2))*popt[2],popt[0]*popt[2]*np.sqrt(2*np.pi)])# fwhm of gaussian is 2root2ln2*sigma
                            print(collector)
                            listcollector.append(gaus(x[val:z[idx+1]],*popt))
                    self._fwhm.append(collector)
                    print(self._fwhm)
                    self._gauss.append([item for sublist in listcollector for item in sublist])

class IntensityScan(dataset):
    def __init__(self,scan_name,bgd_name,start_angle,stop_angle):
        super().__init__(scan_name,bgd_name)
        self.set_x_axis(start_angle,stop_angle)

    def set_x_axis(self,start_angle,stop_angle):
        init_vals = np.linspace(start_angle,stop_angle,self.num_scans)  
        relangle = init_vals - np.nanmin(init_vals)
        I0 = (0.4*2e13*1e-3)/(np.pi*0.01**2)# assuming 400mW intensity and 200um diameter spot
        intensities = I0*(np.cos(np.deg2rad(relangle)))**2
        self._values = intensities
        self._name = 'Intensity'
        self._unit = 'W/cm2'

class CEPScan(dataset):
    def __init__(self,scan_name,bgd_name,start_pos,stop_pos):
        super().__init__(scan_name,bgd_name)
        self.set_x_axis(start_pos,stop_pos)

    def set_x_axis(self,start_pos,stop_pos):
        init_vals = np.linspace(start_pos,stop_pos,self.num_scans)
        wl = 1.75 # wavelength in um
        n_p = 1.4415 # phase velocity FS at 1.75um
        n_g = 1.4643 # group velocity FS at 1.75um
        theta = 4 # wedge angle in degrees
        Ls = init_vals*np.sin(theta*np.pi/180) # wedge thicknesses in mm (relative)
        Ls = Ls * 1000 # convert to um
        PLM = Ls*(n_g - n_p) # path length mismatch in um
        CEP = 2*PLM/wl # CEP in 2 pi radians 
        self._values = CEP
        self._name = 'Relative CEP'
        self._unit = 'radians/pi'


class ssData:
    def __init__(self, rawData):
        self._raw = rawData
        self._processed = self._raw.copy()
        self._bottomLeft = (0,0) # index of the bottom left corner of the processed image on the raw image
        self._shape = self._processed.shape
        self._pks = None
        self._linout = None
        self._gauss = None
        self._fwhm = None

    def plotRaw(self,limits = None, N = 5, fig = None, ax = None, log = False):
        contour_custom(self._raw, fig, ax, N, log, 'Energy (pixels)', 'y')

    def plotProcessed(self, limits = None, N = 5, fig = None, ax = None, log = False):
        contour_custom(self._processed, fig = fig, ax = ax, Nlevels = N, log = log, xlabel = 'Energy (pixels)', ylabel = 'y')

    def cropV(self, limits):
        self._processed = self._processed[limits[0]:limits[1]]
        self._bottomLeft = (self._bottomLeft[0] + limits[0], self._bottomLeft[1])
        self._shape = self._processed.shape

    def cropH(self, limits):
        self._processed = self._processed[:,limits[0]:limits[1]]
        self._bottomLeft = (self._bottomLeft[0], self._bottomLeft[1]  + limits[1])
        self._shape = self._processed.shape

    def getLineout(self,Normalise, axis = 0):
        self._linout = np.mean(self._processed, axis = axis)
        if Normalise:
            self._linout = (self._linout-np.nanmin(self._linout))/(np.nanmax(self._linout)-np.nanmin(self._linout))

    def normalise(self):
        return ssData((self._processed-np.nanmin(self._processed))/(np.nanmax(self._processed)-np.nanmin(self._processed)))

    def getRaw(self):
        return self._raw

    def getProcessed(self):
        return self._processed

    def subtractBackground(self, background):
        self._processed = self._processed - background

    def threshold(self, thresh):
        self._processed[self._processed < thresh] = 0

    def cropToIslands(self, blur_sigma = 5, thresh_pc = 0.07, plot = False, enlargement = 3):
        mask = findIslands(self._processed, blur_sigma, thresh_pc, plot)
        mask = enlargeIslands(mask, enlargement)
        bgd_mean = np.mean(self._processed[~mask])
        self._processed = self._processed - bgd_mean 
        self._processed[~mask] = 0

    def getEnergyPixels(self):
        return np.arange(self._bottomLeft[1], self._bottomLeft[1] + self._shape[1])

    def getShape(self):
        return self._processed.shape

    def mask(self, mask, setValue = 0):
        self._processed[~mask] = setValue

    def peak_find(self,fltr = True,thres = 50, min_dist  = 100, thres_abs = True):
        if self._linout == None: self.getLineout()
        lin_0 = self._linout
        if fltr:
            lin_0 = savgol_filter(lin,51, 3)
        self._pks = pk.indexes(lin_0,thres = thres, min_dist = min_dist, thres_abs = thres_abs)
        self._intervals = pk.indexes(lin_0*(-1),thres = (-1)*thres, min_dist = min_dist, thres_abs = thres_abs)

    def gauss_fit(self): # fit a gaussian to the peaks found by peak_find
        if self._pks == None: self.peak_find()
        x = np.linspace(0,len(self._linout),len(self._linout))
        y = self._linout
        z = [0]
        z.append(self._intervals)
        z.append(len(self._linout))
        pyk_1 = np.array(self._pks) - np.array(z[:-1])
        collector = []
        listcollector = []
        for idx,val in enumerate(z): 
            if val!=int(max(x)):
                peak_value = max(y[val:z[idx+1]])
                mean=x[val:z[idx+1]][y[val:z[idx+1]].argmax()]
                sigma=mean - np.where(y > peak_value * np.exp(-.5))[0][0]
                popt,pcov = curve_fit(gaus,x[val:z[idx+1]],y[val:z[idx+1]],p0 = [peak_value,mean,sigma],max_nfev = 50000,bounds = (0,2000))
                collector.append([2*np.sqrt(2*np.log(2))*popt[2],popt[0]*popt[2]*np.sqrt(2*np.pi)])# fwhm of gaussian is 2root2ln2*sigma
                print(collector)
                listcollector.append(gaus(x[val:z[idx+1]],*popt))
        self._gauss = [item for sublist in listcollector for item in sublist]
        self._fwhm = collector
        

x = IntensityScan(scan_dict['intensity_2.5_030719_bgd2'],bgd_dict['bgd2_030719'],88.5,130.5)
