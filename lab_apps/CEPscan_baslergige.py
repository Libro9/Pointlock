import lab_apps
from PyQt5 import QtGui, QtWidgets,QtCore
import sys
from hardware.basler_pypylon_gige import BaslerWidget
import os
import glob
import time as time1
import datetime
import numpy as np

##
baswidget=lab_apps.CameraViewer(BaslerWidget())
baswidget.setWindowTitle('Basler PyPylon GigE Viewer')
baswidget.show()
baswidget.setAttribute(QtCore.Qt.WA_DeleteOnClose)

##
baswidget.save_controls.name_text.setText('1602_jfjjuhu')

##
baswidget.save_sequence()

##
#os.remove('cep_request_*')
#os.remove(glob("C:\\CEPlog\\cep_request_*"))
#test =os.path.isfile("C:\\CEPlog\\cep_request_*")
#tmp = glob.glob('C:/CEPlog/cep_request*')[0]
#os.remove(tmp)
#file = open("cep_request_+00.450","w") 
#file.close() 




##
def CEPrequest(CEPpi):
    #CEPpi = 0.41
    if CEPpi >= 10.0:
        str = "C:\\CEPlog\\cep_request_+%.3f" % CEPpi
    if CEPpi < 10.0:
        str = "C:\\CEPlog\\cep_request_+0%.3f" % CEPpi
    print(str)
    tmp = glob.glob('C:/CEPlog/cep_request*')[0]
    os.remove(tmp)
    file = open(str,"w") 
    file.close() 

#file = open("cep_request_+00.450","w") 
#file.close() 

##

CEPrequest(0.0)

## CEPscan
timestamp_unixepoch = time1.time()
t  = datetime.datetime.now()
# timestamp_txt  = t.strftime('%Y-%m-%d %H:%M:%S')
timestamp_txt  = t.strftime('%Y%m%d_%H%M')
print(timestamp_txt)

##
CEPrequest(0)
time1.sleep(0.5)

CEPpi_all = np.arange(0,4.2,0.2)
for cep1 in CEPpi_all:
    print(" ")
    print("setting CEP: %.4f pi ..." % cep1)
    CEPrequest(cep1)
    time1.sleep(0.5)
    filename = ("%s_CEPscan_CEP%.3fpi" % (timestamp_txt, cep1))
    print("saving file: %s" % filename)
    baswidget.save_controls.name_text.setText(filename)
    time1.sleep(0.01)
    baswidget.save_sequence()



