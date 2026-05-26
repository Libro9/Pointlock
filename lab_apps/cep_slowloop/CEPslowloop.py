#!/usr/bin/python
# -*- coding: utf-8 -*-

"""
CEP slowloop feedback program

author: Tobias Witting
version history:
2016-04-21: TW created this
"""

import sys,os
#from time import localtime, strftime
import time as time1
import datetime
from PyQt5 import QtGui, QtWidgets, QtCore
import numpy as np
import pyqtgraph as pg
#import pyqtgraph.opengl as gl
#import time
from pyqtgraph.ptime import time
import fourier
from mathx import abs_sqd
#import twtools
from twtools import *
import scipy.io
import glob

pg.setConfigOption('background', 'k')
pg.setConfigOption('foreground', 'w')

class CEPslowloop(QtGui.QWidget):
    
    def __init__(self):
        super(CEPslowloop, self).__init__()
        self.initUI()

    def initUI(self):
        self.log_length = 500
        self.maxbufferlength = 100
        
        hbmain = QtGui.QHBoxLayout()
        
        vb = QtGui.QVBoxLayout()
        vbhb = QtGui.QHBoxLayout()
        #vbhb.addStretch(2)
        self.plt1 = pg.PlotWidget()#title = "f-to-2f interferogram")
        self.plt1.setLabel('left', "f-to-2f interferogram")
        self.plt1.setLabel('bottom', "lambda")
        self.plt1.showGrid(x=True, y=True)
        self.plt_f2fin_calib     = self.plt1.plot(pen=pg.mkPen('r', width=4)) #, style=QtCore.Qt.DotLine) ) #, style=QtCore.Qt.DashLine)  )
        #self.plt_f2fin_hist=
        #for n in range(10):
        #plt_f2fin_hist[0]      = self.plt1.plot(pen=pg.mkPen(color=(200, 200, 200), width=1))
        #plt_f2fin_hist[1]      = self.plt1.plot(pen=pg.mkPen(color=(200, 200, 200), width=1))
        def makeplt(n):
            #print("n %i" % n)
            p = self.plt1.plot(pen=pg.mkPen(color=(150, 150, 150), width=1))
            return p
        self.plt_f2fin_hist = [makeplt(n) for n in range(self.maxbufferlength)]
        
        self.plt_f2fin           = self.plt1.plot(pen=pg.mkPen('w', width=2))
        #self.plt_f2fin_filtered  = self.plt1.plot(pen='g')
        #self.plt_f2fin_phase     = self.plt1.plot(pen='g') #, style=QtCore.Qt.DashLine)
        #self.plt_f2fin_ceplambdaline = pg.InfiniteLine(angle=90, movable=True)
        #self.plt_f2fin_ceplambdaline.setValue(590)
        #self.plt1.addItem(self.plt_f2fin_ceplambdaline)
                
        self.plt2 = pg.PlotWidget()#title = "f-to-2f interferogram FFT")
        self.plt2.setLabel('left', "f-to-2f interferogram FFT")
        self.plt2.setLabel('bottom', "k lambda")
        self.plt2.showGrid(x=True, y=True)
        self.plt_f2fin_fft = self.plt2.plot(pen=pg.mkPen('w', width=1))
        #self.plt_f2fin_fft_filter = self.plt2.plot(pen='w')
        #self.plt_f2fin_fft_filt   = self.plt2.plot(pen='g')
        #self.plt_f2fin_fft_filterrect = pg.LinearRegionItem([0.4, 0.65], bounds=[0,100], movable=True)
        #self.plt2.addItem(self.plt_f2fin_fft_filterrect)
        self.plt2.cepline = pg.InfiniteLine(angle=90, movable=True)
        self.plt2.cepline.setValue(0.55)
        self.plt2.addItem(self.plt2.cepline)
        
        #splitter = QtGui.QSplitter(QtCore.Qt.Horizontal)
        #splitter.addWidget(self.plt1)
        #splitter.addWidget(self.plt2)
        #splitter.setStretchFactor(1, 1)
        #splitter.setSizes([125, 150])
        #vbhb.addWidget(splitter)
        
        #self.plt3 = pg.ImageView()
        #image()#title = "f-to-2f interferogram history")
        #self.plt3.setLabel('left', "lambda")
        #self.plt3.setLabel('bottom', "time")
        #self.plt3.showGrid(x=True, y=True)
        # self.plt_f2fin_log = self.plt3.plot(pen='r')
        #self.plt_f2fin_log = pg.ImageView()
        #self.plt_f2fin_log.show()
        self.plt3 = pg.PlotWidget()
        self.plt_f2fin_log = pg.ImageItem(np.random.normal(size=(50,50)))
        #z = pg.gaussianFilter(np.random.normal(size=(50,50)), (1,1))
        #p = gl.GLSurfacePlotItem(z=z, shader='shaded', color=(0.5, 0.5, 1, 1))
        self.plt3.addItem( self.plt_f2fin_log )
        
        
        self.plt4 = pg.PlotWidget() #title = "CEP history")
        self.plt4.setLabel('left', "CEP (pi rad)")
        self.plt4.setLabel('bottom', "time")
        self.plt4.showGrid(x=True, y=True)
        self.plt_target_log  = self.plt4.plot(pen=pg.mkPen('g', width=3))
        self.plt_cep_log  = self.plt4.plot(pen=pg.mkPen('w', width=1))
        #self.plt_cep_log2 = self.plt4.plot(pen='g')
        #self.CEPinfoonplot = pg.TextItem(text='huhu', color='g')
        #self.plt4.addWidget(self.CEPinfoonplot)
        
        self.plt5 = pg.PlotWidget()#title = "servo history")
        self.plt5.setLabel('left', "servo out")
        self.plt5.setLabel('bottom', "time")
        self.plt5.showGrid(x=True, y=True)
        self.plt_servo_log  = self.plt5.plot(pen='y')
        
        vbhb.addWidget(self.plt1)
        vbhb.addWidget(self.plt2)
        
        vb.addLayout(vbhb)
        vb.addWidget(self.plt3)
        vb.addWidget(self.plt4)
        vb.addWidget(self.plt5)
        
        hbmain.addLayout(vb)
              
        vb = QtGui.QVBoxLayout()
        #vbhb = QtGui.QHBoxLayout()
         
        self.btn = QtGui.QPushButton('Single', self)
        self.btn.clicked.connect(self.mainloop)
        vb.addWidget(self.btn)
      
        self.btn = QtGui.QPushButton('Start Loop', self)
        self.btn.clicked.connect(self.mainloop_start_stop)
        vb.addWidget(self.btn)
        
        #self.quit = QtGui.QPushButton('Quit', self)
        #self.quit.clicked.connect(self.close)
        #vbhb.addWidget(self.quit)

        vb.addLayout(vbhb)
        
        self.FPSinfo = QtGui.QLabel('FPS = 999.9', self)
        vb.addWidget(self.FPSinfo)
        
        self.gui_processing = QtGui.QCheckBox('processing', self, checkable = True, checked = True)
        vb.addWidget(self.gui_processing)
        
        
        
        
        #self.plottinglive = QtGui.QCheckBox('plotting live', self, checkable = True, checked = True)
        self.plottingselect = QtGui.QComboBox(self)
        self.plottingselect.addItem("plot every")
        self.plottingselect.addItem("plot every 10")
        self.plottingselect.addItem("plotting off")
        self.plottingselect.setCurrentIndex(1)
        vb.addWidget(self.plottingselect)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('buffer N:', self)
        vbhb.addWidget(l)
        self.gui_bufferlength = pg.SpinBox(value=30, step=10, bounds=[0, self.maxbufferlength])
        self.gui_bufferlength.valueChanged.connect(self.maxbufferlength_changed)
        vbhb.addWidget(self.gui_bufferlength)
        vb.addLayout(vbhb)
        
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('Data source:', self)
        vbhb.addWidget(l)
        self.datasource = QtGui.QComboBox(self)
        self.datasource.addItem("")
        self.datasource.addItem("mock f-to-2f")
        self.datasource.addItem("Thorlabs CCS")
        self.datasource.addItem("Ocean Optics")
        self.datasource.addItem("RGB Photonics")
        self.datasource.activated.connect(self.datasource_changed)
        vbhb.addWidget(self.datasource)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('int (ms):', self)
        self.gui_integration_ms = pg.SpinBox(value= 10, step=1, bounds=[0, None])
        self.gui_integration_ms.valueChanged.connect(self.set_integrationtime)
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_integration_ms)
        l = QtGui.QLabel('ave:', self)
        vbhb.addWidget(l)
        self.gui_bufferlength = pg.SpinBox(value = 1, step = 1, bounds=[1, self.maxbufferlength])
        self.gui_bufferlength.valueChanged.connect(self.maxbufferlength_changed)
        vbhb.addWidget(self.gui_bufferlength)
        vb.addLayout(vbhb)
        
        
        
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('crop:', self)
        self.gui_inputcrop_left = pg.SpinBox(value=540, step=1, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_inputcrop_left)
        #vb.addLayout(vbhb)
        
        #vbhb = QtGui.QHBoxLayout()
        #l = QtGui.QLabel('crop right:', self)
        self.gui_inputcrop_right = pg.SpinBox(value=620, step=1, bounds=[0, None])
        #vbhb.addWidget(l)
        vbhb.addWidget(self.gui_inputcrop_right)
        vb.addLayout(vbhb)
        
        self.gui_inputgaussian = QtGui.QCheckBox('gaussian filter', self, checkable = True, checked = False)
        vb.addWidget(self.gui_inputgaussian)
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        
        
        
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        self.gui_setcal = QtGui.QCheckBox('set calibration phase', self, checkable = True, checked = True)
        self.gui_setcal.setStyleSheet("color: red; font-size: 12pt")
        vb.addWidget(self.gui_setcal)

        
        l = QtGui.QLabel('Target CEP (\u03C0 rad):', self)
        l.setStyleSheet("color: green; font-size: 12pt")
        vb.addWidget(l)
        
        vbhb = QtGui.QHBoxLayout()
        vbhbvb = QtGui.QVBoxLayout()
        self.gui_targetcep = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        self.gui_targetcep.setMinimumHeight(50)
        self.gui_targetcep.setMinimumWidth(30)
        self.gui_targetcep.setStyleSheet("background-color: green; font-size: 14pt; color: white")
        vbhbvb.addWidget(self.gui_targetcep)
        spacer = QtGui.QLabel('   ', self)
        vbhbvb.addWidget(spacer)
        spacer = QtGui.QLabel('   ', self)
        vbhbvb.addWidget(spacer)
        vbhb.addLayout(vbhbvb)
        
        vbhbvb = QtGui.QVBoxLayout()
        pl = QtGui.QPushButton('+\u03C0/2', self)
        pl.clicked.connect( self.ceppihalf_plus )
        ze = QtGui.QPushButton('=0', self)
        ze.clicked.connect( self.cep_zero )
        mi = QtGui.QPushButton('-\u03C0/2', self)
        mi.clicked.connect( self.ceppihalf_minus )
        pl.setMinimumWidth(45)
        mi.setMinimumWidth(45)
        pl.setMinimumHeight(40)
        mi.setMinimumHeight(40)
        pl.setStyleSheet("background-color: green; font-size: 12pt; color: white")
        mi.setStyleSheet("background-color: green; font-size: 12pt; color: white")
        ze.setStyleSheet("background-color: green; font-size: 12pt; color: white")
        vbhbvb.addWidget(pl)
        #vbhbvb.addWidget(ze)
        vbhbvb.addWidget(mi)
        
        vbhb.addLayout(vbhbvb)
        
        ze.setMinimumHeight(50)
        ze.setMinimumWidth(30)
        vbhb.addWidget(ze)
        vb.addLayout(vbhb)
        
        self.gui_allowremote = QtGui.QCheckBox('allow remote control', self, checkable = True, checked = False)
        self.gui_allowremote.setStyleSheet("color: green; font-size: 12pt")
        vb.addWidget(self.gui_allowremote)
        
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        stats = QtGui.QLabel(                '--- CEP statistics: ---------------------------------------', self)
        vb.addWidget(stats)
        self.info_CEPmean = QtGui.QLabel(    '\u03bc = 00.00 \u03C0 rad ', self)
        vb.addWidget(self.info_CEPmean)
        self.info_CEPrms = QtGui.QLabel(     '\u03c3 = 000 mrad', self)
        vb.addWidget(self.info_CEPrms)
        self.info_CEPrms1shot = QtGui.QLabel('1 shot rms = 000 mrad:', self)
        vb.addWidget(self.info_CEPrms1shot)

        self.info_CEPmean.setStyleSheet( "font-size: 14pt" )
        self.info_CEPrms.setStyleSheet(  "font-size: 14pt" )
       
        
        
        
        
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        #self.gui_feedback = QtGui.QCheckBox('feedback', self, checkable = True, checked = True)
        #self.gui_feedback.setStyleSheet("background-color: yellow; font-size: 12pt")
        #vb.addWidget(self.gui_feedback)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('feedback to:', self)
        l.setStyleSheet("background-color: yellow")#; font-size: 10pt")
        vbhb.addWidget(l)
        self.feedbackmethod = QtGui.QComboBox(self)
        self.feedbackmethod.addItem("")
        self.feedbackmethod.addItem("mock f-to-2f")
        self.feedbackmethod.addItem("NI DAQ card")
        self.feedbackmethod.addItem("Teensy")
        self.feedbackmethod.activated.connect(self.feedbackmethod_changed)
        vbhb.addWidget(self.feedbackmethod)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('P:', self)
        vbhb.addWidget(l)
        self.gui_P = pg.SpinBox(value=1, step=0.1, bounds=[0, None])
        vbhb.addWidget(self.gui_P)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('I:', self)
        vbhb.addWidget(l)
        self.gui_I = pg.SpinBox(value=0, step=0.1, bounds=[0, None])
        vbhb.addWidget(self.gui_I)
        vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('D:', self)
        vbhb.addWidget(l)
        self.gui_D = pg.SpinBox(value=0, step=0.1, bounds=[0, None])
        vbhb.addWidget(self.gui_D)
        vb.addLayout(vbhb)
        
        self.invertservo = QtGui.QCheckBox('invert PID', self, checkable = True, checked = False)
        vb.addWidget(self.invertservo)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('servo min:', self)
        self.gui_servo_min = pg.SpinBox(value=0, step=0.5, bounds=[None, None])
        self.gui_servo_min.setMinimumWidth(20)
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_servo_min)
        #vb.addLayout(vbhb)
        
        #vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('max:', self)
        self.gui_servo_max = pg.SpinBox(value=4.2, step=0.5, bounds=[None, None])
        self.gui_servo_max.setMinimumWidth(20)
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_servo_max)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('middle:', self)
        self.gui_servo_middle = pg.SpinBox(value=2.5, step=1, bounds=[None, None])
        #self.invertservo = QtGui.QCheckBox('invert', self, checkable = True, checked = False)
        self.resetservo = QtGui.QCheckBox('reset', self, checkable = True, checked = False)
        self.resetservo.setStyleSheet("background-color: yellow")
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_servo_middle)
        #vbhb.addWidget(self.invertservo)
        vbhb.addWidget(self.resetservo)
        vb.addLayout(vbhb)
        
        
        #self.btnresetservo = QtGui.QPushButton('reset servo', self)
        #self.btnresetservo.clicked.connect(self.resetservo)
        #self.btnresetservo.setStyleSheet("background-color: yellow; font-size: 12pt")
        #vb.addWidget(self.btnresetservo)
      
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        self.gui_logging_to_file = QtGui.QCheckBox('log data to file', self, checkable = True, checked = False)
        self.gui_logging_to_file.setStyleSheet("font-size: 12pt")
        vb.addWidget(self.gui_logging_to_file)
        
        
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)

        
        hbmain.addLayout(vb)
        #vb.setMinimumWidth(100)
        self.setLayout(hbmain)
       
        
        self.setGeometry(800, 40, 1100, 700)
        self.setWindowTitle('CEPslowloop')
        #self.setStyleSheet("background-color: grey; font-size: 16pt; font-weight: bold; color: white")
        #self.setStyleSheet("font-size: 14pt")
        
        
        
        
        
        
        self.show() # normal window
        #self.showFullScreen()# fullscreen window
        
        #self.timer = QtCore.QBasicTimer()
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.mainloop)
        #self.timer.start(0)
        
        #self.mainloop_start_stop() # start the timer loop
        
        
        self.control_out = 0
        
        self.datasource.setCurrentIndex(0)
        self.datasource_changed()
        
        self.feedbackmethod.setCurrentIndex(0)
        self.feedbackmethod_changed()
        
        self.plotlimits()
        self.resetlogs1d()
        self.f2fin = np.zeros(10)
        self.resetlogs2d()
        self.nbuffer = -1
        self.fps_lastTime = time()
        self.fps = None
        self.nbuffer = -1
        self.plotcount = -1
        self.logging_to_file_count = -1
        #self.mainloop()             
        #self.mainloop()  

                
    def mainloop(self): # this is the main loop
        self.nbuffer += 1
        if self.nbuffer >= self.gui_bufferlength.value():
            self.nbuffer = -1
            
        self.get_spectrum()

        if self.gui_processing.isChecked():
            self.process()

            if self.gui_setcal.isChecked():
                self.gui_targetcep.setValue(0)
                
            if self.gui_allowremote.isChecked():
                self.remotecontrol()
                
            #if self.gui_feedback.isChecked(): # and not self.gui_setcal.isChecked():
            self.feedback()
           
            self.logging()
        
        pt = self.plottingselect.currentIndex()
        if pt == 0: #"plot every":
            self.plotcount = 10
        if pt == 1: #"plot every 10":
            self.plotcount += 1
        if pt == 2: #"plotting off":
            self.plotcount = 0
            
        if self.plotcount >= 10:
            self.plotcount = 0
            self.plotting()

        if self.gui_logging_to_file.isChecked():
            self.logging_to_file_count += 1
            if self.logging_to_file_count >= self.log_length:
                self.logging_to_file()
            
        self.FPScounter()
        QtGui.QApplication.processEvents()
            
    def mainloop_start_stop(self):
        if self.timer.isActive():
            self.timer.stop()
            self.btn.setText('Start Loop')
        else:
            self.fps_lastTime = time()
            self.fps = None
            self.nbuffer = -1
            self.plotcount = -1
            self.timer.start(0)
            self.btn.setText('Stop Loop')
        
    def FPScounter(self):
        now = time()
        dt = now - self.fps_lastTime
        self.fps_lastTime = now
        if self.fps is None:
            self.fps = 1.0/dt
        else:
            #s = np.clip(dt*3., 0, 1)
            #self.fps = self.fps * (1-s) + (1.0/dt) * s
            self.fps = self.fps *0.99 + 0.01* 1.0/dt # bit of averaging can't hurt
        self.FPSinfo.setText("FPS = %.0f" % (self.fps))
        
    def get_spectrum(self):
        # self.lambda_in = np.linspace(500,1000,num=500)
        # self.f2fin = abs_sqd(np.exp(-0.5*((self.lambda_in-800)/100)**4) * np.cos(self.lambda_in*0.10) + 1/100 * np.random.standard_normal(self.lambda_in.shape))
        dsrc = self.datasource.currentText()
        if dsrc == "mock f-to-2f":
            self.mock.mainloop()
            lambda_in1 = self.mock.lambda_lin
            f2fin1     = self.mock.f_to_2f_lambdalin
        if dsrc == "Ocean Optics":
            lambda_in1  = self.spec.wavelengths()
            f2fin1      = self.spec.intensities()
            #Fin      = self.spec.intensities(correct_dark_counts=True, correct_nonlinearity=True)
            #dlambda1 = lambda_in1[1] - lambda_in1[0]
            #dlambda2 = lambda_in1[100] - lambda_in1[99]
            #print("dlambda = %.4f  %.4f" % (dlambda1, dlambda2))
        
        cropbox = np.array([self.gui_inputcrop_left.value(),self.gui_inputcrop_right.value() ])
        self.lambda_in, self.f2fin = crop_vector_to_axis(lambda_in1, f2fin1, cropbox)

        if self.gui_inputgaussian.isChecked():
            x0 = np.mean(cropbox)
            wi = 0.6*( np.max(cropbox) - np.min(cropbox) )
            self.f2fin = self.f2fin * mygauss(self.lambda_in-x0,fwhm=wi,power=4)

        if self.gui_setcal.isChecked():
            self.plt_f2fin_calib.setData(self.lambda_in, self.f2fin)
        
        if self.log_f2fin.shape[0] != self.f2fin.size:
            self.resetlogs2d()
            
        #print("test = %i" % self.f2fin.shape)
        #print("log_f2fin = %i %i" % self.log_f2fin.shape)
        
        # self.log_f2fin = np.roll(self.log_f2fin,-1)
        # self.log_f2fin[:,-1] = self.f2fin

    def process(self):
        """ input data FFT """
        self.klambda  = fourier.conj_axis(self.lambda_in)
        self.f2finFFT = fourier.trans(self.lambda_in, -1, self.f2fin, self.klambda)
        
        
        if self.gui_setcal.isChecked() or self.f2finFFT_cal.size != self.f2finFFT.size :
            self.f2finFFT_cal = self.f2finFFT
            
        self.f2finFFT = self.f2finFFT * np.exp(-1j * self.gui_targetcep.value() * np.pi)
        
        
        
        if False:
            reg = self.plt_f2fin_fft_filterrect.getRegion()
            x0 = np.mean(reg)
            wi = reg[1] - reg[0]
            self.fftfilter = mygauss(self.klambda - x0, fwhm=wi,power=4)
            self.f2finFFT_filt = self.f2finFFT * self.fftfilter
            self.f2fin_filtered = fourier.trans(self.klambda, 1, self.f2finFFT_filt, self.lambda_in  )
            if self.gui_setcal.isChecked() or self.f2fin_filtered_cal.size != self.f2fin_filtered.size :
                self.f2fin_filtered_cal = self.f2fin_filtered
            self.phase = np.angle( self.f2fin_filtered * np.conj(self.f2fin_filtered_cal) )
            self.ceplambda = self.plt_f2fin_ceplambdaline.value()
            self.CEP_radians =  np.interp(self.ceplambda, self.lambda_in, self.phase )
        else:
            x0 = self.plt2.cepline.value()
            self.CEP_radians = np.interp(x0, self.klambda, np.angle( self.f2finFFT * np.conj(self.f2finFFT_cal) ) ) 
        
        
        self.CEP_radians  = self.CEP_radians  + self.gui_targetcep.value() * np.pi
        #self.CEP_radians2 = self.CEP_radians2 + self.gui_targetcep.value() * np.pi
        
        # self.log_CEP_radians = np.roll(self.log_CEP_radians,-1)
        # self.log_CEP_radians[-1] = self.CEP_radians
        
        #self.log_CEP_radians2 = np.roll(self.log_CEP_radians2,-1)
        #self.log_CEP_radians2[-1] = self.CEP_radians2
        
        
    def feedback(self):
        """ feedback either to mock or to NIDAQ or to Arduino DAC """
        P = self.gui_P.value()/100
        I = self.gui_I.value()/10000
        D = self.gui_D.value()/100
        
        # self.log_targetCEP_radians = np.roll(self.log_targetCEP_radians,-1) 
        # self.log_targetCEP_radians[-1] = self.gui_targetcep.value() * np.pi
        # 
        
        N = 50;
        CEP_diffhist = - self.log_CEP_radians[-N:-1] + self.gui_targetcep.value() * np.pi
        time = np.arange(1, N)
        int_CEP_diffhist = np.trapz(CEP_diffhist)
        deriv_CEP_diffhist   = CEP_diffhist[-1] - CEP_diffhist[-2] #differentiate_matlab(CEP_diffhist); TODO
            
        control = P * CEP_diffhist[-1] + I * int_CEP_diffhist + D * deriv_CEP_diffhist
        
        if self.invertservo.isChecked():
            control *= -1
            
        if not self.gui_setcal.isChecked():
            self.control_out = self.control_out + control
        
        if self.control_out > self.gui_servo_max.value() or self.control_out < self.gui_servo_min.value() or self.resetservo.isChecked():
            self.control_out = self.gui_servo_middle.value()
        
        
        
        
        
        fb = self.feedbackmethod.currentText()
        if len(fb)>0:
            if fb == "mock f-to-2f":
                self.mock.gui_CEP.setValue(self.control_out)
            if fb == "NI DAQ card":
                print("NI shit")   
            if fb == "Teensy":
                #Vout = round(self.control_out*1000.0)
                #print("control out = %.1f / %.1f" % (self.control_out, Vout))
                #self.ser.write( bytearray(str(Vout),'ascii') ) 
                #Vout = round( self.control_out * 1000.0)
                #Vout_str = "%.0f" %  (self.control_out * 1000.0)
                Vout_str = "%.0f" %  self.control_out
                self.ser.write( bytearray(Vout_str, 'ascii') ) 
    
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
        """ loggin and writing logs to files etc """
        self.log_f2fin = np.roll(self.log_f2fin,-1)
        self.log_f2fin[:,-1] = self.f2fin
        
        self.log_CEP_radians = np.roll(self.log_CEP_radians,-1)
        self.log_CEP_radians[-1] = self.CEP_radians
        
        self.log_targetCEP_radians = np.roll(self.log_targetCEP_radians,-1) 
        self.log_targetCEP_radians[-1] = self.gui_targetcep.value() * np.pi
 
        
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
        timestamp_unixepoch = time1.time()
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
                   
        save_path = "C:\CEPlog" 
        #fn = strftime("CEPlog_%Y%m%d__%H%M%S", localtime())
        fn = t.strftime('CEPlog_%Y%m%d__%H%M%S')
        pth = os.path.join(save_path, fn)
        scipy.io.savemat(pth,none_to_empty(d),do_compression=True) 
        
        
    def plotting(self):
        self.plt_f2fin.setData(            x = self.lambda_in, y = self.f2fin)
        scale = 1/np.max(np.abs(self.f2finFFT))
        #self.plt_f2fin_fft.setData(        x = self.klambda, y = np.log10( scale * np.abs(self.f2finFFT) ) )
        self.plt_f2fin_fft.setData(        x = self.klambda, y =  scale * np.abs(self.f2finFFT)  )
        #self.plt_f2fin_fft_filter.setData( x = self.klambda, y = self.fftfilter)
        #self.plt_f2fin_fft_filt.setData(   x = self.klambda, y = np.log10( scale * np.abs(self.f2finFFT_filt) ) )

        #self.plt_f2fin_filtered.setData(   x = self.lambda_in, y = 4*np.abs(self.f2fin_filtered) )
        #self.plt_f2fin_phase.setData(      x = self.lambda_in, y = self.phase/np.pi )
            
        #self.plt_f2fin_ceplambda.setData(  x = self.gui_ceplambda.value() * np.array([1,1]), y = np.array([0,100]) )
        #self.takecepatlambdainfo.setText("%.0f nm" % self.ceplambda)
            
        self.plt_cep_log.setData(np.arange(0,self.log_length), self.log_CEP_radians/np.pi )
        #self.plt_cep_log2.setData(np.arange(0,self.log_length), self.log_CEP_radians2/np.pi )
        self.plt_target_log.setData(np.arange(0,self.log_length), self.log_targetCEP_radians / np.pi) 

        #self.plt4.setYRange(self.gui_targetcep.value()-0.5, self.gui_targetcep.value()+0.5)
        self.plt4.setYRange( np.min(self.log_targetCEP_radians/np.pi)-0.5, np.max(self.log_targetCEP_radians/np.pi)+0.5)

        self.plt_servo_log.setData(np.arange(0,self.log_length), self.log_servo )

        self.plt5.setYRange(self.gui_servo_min.value(), self.gui_servo_max.value())

        #self.plt4.setTitle("mean CEP = %.1f pi rad" % np.mean(self.log_CEP_radians/np.pi) )
        CEPmean = np.mean(self.log_CEP_radians/np.pi)
        if np.abs(CEPmean) < 0.001:
            CEPmean=0
        self.info_CEPmean.setText("\u03bc = %.2f \u03C0 rad" % CEPmean )
        CEPrms = np.std(self.log_CEP_radians)
        self.info_CEPrms.setText( "\u03c3 = %.0f mrad (%.3f \u03C0)" % (1000*CEPrms, CEPrms/np.pi ) )
        #print("rms = %.6f mrad" % (1000*np.std(self.log_CEP_radians)) )
            
        #for n in range(len(self.plt_f2fin_hist)):
        #    self.plt_f2fin_hist[n].setData(self.lambda_in, self.log_f2fin[:,-n-1])
        self.plt_f2fin_hist[self.nbuffer].setData(self.lambda_in, self.log_f2fin[:,-2])

        self.plt_f2fin_log.setImage( np.transpose( self.log_f2fin) )
            
    def plotlimits(self):
        self.plt1.setYRange(0, 10)
        
        self.plt2.setXRange(0, 1.2)
        self.plt2.setYRange(0, 1)

    def ceppihalf_plus(self):
        #print("stepping CEP by + pi/2%s")
        self.gui_targetcep.setValue( self.gui_targetcep.value() + 0.5 )

    def ceppihalf_minus(self):
        #print("stepping CEP by - pi/2%s")
        self.gui_targetcep.setValue( self.gui_targetcep.value() - 0.5 )
    
    def cep_zero(self):
        self.gui_targetcep.setValue( 0 )

    def remotecontrol(self):
        """ check for requests in file """
        #tmp = glob.glob('/home/witting/CEPlog/cep_request*')[0]
        tmp = glob.glob('C:/CEPlog/cep_request*')[0]
        newtarget = float( tmp[-6:-1] )
        self.gui_targetcep.setValue( newtarget )
        
    
    def datasource_changed(self):
        dsrc = self.datasource.currentText()
        if len(dsrc)>0:
            print("initialising datasource: %s" % (dsrc))
            if dsrc == "mock f-to-2f":
                print("M")
                #from CEPslowloop_mockf2f import CEPslowloop_mockf2f
                from lab_apps.cep_slowloop.CEPslowloop_mockf2f import CEPslowloop_mockf2f
                self.mock = CEPslowloop_mockf2f()
                self.mock.plottinglive.setChecked(False)
                
            if dsrc == "Thorlabs CCS":
                print("T")   
            if dsrc == "Ocean Optics":
                import seabreeze
                seabreeze.use('cseabreeze')
                import seabreeze.spectrometers as sb
                devices = sb.list_devices()
                self.spec = sb.Spectrometer(devices[0])
                
            if dsrc == "RGB Photonics":
                print("R")


    def feedbackmethod_changed(self):
        fb = self.feedbackmethod.currentText()
        if len(fb)>0:
            print("initialising feedbackmethod: %s" % (fb))
            if fb == "mock f-to-2f":
                print("M")
            if fb == "NI DAQ card":
                print("NI shit")   
            if fb == "Teensy":
                print("Initialising Teensy")   
                import serial
                self.ser = serial.Serial("COM6", baudrate=9600, timeout=0.1)
                #self.gui_P.setValue(90)
                #self.gui_I.setValue(0.2)
                #self.invertservo.setChecked(True)
                self.gui_servo_middle.setValue(2000)
                self.gui_servo_middle.setSingleStep(10)
                self.gui_servo_middle.setMinimum(0)
                self.gui_servo_middle.setMaximum(4095)
                self.gui_servo_min.setValue(0)
                self.gui_servo_max.setValue(4095)

    def maxbufferlength_changed(self):
        for n in range(self.maxbufferlength):
            self.plt_f2fin_hist[n].setData([], [])

    def set_integrationtime(self):
        int_microsec = self.gui_integration_ms.value() * 1e3
        self.spec.integration_time_micros( int_microsec )
        
    
        
        
        
def main():
    app = QtGui.QApplication(sys.argv)
    ex = CEPslowloop()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()   
