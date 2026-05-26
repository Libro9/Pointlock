# -*- coding: utf-8 -*-
"""
Created on Fri Aug 31 14:48:36 2018

@author: elarsen
"""

import sys
import os
import time as time1
from datetime import datetime
import pickle
import numpy as np
import scipy.io
from scipy.interpolate import interp1d
from scipy.special import erf, erfc
from PyQt5 import QtGui, QtWidgets, QtCore
import pyqtgraph_extended as pg
from lab_apps.gui_dscanviewer import (
    wrap_in_panel, CameraImageViewer,
    ContinuousButton, XFROGViewer, ColormapSelector,DscanViewer)

from hardware.piezomotor import K_cube

from lab_apps import (SpectrometerViewer)
from mathx.mathx import log10_bounded, fwhm, moment, divide0, norm_max
import fourier
from mathx import *
from pyqtgraph.ptime import time as ptime
from CEP_stabilization_slowloop_controller import delaystab
from CameraViewer import CameraViewer
from hardware.webcam import WebcamWidget


class slowdriftstabilization(QtGui.QWidget):

    """App for ptychographic XFROG data acquisition and reconstruction

    Attributes:
        acquirer (ScanningAcquirer): Scanning FROG acquirer widget
        reconstructor (PtychoXFROGReconstructoer): Reconstructor widget
        spectrometer_viewer (SpectrometerViewer): Spectrometer viewer widget
        spectrometer_widget (hardware.qt.interfaces:SpectrometerWidget):
            widget that controls the spectrometer (embedded in viewer)
        stage_widget (hardware.qt.interfaces:AbsoluteStageWidget):
            widget that controls the scanning stage
        tabs (QTabWidget): Tab widget which contains the three tabs
            (Spectrometer viewer, acquirer, reconstructor)

    """

    def __init__(self, spectrometer_widget, stage_widget, parent=None):
        super().__init__(parent=parent)
        
        self.spectrometer_widget = spectrometer_widget
        self.spectrometer_viewer = SpectrometerViewer(spectrometer_widget)
        processor = self.spectrometer_viewer.processor
        
        self.stage_widget = stage_widget
        self.stabilizer = delaystab()
        self.cameraviewer = CameraViewer(WebcamWidget())
        self.settings  = SpectrometerViewer(spectrometer_widget)
        
        self.push_gate_spec_current = QtGui.QPushButton('Current spectrum')
        self.push_gate_spec_load = QtGui.QPushButton('Load from file...')
        self.push_test_spec_load = QtGui.QPushButton('Load from file...')

        self.edit_savepath = QtGui.QTextEdit(
            os.path.join(os.path.expanduser('~'), 'Documents'))
        self.edit_savepath.setMinimumWidth(150)
        self.edit_savepath.setMaximumHeight(25)
        self.push_pick_savepath = QtGui.QPushButton('...')
        self.push_pick_savepath.setMaximumWidth(30)
        self.edit_filename = QtGui.QTextEdit()
        self.edit_filename.setMaximumHeight(25)
        self.edit_comments = QtGui.QTextEdit()
        self.edit_comments.setMaximumHeight(25)
        self.push_save_acq = QtGui.QPushButton('Save Acquired')
        self.push_save_all = QtGui.QPushButton('Save All')


        self.push_test_spec_load.clicked.connect(self.load_test_spec)
        self.push_pick_savepath.clicked.connect(self.pick_savepath)
        self.push_save_all.clicked.connect(self.save_all)

        self.tabs = QtGui.QTabWidget()
        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(wrap_in_panel(self.stage_widget, 'Stage'))
        vbox2 = QtGui.QVBoxLayout()
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.push_gate_spec_current)
        hbox2.addWidget(self.push_gate_spec_load)
        vbox2.addWidget(wrap_in_panel(hbox2, 'Set Fundamental spectrum'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.push_test_spec_load)
        vbox2.addWidget(wrap_in_panel(hbox2, 'Set test spectrum'))
        hbox.addLayout(vbox2)
        vbox.addLayout(hbox)
        vbox3 = QtGui.QVBoxLayout()

        hbox.addLayout(vbox3)

        vbox.addWidget(self.spectrometer_viewer)
        self.tabs.addTab(wrap_in_panel(vbox), 'Spectrometer')
        self.tabs.addTab(self.stabilizer, 'CEP Stabilization')
        self.tabs.addTab(self.cameraviewer, 'Beam Profile')


  
        
        vbox2 = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        label_width = 60
        label = QtGui.QLabel('Path:')
        label.setMinimumWidth(label_width)
        hbox.addWidget(label)
        hbox.addWidget(self.edit_savepath)
        hbox.addWidget(self.push_pick_savepath)
        vbox2.addLayout(hbox)
        hbox = QtGui.QHBoxLayout()
        label = QtGui.QLabel('File name:')
        label.setMinimumWidth(label_width)
        hbox.addWidget(label)
        hbox.addWidget(self.edit_filename)
        vbox2.addLayout(hbox)
        hbox = QtGui.QHBoxLayout()
        label = QtGui.QLabel('Comments:')
        label.setMinimumWidth(label_width)
        hbox.addWidget(label)
        hbox.addWidget(self.edit_comments)
        vbox2.addLayout(hbox)
        vbox2.setAlignment(QtCore.Qt.AlignTop)
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(self.push_save_all)
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        vbox2.addLayout(hbox)


        vbox = QtGui.QVBoxLayout()
        vbox.addWidget(self.tabs)
        self.setLayout(vbox)
        self.tabs.addTab(wrap_in_panel(vbox2), 'Saving')        
        self.tabs.addTab(wrap_in_panel(vbox3), 'Settings')      




    def load_test_spec(self):
        path = QtGui.QFileDialog.getOpenFileName()
        if not path:
            return
        with open(path, 'rb') as file:
            d = pickle.load(file)
        if d['spectrum'].ndim == 2:
            spec = d['spectrum'].sum(1)
        else:
            spec = d['spectrum']
        self.reconstructor.set_test_spectrum(
            d['wavelengths'],
            spec)

    def pick_savepath(self):
        ret = QtGui.QFileDialog.getSaveFileName(
            directory=self.edit_savepath.toPlainText())
        fname = os.path.basename(ret)
        fpath = os.path.dirname(ret)
        if fpath:
            self.edit_savepath.setText(fpath)
        if fname:
            self.edit_filename.setText(fname)



    def save_all(self):
        d = dict(
            reconstruction=dict(
                params=self.reconstructor.recon_params,
                measured=self.reconstructor.measured,
                reconstructed=self.reconstructor.reconstructed,
                test=self.reconstructor.test,
                gate=self.reconstructor.gate,
                tau=self.reconstructor.tau,
                omega=self.reconstructor.omega,
                gate_spectrum=dict(
                    raw_wavelengths=self.reconstructor.gate_raw_wl,
                    raw_spectrum=self.reconstructor.gate_raw_spectrum,
                    spectrum=self.reconstructor.gate_spectrum
                ),
                gate_pulse=self.reconstructor.gate_pulse,
                test_pulse=self.reconstructor.test_pulse,
                test_spectrum=dict(
                    raw_wavelengths=self.reconstructor.test_raw_wl,
                    raw_spectrum=self.reconstructor.test_raw_spectrum,
                    spectrum=self.reconstructor.test_spectrum),
                errors=self.reconstructor.errors,
                iter_count=self.reconstructor.iter_count
            ),
            comments=self.edit_comments.toPlainText()
        )
        self.save_file(d, suffix='_all')

    def save_file(self, d, suffix=''):
        save_path = self.edit_savepath.toPlainText()
        fname = self.edit_filename.toPlainText()+suffix+'.p'

        p = os.path.join(save_path, fname)
        ok = True
        if os.path.isfile(p):
            reply = QtWidgets.QMessageBox.question(
                self,
                'File already exists',
                'The file {0} already exists. Overwrite?'.format(p),
                QtWidgets.QMessageBox.Yes,
                QtWidgets.QMessageBox.No)
            ok = (reply == QtWidgets.QMessageBox.Yes)
        if ok:
            with open(p, 'wb') as file:
                pickle.dump(d, file)



def main():
    qapp = QtGui.QApplication(sys.argv)
    from hardware.qt.mock import XFROG
    mock_xfrog = XFROG()
    o = slowdriftstabilization(mock_xfrog.spectrometer, mock_xfrog.stage)
    o.show()
    qapp.exec()


if __name__ == '__main__':
    if QtGui.QApplication.instance() is None:
        main()
    else:
        from hardware.qt.mock import XFROG
        mock_xfrog = XFROG()
        o = slowdriftstabilization(mock_xfrog.spectrometer, mock_xfrog.stage)
        o.show()
        o.tabs.setCurrentIndex(2)
        o.showFullScreen()

