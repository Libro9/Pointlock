#!/usr/bin/python
# -*- coding: utf-8 -*-

"""
CEP slowloop mock 2-to-2f interferometer
this is for testing the CEP slowloop feedback program

author: Tobias Witting
version history:
2016-04-20: TW created this
"""

import sys
from PyQt5 import QtGui, QtWidgets, QtCore
import numpy as np
import pyqtgraph as pg
#import time
from pyqtgraph.ptime import time
import fourier
from mathx import abs_sqd
#import twtools
from twtools import *

class CEPslowloop_mockf2f(QtGui.QWidget):
    
    def __init__(self):
        super(CEPslowloop_mockf2f, self).__init__()
        self.initUI()

    def initUI(self):
        hbmain = QtGui.QHBoxLayout()
        vb = QtGui.QVBoxLayout()
        
        grid_layout = QtGui.QGridLayout()
        
        self.plt1 = pg.PlotWidget(title = "|E(&omega;)|<sup>2</sup>")
        self.plt1.setLabel('left', "")
        self.plt1.showGrid(x=True, y=True)
        # self.plt1.setTitle("|E(&omega;)|<sup>2</sup>")
        self.plt1.setLabel('bottom', "\omega")
        self.plt_Eomega = self.plt1.plot(pen='r')
        #data = np.random.normal(size=(self.ADC_Nsamples,))
        #self.plt_Eomega.setData(x=data,y=data+500)
                
        self.plt2 = pg.PlotWidget()
        self.plt2.setLabel('left', "|E(t)|^2, real[E(t)]")
        self.plt2.setTitle("|E(t)|^2, real[E(t)]")
        self.plt2.setLabel('bottom', "t (fs)")
        self.plt2.showGrid(x=True, y=True)
        #self.plt2.setYLink(self.plt11)
        self.plt_Et_real = self.plt2.plot(pen='r')
        self.plt_Et_abs  = self.plt2.plot(pen='g')
        
        self.plt3 = pg.PlotWidget()
        self.plt3.showGrid(x=True, y=True)
        self.plt3.setLabel('left', "SHG |E(\omega)|^2")
        self.plt3.setTitle("SHG |E(\omega)|^2")
        self.plt3.setLabel('bottom', "\omega (rad/fs)")
        self.plt_SHGEomega = self.plt3.plot(pen='b')
        
        self.plt4 = pg.PlotWidget()
        self.plt4.showGrid(x=True, y=True)
        self.plt4.setTitle("f-to-2f interferogram")
        self.plt4.setLabel('left', "|E(\omega)|^2")
        self.plt4.setLabel('bottom', "\omega (rad/fs)")
        self.plt_Ew_f2f = self.plt4.plot(pen='b')
        
        
        
        self.plt3.setXLink(self.plt1)
        
        
        
        self.plt5 = pg.PlotWidget()
        self.plt5.showGrid(x=True, y=True)
        self.plt5.setTitle("f-to-2f interferogram linear in lambda")
        self.plt5.setLabel('left', "")
        self.plt5.setLabel('bottom', "lambda (nm)")
        self.plt_f2f_lambdalin = self.plt5.plot(pen='b')
        
        self.plt1.setYRange(0, 1)
        self.plt2.setYRange(-1, 1)
        self.plt3.setYRange(0, 1)
        self.plt4.setYRange(0, 1)
        self.plt5.setYRange(0, 1)
        
        grid_layout.addWidget(self.plt1, 0,0)
        grid_layout.addWidget(self.plt2, 0,1)
        grid_layout.addWidget(self.plt3, 1,0)
        grid_layout.addWidget(self.plt4, 1,1)
        grid_layout.addWidget(self.plt5, 2,1)
        vb.addLayout(grid_layout)
        #vb.addWidget(self.plt5)
        
        hbmain.addLayout(vb)
              
        vb = QtGui.QVBoxLayout()
        vbhb = QtGui.QHBoxLayout()
         
        self.btn = QtGui.QPushButton('Single', self)
        self.btn.clicked.connect(self.mainloop)
        vbhb.addWidget(self.btn)
      
        self.btn = QtGui.QPushButton('Start Loop', self)
        self.btn.clicked.connect(self.mainloop_start_stop)
        vbhb.addWidget(self.btn)
        
        #self.quit = QtGui.QPushButton('Quit', self)
        #self.quit.clicked.connect(self.close)
        #vbhb.addWidget(self.quit)

        vb.addLayout(vbhb)
        
        self.FPSinfo = QtGui.QLabel('FPS = 999.9', self)
        vb.addWidget(self.FPSinfo)
        
        self.plottinglive = QtGui.QCheckBox('plotting live', self)
        self.plottinglive.setCheckable(True)
        self.plottinglive.setChecked(True)
        vb.addWidget(self.plottinglive)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('D omega (rad/fs)', self)
        self.gui_Dw = pg.SpinBox(value=3, step=1, bounds=[1, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_Dw)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('d omega (mrad/fs)', self)
        self.gui_dw = pg.SpinBox(value=5, step=1, bounds=[1, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_dw)
        vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        self.info_N = QtGui.QLabel('N = xxxx', self)
        vbhb.addWidget(self.info_N)
        self.info_dt = QtGui.QLabel('dt = x.x fs', self)
        vbhb.addWidget(self.info_dt)
        vb.addLayout(vbhb)
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('lambda_0 (nm)', self)
        self.gui_lambda0 = pg.SpinBox(value=800, step=10, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_lambda0)
        vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('lambda FWHM (nm)', self)
        self.gui_lambdaFWHM = pg.SpinBox(value=300, step=10, bounds=[10, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_lambdaFWHM)
        vb.addLayout(vbhb)
        
      
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('lambda SHG (nm)', self)
        self.gui_lambdaSHG = pg.SpinBox(value=1200, step=10, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_lambdaSHG)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('delay (fs)', self)
        self.gui_tau = pg.SpinBox(value=100, step=10, bounds=[None, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_tau)
        vb.addLayout(vbhb)

        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('CEP (pi rad)', self)
        self.gui_CEP = pg.SpinBox(value=0, step=0.1, bounds=[None, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_CEP)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('CEP rms (mrad)', self)
        self.gui_CEPrms = pg.SpinBox(value=100, step=10, bounds=[None, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_CEPrms)
        vb.addLayout(vbhb)
        
        self.gui_cepmodulate = QtGui.QCheckBox('modulate', self, checkable = True, checked = False)
        #self.gui_cepmodulate.setStyleSheet("background-color: yellow; font-size: 12pt")
        vb.addWidget(self.gui_cepmodulate)
        
        vbhb = QtGui.QHBoxLayout()
        l1 = QtGui.QLabel('amp:', self)
        self.gui_CEPmod_amp = pg.SpinBox(value=1, step=0.1, bounds=[0, None])
        l2 = QtGui.QLabel('f:', self)
        self.gui_CEPmod_freq = pg.SpinBox(value=0.01, step=0.01, bounds=[0, None])
        vbhb.addWidget(l1)
        vbhb.addWidget(self.gui_CEPmod_amp)
        vbhb.addWidget(l2)
        vbhb.addWidget(self.gui_CEPmod_freq)
        vb.addLayout(vbhb)
        
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        spacer = QtGui.QLabel('Spectrometer:', self)
        vb.addWidget(spacer)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('lambda min (nm)', self)
        self.gui_lambdamin = pg.SpinBox(value=400, step=10, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_lambdamin)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('lambda max (nm)', self)
        self.gui_lambdamax = pg.SpinBox(value=700, step=10, bounds=[0, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_lambdamax)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('N', self)
        self.gui_lambdaN = pg.SpinBox(value=250, step=10, bounds=[10, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_lambdaN)
        vb.addLayout(vbhb)
        
        vbhb = QtGui.QHBoxLayout()
        l = QtGui.QLabel('noise (%)', self)
        self.gui_noise = pg.SpinBox(value=1, step=1, bounds=[None, None])
        vbhb.addWidget(l)
        vbhb.addWidget(self.gui_noise)
        vb.addLayout(vbhb)
        
        spacer = QtGui.QLabel('   ', self)
        vb.addWidget(spacer)
        
        
        
        hbmain.addLayout(vb)
        self.setLayout(hbmain)
       
        self.setGeometry(10, 40, 800, 300)
        self.setWindowTitle('CEPslowloop_mockf2f')
        #self.setStyleSheet("background-color: grey; font-size: 16pt; font-weight: bold; color: white")
        #self.setStyleSheet("font-size: 14pt")
        
        
        
        self.iter = 0
        
        
        
        self.show() # normal window
        #self.showFullScreen()# fullscreen window
        
        #self.timer = QtCore.QBasicTimer()
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.mainloop)
        #self.timer.start(0)
        
        #self.mainloop_start_stop() # start the timer loop
        self.fps_lastTime = time()
        self.fps = None
        self.niter = 0
        self.mainloop()             
        self.mainloop()  
                
    def mainloop(self): # this is the main loop
        self.niter += 1
        self.make_pulse_andf2f()
        self.plotting()
        self.logging()
        self.FPScounter()
        QtGui.QApplication.processEvents()
            
    def mainloop_start_stop(self):
        if self.timer.isActive():
            self.timer.stop()
            self.btn.setText('Start Loop')
        else:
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
            self.fps = self.fps *0.99 + 0.01* 1.0/dt # bit of averaign can't hurt
        self.FPSinfo.setText("FPS = %.0f" % (self.fps))
        
    def make_pulse_andf2f(self):
        omega0 = chng_rng(self.gui_lambda0.value())
        omegaWidth = chng_rng(self.gui_lambda0.value() + self.gui_lambdaFWHM.value()/2) - chng_rng(self.gui_lambda0.value() - self.gui_lambdaFWHM.value()/2)
        #self.ft    = fourier.FTD(sign=1,k_m=omega0,K=self.gui_Dw.value(),N=2**10,x_m=0)
        #self.ft    = fourier.FTD(sign=1,k_m=omega0,Dx=0.3,X=500, x_m=0)
        #self.ft    = fourier.FTD(sign=1,k_m=omega0,x_m=0, Dx=0.3,X=500)
        self.ft    = fourier.FTD(sign=1,k_m=omega0,x_m=0, Dk=self.gui_dw.value()*1e-3,K=self.gui_Dw.value())

        self.time  = self.ft.x 
        self.omega = self.ft.k
        
        #print("dw = %.3f mrad/fs, W = %.1f rad/fs" % (1e3*np.abs( self.omega[0] - self.omega[1]), self.omega[-1]) )
        #print("dt = %.3f fs, T = %.0f fs, N = %i" % (np.abs( self.time[0] - self.time[1]), self.time[-1], self.time.shape[0] ) )
        
        self.info_N.setText("N = %i" % self.time.shape[0])
        self.info_dt.setText("dt = %.1f fs" % (np.abs(self.time[0]-self.time[1]) ))
        self.CEP_this = self.gui_CEP.value() * np.pi + np.random.normal(size=1)*self.gui_CEPrms.value()*1e-3;
        
        if self.gui_cepmodulate.isChecked():
            self.CEP_this += self.gui_CEPmod_amp.value() * np.cos( self.niter * self.gui_CEPmod_freq.value())
        
        self.Ew = np.exp(-0.5*((self.omega-omega0)/omegaWidth)**4) + self.gui_noise.value()/100 * np.random.standard_normal(self.omega.shape)
        self.Ew = self.Ew * np.exp(-1j * self.CEP_this)
        self.Et = self.ft.inv_trans(self.Ew)
        
        self.filt = np.exp(-0.5*((self.omega-chng_rng(self.gui_lambdaSHG.value()))/0.5)**4)
        self.Ew_filt = self.Ew * self.filt
        self.Et_filt = self.ft.inv_trans(self.Ew_filt)
        
        self.SHG_Et = self.Et_filt * self.Et_filt
        self.SHG_Ew = self.ft.trans(self.SHG_Et)

        self.Ew_f_to_2f = 0.25*self.Ew + self.SHG_Ew * np.exp(1j * (self.omega-chng_rng(800))*self.gui_tau.value())

        self.lambda_lin = np.linspace(self.gui_lambdamin.value(), self.gui_lambdamax.value(), self.gui_lambdaN.value())
        cropaxis = min_max( chng_rng( self.lambda_lin ))
        omegac, Iomegac = crop_vector_to_axis( self.omega, abs_sqd(self.Ew_f_to_2f), cropaxis )
        #self.plt_f2f_lambdalin.setData(x = omegac, y = Iomegac)
        #lambdaold = chng_rng(omegac)
        self.f_to_2f_lambdalin = 100* np.interp(self.lambda_lin, chng_rng(omegac)[::-1], Iomegac[::-1] ) #, period = lambdaold[1]-lambdaold[0])

    def plotting(self):
        if self.plottinglive.isChecked():
            self.plt_Eomega.setData(x = self.omega, y = scaleMax1(abs_sqd(self.Ew)))
            #self.plt_Eomega.setData(x = self.omega, y = self.Ew)
            self.plt_Et_real.setData(x = self.time, y = scaleMax1(self.Et.real))
            self.plt1.setXRange(1, 5)
            self.plt2.setXRange(-10, 10)

            self.plt_SHGEomega.setData(x = self.omega, y = scaleMax1(abs_sqd(self.SHG_Ew)))
            self.plt_Ew_f2f.setData(x = self.omega, y = scaleMax1(abs_sqd(self.Ew_f_to_2f)))
            
            self.plt_f2f_lambdalin.setData(x = self.lambda_lin, y = scaleMax1(self.f_to_2f_lambdalin))
            
    def logging(self):
        pass


def main():
    app = QtGui.QApplication(sys.argv)
    ex = CEPslowloop_mockf2f()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()   
