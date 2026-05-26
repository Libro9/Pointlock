import os,pickle
from scipy.io import loadmat

#m=loadmat('~/hd/experiments/reddragon/151116/151116_1315_SEAF_Kr_LS1_spec_calib.mat')
#mat_filename='160722_Kr_RD_SEAF_spec_calib.mat'
#os.chdir(r'L:\atto\labdata\2016\20160602_fibreSEAF')
#mat_filename='20160602_103459_spec_calib.mat'
mat_filename='20170315_155523_spec_calib.mat'
mat=loadmat(mat_filename)
spec_cal=dict(omega=mat['omega'].squeeze()/1e15,corr_fac=1/mat['response'].squeeze())
spec_cal_filename=os.path.splitext(mat_filename)[0]+'.p'
pickle.dump(spec_cal,open(spec_cal_filename,'wb'))

