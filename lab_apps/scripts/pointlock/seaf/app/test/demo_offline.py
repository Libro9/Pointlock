import zipfile,os
import numpy as np
import seaf.app
figs=[]

filename='20160802_1841_400mbar_600mW_wedges.p'
file=zipfile.ZipFile(os.path.join(os.path.dirname(__file__),'test_offline_data.zip'),'r').open(filename)
rec=seaf.app.offline.load(file=file)

# rec_frame=rec.get_frame(0)
# figs.append(rec_frame.filterer.plot_all())

figs.append(rec.plot_2d(0))
    
