import zipfile,os
import numpy as np
import seaf.app

def test_offline_data(qtbot):
    ##
    filename='20160802_1841_400mbar_600mW_wedges.p'
    file=zipfile.ZipFile(os.path.join(os.path.dirname(__file__),'test_offline_data.zip'),'r').open(filename)
    rec=seaf.app.offline.load(file=file)
    
    ## testing InputData
    input=rec.input
    assert input.filename==filename
    assert input.traces[('AB','shear')].shape==(10,2,107,135)
    
    ## test InputData.get_frame
    frame_num=3
    input_frame=input.pick_frame(frame_num)
    assert np.array_equal(input.x_trace,input_frame.x_trace)
    assert input_frame.frame_num==frame_num
    assert input_frame.filename==input.filename
    assert np.array_equal(input_frame.traces[('AB','shear')],input.traces[('AB','shear')][frame_num])
    
    ## testing MultiFrameOfflineReconstuction
    assert rec.result.Ef.shape==(10,19,38)
    qtbot.addWidget(rec.plot_2d(0))
    qtbot.addWidget(rec.plot_1d())
    
    ## test MultiFrameOfflineReconstuction.get_frame
    rec_frame=rec.pick_frame(frame_num)
    assert np.array_equal(rec_frame.input.traces[('AB','shear')],input_frame.traces[('AB','shear')])
    assert np.allclose(rec.result.Ef[frame_num],rec_frame.result.Ef,atol=(rec_frame.result.Ef).max()*1e-6)
    qtbot.addWidget(rec_frame.filterer.plot_all())
    qtbot.addWidget(rec_frame.plot_2d())



    
