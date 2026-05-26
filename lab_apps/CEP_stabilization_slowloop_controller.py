import sys
import os
from time import time
from datetime import datetime
import pickle
import numpy as np
import scipy.io
from scipy.interpolate import interp1d
from scipy.special import erf, erfc
import fourier
from mathx.mathx import log10_bounded, fwhm, moment, divide0, norm_max, crop_vector_to_axis
from mathx import *

from PyQt5 import QtGui, QtWidgets, QtCore
import pyqtgraph_extended as pg
from pyqtgraph.ptime import time as ptime


from lab_apps.gui_dscanviewer import (
    wrap_in_panel, CameraImageViewer,
    XFROGViewer, ColormapSelector,DscanViewer)
from lab_apps import ContinuousButton
from lab_apps import SpectrometerViewer


from hardware.RGBphotonics import RGBSpectrometerWidget
from hardware.ocean_optics import OceanOpticsSpectrometerWidget
from hardware.qt.mock import Spectrometer as mockSpectrometer
from hardware.piezomotor import K_cube

import qtworker




class delaystab(QtGui.QWidget):
    
    def __init__(self):
        super(delaystab, self).__init__()
        #self.setStyleSheet("border:5px solid rgb(0, 255, 0); ")
        self.initUI()

    def initUI(self):
        self.startup         = True
        self.log_length      = 500
        self.maxbufferlength = 100
        self.nm_per_fs       = 0.037
        self.f2finFFT_cal    = 0
        datasources          = ["Thorlabs CCS","Ocean Optics","RGB Photonics","mock"]
        feedbackmethods      = ["NI DAQ card","Teensy","mock"]
        stagetypes           = ["K Cube","T Cube","Arduino Stepper"]

        
        hbmain = QtGui.QHBoxLayout()
        
        """START PLOTTING BOXES"""
        
        vb = QtGui.QVBoxLayout()
        plthb = QtGui.QHBoxLayout()
        
        
        #title = "f-to-2f interferogram"
        self.plt1 = pg.PlotWidget()
        self.plt1.setLabel('left', "2f-to-3f interferogram")
        self.plt1.setLabel('bottom', "lambda")
        self.plt1.showGrid(x=True, y=True)
        self.plt_f2fin_calib = self.plt1.plot(pen=pg.mkPen('r', width=4)) #, style=QtCore.Qt.DotLine) ) #, style=QtCore.Qt.DashLine)  )


        def makeplt(n):
            p = self.plt1.plot(pen=pg.mkPen(color=(150, 150, 150), width=1))
            return p
        self.plt_f2fin_hist = [makeplt(n) for n in range(self.maxbufferlength)]        
        self.plt_f2fin      = self.plt1.plot(pen=pg.mkPen('r', width=2))
        self.plt_test       = self.plt1.plot(pen=pg.mkPen('g', width=2))
        
        self.plt1.linePosReference = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('r', width=1))
        self.plt1.linePosCurrent   = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen('g', width=1))
        self.plt1.addItem(self.plt1.linePosReference)
        self.plt1.addItem(self.plt1.linePosCurrent)


        #title = "f-to-2f interferogram FFT"        
        self.plt2 = pg.PlotWidget()
        self.plt2.setLabel('left', "2f-to-3f interferogram FFT")
        self.plt2.setLabel('bottom', "k lambda")
        self.plt2.showGrid(x=True, y=True)
        self.plt_f2fin_fft        = self.plt2.plot(pen=pg.mkPen('r', width=2))
        self.plt_f2fin_fft_filter = self.plt2.plot(pen=pg.mkPen('g', width=1))
        self.plt_f2fin_log = pg.ImageItem(np.random.normal(size=(50,50)))


        self.plt3 = pg.PlotWidget()
        self.plt3.addItem( self.plt_f2fin_log )
        
        #title = "CEP history"
        self.plt4 = pg.PlotWidget() 
        self.plt4.setLabel('left', "CEP (pi rad)")
        self.plt4.setLabel('bottom', "time")
        self.plt4.showGrid(x=True, y=True)
        self.plt_target_log  = self.plt4.plot(pen=pg.mkPen('g', width=3))
        self.plt_cep_log     = self.plt4.plot(pen=pg.mkPen('w', width=1))


        #title = "servo history"
        self.plt5 = pg.PlotWidget()
        self.plt5.setLabel('left', "servo out")
        self.plt5.setLabel('bottom', "time")
        self.plt5.showGrid(x=True, y=True)
        self.plt_servo_log  = self.plt5.plot(pen='y')

        # Put in all the plotters
        plthb.addWidget(self.plt1)
        plthb.addWidget(self.plt2)
        vb.addLayout(plthb)
        
        vb.addWidget(self.plt3)
        vb.addWidget(self.plt4)
        vb.addWidget(self.plt5)
        hbmain.addLayout(vb)
        """END PLOTTING BOXES"""

        
        """START SPECTROMETER BOXES"""

        vb = QtGui.QVBoxLayout()

        header = QtGui.QLabel('Spectrometer', self)
        header.setStyleSheet("font-size: 14pt")
        vb.addWidget(header)

        # Types of Spectrometers
        specbox = QtGui.QHBoxLayout()
        l = QtGui.QLabel('Data source:', self)
        specbox.addWidget(l)
        self.datasource = QtGui.QComboBox(self)
        self.datasource.addItems(datasources)
        self.datasource.activated.connect(self.datasource_changed)
        self.datasource.setCurrentIndex(datasources.index("Thorlabs CCS"))
        self.spectype = RGBSpectrometerWidget
        self.spectrometer_widget = self.spectype
        specbox.addWidget(self.datasource)
        vb.addLayout(specbox)



        self.specbutton = QtGui.QPushButton('Spectrometer Settings')
        vb.addWidget(self.specbutton)
        self.specbutton.clicked.connect(self.load_spec_widget)


        # Processing enable button
        vbhb = QtGui.QHBoxLayout()
        self.gui_processing = QtGui.QCheckBox('Processing', self, checkable = True, checked = False)
        vbhb.addWidget(self.gui_processing)

        
        #Plot every

        l = QtGui.QLabel('Plot every:', self)
        vbhb.addWidget(l)
        self.plottingselect = pg.SpinBox(value=10, step=1, bounds=[0, self.maxbufferlength])
        vbhb.addWidget(self.plottingselect)
        vb.addLayout(vbhb)
        
        


        # Spectral cropping
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('Frequency crop (nm):', self)
        self.gui_inputcrop_left = pg.SpinBox(value=0, step=1, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_inputcrop_left)
        self.gui_inputcrop_right = pg.SpinBox(value=1000, step=1, bounds=[0, None])
        vbhb.addWidget(self.gui_inputcrop_right)
        vb.addLayout(vbhb)

        # Background subtraction
        vbhb = QtGui.QHBoxLayout()
        self.gui_backgroundSet = QtGui.QPushButton('Set background')
        self.gui_backgroundSet.clicked.connect(self.setbg)
        vbhb.addWidget(self.gui_backgroundSet)
        self.gui_backgroundRM = QtGui.QCheckBox('Subtract background', self, checkable = True, checked = False)
        vbhb.addWidget(self.gui_backgroundRM)

        # Threshold Setter
        l = QtGui.QLabel('threshold:', self)
        self.gui_threshold = pg.SpinBox(value=0, step=1, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_threshold)
        vb.addLayout(vbhb)
        """END SPECTROMETER BOXES"""
        
        
        
        """START FFT BOXES"""
        #FFT Filter region
        header = QtGui.QLabel('FFT Processing', self)
        header.setStyleSheet("font-size: 14pt")
        vb.addWidget(header)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('FFT filter size:', self)
        self.gui_fftfilter = pg.SpinBox(value=0, step=0.1, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_fftfilter)        
        self.gui_setcal = QtGui.QPushButton('Set ref. spectrum')
        self.gui_setcal.clicked.connect(self.setcal)
        vbhb.addWidget(self.gui_setcal)
        vb.addLayout(vbhb)
        self.calset = False


        
        l = QtGui.QLabel('Target position (nm):', self)
        l.setStyleSheet("color: green; font-size: 12pt")

        vb.addWidget(l)

        
        vbhb = QtGui.QHBoxLayout()
        self.gui_targetcep = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.gui_targetcep.setStyleSheet("background-color: green; font-size: 8pt; color: white")
        vbhb.addWidget(self.gui_targetcep)

        ze = QtGui.QPushButton('Reference', self)
        ze.clicked.connect(self.cep_zero)
        ze.setStyleSheet("background-color: green; font-size: 8pt; color: white")
        vbhb.addWidget(ze)

        
        vb.addLayout(vbhb)

        vbhb.addWidget(ze)
        vb.addLayout(vbhb)
        
        self.gui_allowremote = QtGui.QCheckBox('Allow remote control', self, checkable = True, checked = False)
        self.gui_allowremote.setStyleSheet("color: green; font-size: 12pt")
        vb.addWidget(self.gui_allowremote)
        

        self.info_CEPmean = QtGui.QLabel('\u03bc = 00.00 \u03C0 rad', self)
        vb.addWidget(self.info_CEPmean)
        self.info_CEPrms = QtGui.QLabel( '\u03c3 = 000 mrad', self)
        vb.addWidget(self.info_CEPrms)


        self.info_CEPmean.setStyleSheet( "font-size: 14pt" )
        self.info_CEPrms.setStyleSheet(  "font-size: 14pt" )
       

        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)



        # Feedback mechanism selector
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('Feedback to:', self)
        vbhb.addWidget(l)
        self.feedbackmethod = QtGui.QComboBox(self)
        self.feedbackmethod.addItems(feedbackmethods)

        self.feedbackmethod.activated.connect(self.feedbackmethod_changed)
        vbhb.addWidget(self.feedbackmethod)
        vb.addLayout(vbhb)
        
        # Feedback PID setter
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('P:', self)
        vbhb.addWidget(l)
        self.gui_P = pg.SpinBox(value=1, step=0.1, bounds=[0, None])
        vbhb.addWidget(self.gui_P)

        l = QtGui.QLabel('I:', self)
        vbhb.addWidget(l)
        self.gui_I = pg.SpinBox(value=0, step=0.1, bounds=[0, None])
        vbhb.addWidget(self.gui_I)

        l = QtGui.QLabel('D:', self)
        vbhb.addWidget(l)
        self.gui_D = pg.SpinBox(value=0, step=0.1, bounds=[0, None])
        vbhb.addWidget(self.gui_D)
        vb.addLayout(vbhb)
        
        self.invertservo = QtGui.QCheckBox('Invert PID', self, checkable = True, checked = False)
        vb.addWidget(self.invertservo)
        
        
        # Servo Controller
        
        # Processing enable button
        vbhb = QtGui.QHBoxLayout()
        self.gui_feedback = QtGui.QCheckBox('Feedback Enabled', self, checkable = True, checked = False)
        vbhb.addWidget(self.gui_feedback)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('servo min:', self)
        self.gui_servo_min = pg.SpinBox(value=0, step=1, bounds=[None, None])
        self.gui_servo_min.setMinimumWidth(20)
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_servo_min)

        l = QtGui.QLabel('max:', self)
        self.gui_servo_max = pg.SpinBox(value=40, step=1, bounds=[None, None])
        self.gui_servo_max.setMinimumWidth(20)
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_servo_max)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('Home:', self)
        self.gui_servo_middle = pg.SpinBox(value=2000, step=1, bounds=[None, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_servo_middle)
        self.resetservo = QtGui.QPushButton('Reset')
        self.resetservo.clicked.connect(self.servoreset)
        vbhb.addWidget(self.resetservo)
        vb.addLayout(vbhb)
        self.homestage = False
        

      
        self.servoinfo = QtGui.QLabel('servo ok', self)
        self.servoinfo.setStyleSheet("color: green; font-size: 12pt")
        vb.addWidget(self.servoinfo)
      
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('Long range stage:', self)
        vbhb.addWidget(l)
        self.longrangestage = QtGui.QComboBox(self)
        self.longrangestage.addItems(stagetypes)
        self.longrangestage.activated.connect(self.longrangestage_changed)
        vbhb.addWidget(self.longrangestage)
        vb.addLayout(vbhb)
        
        self.gui_stepper_enable = QtGui.QCheckBox('automatic stepping', self, checkable = True, checked = False)
        
        
        self.gui_stepper_p = QtGui.QPushButton('Step +', self)
        self.gui_stepper_p.clicked.connect(self.stepper_p)
        self.gui_stepper_h = QtGui.QPushButton('Home', self)
        self.gui_stepper_h.clicked.connect(self.stepper_p)
        self.gui_stepper_m = QtGui.QPushButton('Step -', self)
        self.gui_stepper_m.clicked.connect(self.stepper_m)
        


        vbhb = QtGui.QHBoxLayout()
        vbhb.addWidget(self.gui_stepper_m)
        vbhb.addWidget(self.gui_stepper_h)
        vbhb.addWidget(self.gui_stepper_p)
        vb.addLayout(vbhb)
        vbhb = QtGui.QHBoxLayout()
        vbhb.addWidget(self.gui_stepper_enable)        
        vb.addLayout(vbhb)

        
        self.gui_logging_to_file = QtGui.QCheckBox('log data to file', self, checkable = True, checked = False)
        self.gui_logging_to_file.setStyleSheet("font-size: 12pt")

        
        self.btncalibration = QtGui.QPushButton('calibration', self)
        self.btncalibration.clicked.connect(self.calibration)
        
        
        vbhb = QtGui.QHBoxLayout()
        vbhb.addWidget(self.gui_logging_to_file)
        vbhb.addWidget(self.btncalibration)
        vb.addLayout(vbhb)
        
#        parmain = qtworker.Worker(self.mainloop)
#        threadpool = QtCore.QThreadPool()
        self.run_widget = ContinuousButton(self.mainloop)#threadpool.start(parmain))
        vb.addWidget(self.run_widget)
        
        hbmain.addLayout(vb)

        self.setLayout(hbmain)
       
        
        self.setGeometry(800, 40, 1100, 700)
        self.setWindowTitle('CEP Stabilisation')

        
        self.show() # normal window

        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.mainloop)

        self.control_out = 0
        
        self.datasource.setCurrentIndex(3)
        self.datasource_changed()
        
        self.feedbackmethod.setCurrentIndex(0)
        self.feedbackmethod_changed()
        
        self.plotlimits()
        self.resetlogs1d()
        self.f2fin = np.zeros(10)
        self.resetlogs2d()
        self.nbuffer = -1
        self.fps_lastTime = ptime()
        self.fps = None
        self.plotcount = -1
        self.logging_to_file_count = -1
        self.startup = False

    """END OF INIT"""





    def mainloop(self): # this is the main loop
        self.nbuffer = len(self.run_widget.fps_buffer)
            
        self.get_spectrum()

        if self.gui_processing.isChecked():
            self.process()

        if self.gui_allowremote.isChecked():
            self.remotecontrol()
            
        if self.gui_feedback.isChecked(): # and not self.calset:
            self.feedback()
            self.autostepping()
                #self.logging()
        
        pt = self.plottingselect.value()
        if self.plotcount%pt == 0:
            self.plotcount=0
            self.plotting()
        else: self.plotcount += 1

        if self.gui_logging_to_file.isChecked():
            self.logging_to_file_count += 1
            if self.logging_to_file_count >= self.log_length:
                self.logging_to_file()
            
        QtGui.QApplication.processEvents()

    
    
    def load_spec_widget(self):
        self.spectrometer_widget.show()


    def datasource_changed(self):

        if not self.startup: 
            if self.spectype.isVisible():
                self.spectype.hide()

        
        dsrc = self.datasource.currentText()
        
        if dsrc == "mock":
            spec = mockSpectrometer()
            vals = np.exp( -(((spec.wavelengths - 390))/40)**2) + np.exp( -(((spec.wavelengths - 266))/40)**2)
            spec.set_input(spec.wavelengths,vals)
            self.spectype = spec
            self.gui_inputcrop_left.setValue(125)
            self.gui_inputcrop_right.setValue(550)
            self.spectrometer_widget = self.spectype
            # self.mock = delaystab_mock()
            # self.mock.plottinglive.setChecked(False)
            # self.gui_P.setValue(0.001)
            # self.gui_I.setValue(0.000001)
            # self.invertservo.setChecked(True)
            # self.gui_servo_middle.setValue(0)
            # self.gui_servo_max.setValue(1)
            # self.gui_servo_min.setValue(-1)
            
        elif dsrc == "Thorlabs CCS":
            self.spectype = RGBSpectrometerWidget
        elif dsrc == "Ocean Optics":
            # import seabreeze
            # seabreeze.use('cseabreeze')
            # import seabreeze.spectrometers as sb
            # devices = sb.list_devices()
            # self.spec = sb.Spectrometer(devices[0])
            # self.gui_fftfilter.setValue(1.5)
            self.gui_inputcrop_left.setValue(650)
            self.gui_inputcrop_right.setValue(900)
            self.gui_threshold.setValue(3600)
            self.spectype = OceanOpticsSpectrometerWidget
            
        elif dsrc == "RGB Photonics":
            self.spectype = RGBSpectrometerWidget
           
        else: print("Whoops")
        
        if dsrc != "mock":
            self.spectrometer_widget = self.spectype()
        

    def get_spectrum(self):
        self.spectype.trigger()
        lambda_in   = self.spectrometer_widget.wavelengths
        f2fin       = self.spectrometer_widget.spectrum

        
        cropbox = np.array([self.gui_inputcrop_left.value(),self.gui_inputcrop_right.value() ])
        self.lambda_in, self.f2fin = crop_vector_to_axis(lambda_in, f2fin, cropbox)


        if self.gui_backgroundRM.isChecked():
            self.f2fin -= self.background
    
        if self.gui_threshold.value() > 0:
            self.f2fin = thresholded( self.f2fin, level = self.gui_threshold.value())

        if self.log_f2fin.shape[0] != self.f2fin.size:
            self.resetlogs2d()
            

    def setbg(self):
        self.background = self.f2fin  

    def setcal(self):
        self.calset = True
        self.cep_zero()
        #self.gui_targetcep.setValue( np.round(self.reference_position[0],0))
    
    def servoreset(self):
        self.homestage=True


    def process(self):
        """ input data FFT """
        self.klambda  = fourier.conj_axis(self.lambda_in)
        self.f2finFFT = fourier.trans(self.lambda_in, -1, self.f2fin, self.klambda)
        
        if self.gui_fftfilter.value() > 0:
            self.fftfilter = gaus(self.klambda,0,4,self.gui_fftfilter.value())
        else:
            self.fftfilter = np.ones(self.klambda.size)
        
        if self.calset or type(self.f2finFFT_cal) == int :
            self.f2finFFT_cal = self.f2finFFT
            self.f2fin_cal    = self.f2fin
            self.reference_position = moment(self.lambda_in, self.f2fin_cal, 1)
            xcorrReference    = np.abs( fourier.trans(self.klambda, 1,
                     self.f2finFFT_cal*self.fftfilter * np.conj( self.f2finFFT_cal*self.fftfilter ), self.lambda_in))
            if self.gui_fftfilter.value() > 0:
                self.f2fin_cal = np.abs(fourier.trans(self.klambda, 1,
                     self.f2finFFT_cal*self.fftfilter, self.lambda_in))
            self.PosReference = moment(self.lambda_in, xcorrReference, 1)
            self.calset = False 

            
        xcorrCurrent          = np.abs( fourier.trans(self.klambda, 1,  self.f2finFFT*self.fftfilter     * np.conj( self.f2finFFT_cal*self.fftfilter ), self.lambda_in))
        self.PosCurrent       = moment(self.lambda_in, xcorrCurrent, 1)
        if self.gui_fftfilter.value() > 0:
            self.f2fin = np.abs(fourier.trans(self.klambda, 1, self.f2finFFT*self.fftfilter, self.lambda_in))

        self.CEP_radians = self.PosCurrent - self.PosReference + self.reference_position
        self.PosCurrent = self.CEP_radians 
        
        
        
        
        
    def feedback(self):
        """ feedback either to mock, NIDAQ or to Arduino DAC """
        P = self.gui_P.value()
        I = self.gui_I.value()
        D = self.gui_D.value()
        
        N = 50;
        CEP_diffhist = - self.log_CEP_radians[-N:-1] + self.gui_targetcep.value() 
        time = np.arange(1, N)
        int_CEP_diffhist = np.trapz(CEP_diffhist)
        deriv_CEP_diffhist   = CEP_diffhist[-1] - CEP_diffhist[-2] #differentiate_matlab(CEP_diffhist); TODO
            
        control = P * CEP_diffhist[-1] + I * int_CEP_diffhist + D * deriv_CEP_diffhist
        
        if self.invertservo.isChecked():
            control *= -1
            
        if not self.calset:
            self.control_out = self.control_out + control
        
        if self.control_out > self.gui_servo_max.value():
            self.control_out = self.gui_servo_max.value()
        if self.control_out < self.gui_servo_min.value():
            self.control_out = self.gui_servo_min.value()
        if self.homestage or self.calset:
            self.control_out = self.gui_servo_middle.value()
        
        
        fb = self.feedbackmethod.currentText()
        if len(fb)>0:
            if fb == "mock":
                self.mock.gui_CEP.setValue(self.control_out/10)
            if fb == "NI DAQ card":
                fb = fb
            if fb == "Teensy":
                Vout_str = "%.0f" %  self.control_out
                self.ser.write( bytearray(Vout_str, 'ascii') ) 

    def autostepping(self):
        if self.gui_stepper_enable.isChecked():
            goodzone = (self.gui_servo_max.value() - self.gui_servo_min.value())/4
            if self.control_out >= self.gui_servo_max.value() - goodzone:
                #for n in range(5):
                self.stepper_p()
            if self.control_out <= self.gui_servo_min.value() + goodzone:
                #for n in range(5):
                self.stepper_m()
    
    def resetlogs1d(self):
        self.log_CEP_radians =  np.zeros(self.log_length,)
        self.log_targetCEP_radians =  np.zeros(self.log_length,)
        self.log_CEP_radians2 =  np.zeros(self.log_length,)
        self.log_servo  =  np.zeros(self.log_length,)
    
    def resetlogs2d(self):
        print("resetting logs 2d")
        self.log_f2fin = np.zeros((self.f2fin.size, self.log_length))
        print("log_f2fin now of shape: %i %i" % self.log_f2fin.shape )
        
    def logging(self):
        """ logging and writing logs to files etc """
        self.log_f2fin = np.roll(self.log_f2fin,-1)
        self.log_f2fin[:,-1] = self.f2fin
        
        self.log_CEP_radians = np.roll(self.log_CEP_radians,-1)
        self.log_CEP_radians[-1] = self.CEP_radians
        
        self.log_targetCEP_radians = np.roll(self.log_targetCEP_radians,-1) 
        self.log_targetCEP_radians[-1] = self.gui_targetcep.value()
 
        
        self.log_servo = np.roll(self.log_servo,-1)
        self.log_servo[-1] = self.control_out

    def logging_to_file(self):
        def none_to_empty(d):
            #convert "None"s in a dict (and sub-dicts) to empty arrays to be compatible with savemat
            for key1 in d.keys():
                if d[key1] is None:
                    d[key1] = []
                elif isinstance(d[key1],dict):
                    d[key1] = none_to_empty(d[key1])
            return d
            
        self.logging_to_file_count = -1
        #timestamp_txt = strftime("%a, %d %b %Y %H:%M:%S +0000", localtime())
        timestamp_unixepoch = time.time()
        t  = datetime.datetime.now()
        timestamp_txt  = t.strftime('%Y-%m-%d %H:%M:%S')
        
        print("logging_to_file: %s" % timestamp_txt)
        d = dict(lambda_nm            = self.lambda_in,
                log_f2f               = self.log_f2fin,
                log_CEP_radians       = self.log_CEP_radians,
                log_targetCEP_radians = self.log_targetCEP_radians, 
                log_servo             = self.log_servo,
                timestamp_txt         = timestamp_txt, 
                timestamp_unixepoch   = timestamp_unixepoch )
                   
        save_path = "C:\delaystab" 
        #fn = strftime("CEPlog_%Y%m%d__%H%M%S", localtime())
        fn = t.strftime('delaystab_log_%Y%m%d__%H%M%S')
        pth = os.path.join(save_path, fn)
        scipy.io.savemat(pth,none_to_empty(d),do_compression=True) 
        
        
    def plotting(self):
        if self.calset:
            self.plt_f2fin_calib.setData(self.lambda_in, self.f2fin)
            
        self.plt_f2fin.setData(x=self.lambda_in,y=self.f2fin)
        
        if self.gui_processing.isChecked():
            scale = 1/np.max(np.abs(self.f2finFFT))

            self.plt_f2fin_fft.setData(x = self.klambda,y =scale*np.abs(self.f2finFFT))
            self.plt_f2fin_fft_filter.setData( x = self.klambda, y =  self.fftfilter)
        

        
            self.plt1.linePosReference.setValue(self.reference_position)
            self.plt1.linePosCurrent.setValue(self.PosCurrent)
                
            self.plt_cep_log.setData(np.arange(0,self.log_length), self.log_CEP_radians )
            self.plt_target_log.setData(np.arange(0,self.log_length), self.log_targetCEP_radians ) 
    
            self.plt_servo_log.setData(np.arange(0,self.log_length), self.log_servo )
    
            self.plt5.setYRange(self.gui_servo_min.value(), self.gui_servo_max.value())
    
            CEPmean = np.mean(self.log_CEP_radians)
            if np.abs(CEPmean) < 0.001:
                CEPmean=0
            ldiff = CEPmean-self.reference_position
            self.info_CEPmean.setText("\u03bc = %.3f nm = %.3f nm (%.1f fs)" % (CEPmean, ldiff, ldiff/self.nm_per_fs),  )
            CEPrms = np.std(self.log_CEP_radians)
            self.info_CEPrms.setText( "\u03c3 = %.3f nm (%.1f fs)" % (CEPrms, CEPrms/self.nm_per_fs) )
    
            self.plt_f2fin_hist[self.nbuffer].setData(self.lambda_in, self.log_f2fin[:,-2])
            self.plt_f2fin_log.setImage( np.transpose( self.log_f2fin) )
            
            if self.control_out < self.gui_servo_max.value() and self.control_out > self.gui_servo_min.value():
                self.servoinfo.setText("servo ok: %.1f" % (self.control_out))
                self.servoinfo.setStyleSheet("color: green; font-size: 12pt")
            if self.control_out > self.gui_servo_max.value():
                self.servoinfo.setText("Warning: maximum reached")
                self.servoinfo.setStyleSheet("color: red; font-size: 12pt")
            if self.control_out < self.gui_servo_min.value():
                self.servoinfo.setText("Warning: maximum reached")
                self.servoinfo.setStyleSheet("color: red; font-size: 12pt")
            if self.homestage or self.calset:
                self.servoinfo.setText("servo reset ok")
            
            
    def plotlimits(self):
        self.plt1.setYRange(0, 10)
        self.plt2.setXRange(-1.2, 1.2)
        self.plt2.setYRange(0, 1)

    def ceppihalf_plus(self):
        #print("stepping CEP by + pi/2%s")
        self.gui_targetcep.setValue( self.gui_targetcep.value() + 0.5 )

    def ceppihalf_minus(self):
        #print("stepping CEP by - pi/2%s")
        self.gui_targetcep.setValue( self.gui_targetcep.value() - 0.5 )
    
    def cep_zero(self):
        self.gui_targetcep.setValue(np.round(self.reference_position, 3))

    def remotecontrol(self):
        """ check for requests in file """
        self.gui_targetcep.setValue( 1.1 )
        
    def stepper_p(self):
        txt = self.longrangestage.currentText()
        if len(txt)>0:
            print("moving with: %s" % (txt))
            if txt == "K Cube":self.kinesis_device.MoveJog(1,0)
            if txt == "T Cube":print("T Cube stepped")   
            if txt == "Arduino Stepper":
                for n in range(5):
                    self.ser_stepper.write( bytearray(str(2),'ascii') )
                print("stepper stepped") 
                
    def stepper_m(self):
        #self.ser_stepper.write( bytearray(str(2),'ascii') )
        txt = self.longrangestage.currentText()
        if len(txt)>0:
            print("moving with: %s" % (txt))
            if txt == "K Cube":
                self.kinesis_device.MoveJog(2,0) # minus = backwards
                print("Kinesis stepped")
            if txt == "T Cube":
                
                print("TCube stepped")   
            if txt == "Arduino Stepper":
                for n in range(5):
                    self.ser_stepper.write( bytearray(str(1),'ascii') )
                print("stepper stepped") 
        


    def longrangestage_changed(self):
        txt = self.longrangestage.currentText()
        if len(txt)>0:
            print("initialising long range stage method: %s" % (txt))
            if txt == "K Cube":
                import clr
                from System import Decimal #.NET Decimal class
                kinesis_path = 'C:/Program Files/Thorlabs/Kinesis'
                if not os.path.isdir(kinesis_path):
                    raise IOError('Thorlabs Kinesis folder not found in {0}. Installed Kinesis?'.format(kinesis_path))
                sys.path.append(kinesis_path)
                clr.AddReference('Thorlabs.MotionControl.TCube.DCServoCLI')
                clr.AddReference('Thorlabs.MotionControl.KCube.DCServoCLI')
                from Thorlabs.MotionControl.KCube.DCServoCLI import KCubeDCServo
                from Thorlabs.MotionControl.DeviceManagerCLI import DeviceManagerCLI as device_mgr
                from Thorlabs.MotionControl.DeviceManagerCLI import MoveTimeoutException
                from Thorlabs.MotionControl.GenericMotorCLI  import Settings as motor_settings
                device_mgr.BuildDeviceList()
                num_devs = device_mgr.GetDeviceListSize()
                dev_list = device_mgr.GetDeviceList()
                found_serials = [dev for dev in dev_list]
                self.kinesis_serial = found_serials[0]
                print("connecting to Stage with serial %s" % self.kinesis_serial)
                self.kinesis_device = KCubeDCServo.CreateKCubeDCServo(self.kinesis_serial)
                self.kinesis_device.Connect(self.kinesis_serial)
                self.kinesis_device.WaitForSettingsInitialized(5000)
                self.kinesis_motor_config = self.kinesis_device.GetMotorConfiguration(self.kinesis_serial)
                pos = Decimal.ToDouble(self.kinesis_device.Position)
                print("Stage is at pos = %.6f mm" % pos)
                step = 0.0100
                self.kinesis_device.SetJogStepSize(Decimal(step))
                print("Kinesis KCube ready")
            if txt == "T Cube":
                print("TCube ready")   
            if txt == "Arduino Stepper":
                import serial
                self.ser_stepper = serial.Serial("COM4", baudrate=9600, timeout=0.1)
                print("stepper ready") 

    def feedbackmethod_changed(self):
        fb = self.feedbackmethod.currentText()
        if len(fb)>0:
            print("initialising feedbackmethod: %s" % (fb))
            if fb == "mock f-to-2f":
                print("M")
            if fb == "NI DAQ card":
                fb=fb   
            if fb == "Teensy":
                print("Initialising Teensy")   
                import serial
                self.ser = serial.Serial("COM3", baudrate=9600, timeout=0.1)
                self.gui_P.setValue(20)
                self.gui_I.setValue(0.1)
                self.invertservo.setChecked(True)
                self.gui_servo_middle.setValue(2000)
                self.gui_servo_min.setValue(0)
                self.gui_servo_max.setValue(4095)
                
                
    def maxbufferlength_changed(self):
        for n in range(self.maxbufferlength):
            self.plt_f2fin_hist[n].setData([], [])

    def set_integrationtime(self):
        int_microsec = self.gui_integration_ms.value() * 1e3
        self.spec.integration_time_micros( int_microsec )
        
    
    def calibration(self):
        #import time
        self.timer.stop()
        self.btn.setText('Start Loop')
        self.homestage = True
        N = 10 # servo steps
        M = 6 # measurements per servo step
        self.calibrationdata_servo   = np.zeros([N,1])
        self.calibrationdata_lambda0 = np.zeros([N,M])
        print("calibration of time delay:")
        for n in range(N):    
            min = self.gui_servo_min.value()
            max = self.gui_servo_max.value()
            stepsize = (max-min)/(N-1)
            servoval = min+n*stepsize
            self.gui_servo_middle.setValue(servoval)
            self.calibrationdata_servo[n] = servoval
            self.mainloop()
            for m in range(M):
                self.mainloop()

                self.calibrationdata_lambda0[n,m] = self.PosCurrent
                
            calibration_lambda0this = np.mean(self.calibrationdata_lambda0[n,:])

            print("calibration: %02d/%i, %.2f, %.1f nm" % (n+1,N,servoval,calibration_lambda0this ))

        
        print(self.calibrationdata_servo)
        print(self.calibrationdata_lambda0)
        self.calibration_fit = np.polyfit(self.calibrationdata_servo[:,0], np.mean(self.calibrationdata_lambda0,1), 1)
        print("fit: %.6f nm/servoval" % self.calibration_fit[0] )

def main():
    app = QtGui.QApplication(sys.argv)
    ex = delaystab()
    sys.exit(app.exec_())


if __name__ == '__main__':
    app = QtGui.QApplication(sys.argv)
    ex = delaystab()
    app.exec_()
