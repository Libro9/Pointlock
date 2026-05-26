# -*- coding: utf-8 -*-
"""
Created on Fri Aug 31 14:48:36 2018

@author: elarsen
"""

import sys
import os
from time import sleep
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

from lab_apps import (SpectrometerViewer)
from mathx.mathx import log10_bounded, fwhm, moment, divide0, norm_max
import fourier

c = 299.8


class ScanningPtychoXFROG(QtGui.QWidget):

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
        self.stage_widget = stage_widget
        self.spectrometer_viewer = SpectrometerViewer(spectrometer_widget)
        processor = self.spectrometer_viewer.processor
        self.acquirer = ScanningAcquirer(processor, stage_widget)

        self.reconstructor = PtychoXFROGReconstructor(self.acquirer)
        self.dscanner  = DscanReconstructor(self.acquirer)
        
        self.push_gate_spec_current = QtGui.QPushButton('Current spectrum')
        self.push_gate_spec_load = QtGui.QPushButton('Load from file...')
        self.push_gate_frog_load = QtGui.QPushButton('Load FROG') 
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

        self.push_gate_spec_current.clicked.connect(self.set_gate_current)
        self.push_gate_spec_load.clicked.connect(self.set_gate_load)
        self.push_gate_frog_load.clicked.connect(self.set_gate_frog)
        self.push_test_spec_load.clicked.connect(self.load_test_spec)
        self.push_pick_savepath.clicked.connect(self.pick_savepath)
        self.push_save_acq.clicked.connect(self.save_acq)
        self.push_save_all.clicked.connect(self.save_all)

        self.tabs = QtGui.QTabWidget()
        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(wrap_in_panel(self.stage_widget, 'Stage'))
        vbox2 = QtGui.QVBoxLayout()
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.push_gate_spec_current)
        hbox2.addWidget(self.push_gate_spec_load)
        hbox2.addWidget(self.push_gate_frog_load)
        vbox2.addWidget(wrap_in_panel(hbox2, 'Set Fundamental spectrum'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.push_test_spec_load)
        vbox2.addWidget(wrap_in_panel(hbox2, 'Set test spectrum'))
        hbox.addLayout(vbox2)
        vbox.addLayout(hbox)
        vbox3 = QtGui.QVBoxLayout()

        hbox.addLayout(vbox3)

        vbox.addWidget(self.spectrometer_viewer)
        self.tabs.addTab(wrap_in_panel(vbox), 'Input')
        self.tabs.addTab(self.acquirer, 'Acquisition')
        self.tabs.addTab(self.reconstructor, 'Reconstruction')
        self.tabs.addTab(self.dscanner, 'Dscan reconstructor')
       
        

#     
        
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
        hbox.addWidget(self.push_save_acq)
        hbox.addWidget(self.push_save_all)
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        vbox2.addLayout(hbox)
        self.tabs.addTab(wrap_in_panel(vbox2), 'Saving')

        vbox = QtGui.QVBoxLayout()
        vbox.addWidget(self.tabs)
        self.setLayout(vbox)

        self.acquirer.trace_changed.connect(self._input_trace_changed)




    def _input_trace_changed(self):
        """Run whenever the acquirer has acquired a new trace.
        Makes other parts of the app react to that change.
        """
        self.reconstructor.set_input(self.acquirer.wavelengths,
                                     self.acquirer.scan_positions,
                                     self.acquirer.trace)

    def set_gate_current(self):
        self.reconstructor.set_gate_spectrum(
            self.spectrometer_viewer.processor.wavelengths,
            self.spectrometer_viewer.processor.spectrum)

    def set_gate_load(self):
        path = QtGui.QFileDialog.getOpenFileName()
        if not path:
            return
        with open(path, 'rb') as file:
            d = pickle.load(file)
        if d['spectrum'].ndim == 2:
            spec = d['spectrum'].sum(1)
        else:
            spec = d['spectrum']
        self.reconstructor.set_gate_spectrum(
            d['wavelengths'],
            spec)

    def set_gate_frog(self):
        path = QtGui.QFileDialog.getOpenFileName()
        if not path:
            return
        d = scipy.io.loadmat(path)
        if not('omegao' in d and 'Efo' in d):
            raise ValueError('Could not find FROG variables in file.'
                             'A GFROG _rec file is required.')
        self.reconstructor.set_gate_pulse(
            d['omegao'],
            d['Efo'])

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

    def save_acq(self):
        d = dict(
            wavelengths=self.acquirer.wavelengths,
            scan_positions=self.acquirer.scan_positions,
            trace=self.acquirer.trace,
            params=self.acquirer.scan_params,
            comments=self.edit_comments.toPlainText()
        )
        self.save_file(d, suffix='_acq')

    def save_all(self):
        d = dict(
            acquisition=dict(
                wavelengths=self.acquirer.wavelengths,
                scan_positions=self.acquirer.scan_positions,
                trace=self.acquirer.trace,
                params=self.acquirer.scan_params
            ),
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


class PtychoXFROGReconstructor(QtGui.QWidget):
    """Widget that takes an input XFROG trace and a gate pulse spectrum and
    reconstructs both the gate and test pulse from these
    TODO:
         -get_config and set_config
         -soft thresholding
         -rPIE and mPIE
    """

    def __init__(self, acquirer, parent=None):
        super().__init__(parent=parent)
        # Create GUI parts
        self.acquirer = acquirer
        self.alpha_generator = PtychoAlphaGenerator()
        self.beta_generator = PtychoAlphaGenerator()
        self.viewer = DscanViewer()
        self.colormap_selector = ColormapSelector(
            list(self.viewer.images.values()))
        self.check_image_log10 = QtGui.QGroupBox()
        self.check_image_log10.setCheckable(True)
        self.check_image_log10.setChecked(True)
        self.check_image_log10.setTitle('Log10')
        self.spin_log10_min = QtGui.QSpinBox()
        self.spin_log10_min.setRange(-20, -1)
        self.spin_log10_min.setValue(-5)
        self.push_auto_axis = QtGui.QPushButton('Auto Axis Limits')
        self.continuous_button = ContinuousButton(self.do_iteration)
        self.push_reset = QtGui.QPushButton('Reset')
        self.spin_redraw_period = QtWidgets.QDoubleSpinBox()
        self.spin_redraw_period.setValue(1)
        self.spin_redraw_period.setSingleStep(0.5)
        # No. of points on freq/time axis:
        self.spin_frequency_points = QtGui.QSpinBox()
        self.spin_frequency_points.setRange(1, 2**17)
        self.spin_frequency_points.setValue(1024)
        self.check_frequency_points_same = QtGui.QCheckBox('Same as input')
        # Time range:
        self.spin_time_range = QtWidgets.QDoubleSpinBox()
        self.spin_time_range.setRange(0, 2**17)
        self.spin_time_range.setValue(800)
        self.check_time_range_auto = QtGui.QCheckBox('Auto')
        # T0:
        self.gbox_shift_t0 = QtGui.QGroupBox('Shift t0')
        self.gbox_shift_t0.setCheckable(True)
        self.spin_shift_t0 = QtWidgets.QDoubleSpinBox()
        self.spin_shift_t0.setRange(-2**17, 2**17)
        # Thresholding:
        self.check_threshold = QtGui.QCheckBox('Threshold:')
        self.spin_threshold = QtWidgets.QDoubleSpinBox()
        self.spin_threshold.setRange(-2**17, 1)
        self.spin_threshold.setSingleStep(0.0001)
        self.spin_threshold.setDecimals(4)
        # Cropping:
        self.check_crop_left = QtGui.QCheckBox('Left:')
        self.spin_crop_left = QtGui.QSpinBox()
        self.check_crop_right = QtGui.QCheckBox('Right:')
        self.spin_crop_right = QtGui.QSpinBox()
        # Reconstruction options:
        self.dropdown_initial = QtGui.QComboBox()
        self.dropdown_initial.addItems(['Zero', 'Random'])
        self.check_update_gate = QtGui.QCheckBox('Update gate')
        self.check_update_gate.setChecked(True)
        self.check_project_gate = QtGui.QCheckBox('Project gate')
        self.check_project_gate.setChecked(True)
        self.dropdown_algo = QtGui.QComboBox()
        self.dropdown_algo.addItems(['ePIE', 'rPIE'])
        self.check_shift = QtGui.QCheckBox('Shift to t=0')
        self.check_shift.setChecked(True)
        self.gbox_bandpass = QtGui.QGroupBox('Bandpass')
        self.gbox_bandpass.setCheckable(True)
        self.spin_bandpass_min = QtWidgets.QDoubleSpinBox()
        self.spin_bandpass_min.setRange(-2**17, 2**17)
        self.spin_bandpass_min.setSingleStep(1)
        self.spin_bandpass_min.setValue(-50)
        self.spin_bandpass_max = QtWidgets.QDoubleSpinBox()
        self.spin_bandpass_max.setRange(-2**17, 2**17)
        self.spin_bandpass_max.setSingleStep(1)
        self.spin_bandpass_max.setValue(50)
        # Parameter display:
        self.text_frog_error = QtGui.QLabel('Error: {0:5.2f}'.format(0))
        self.text_iter_count = QtGui.QLabel('Iterations: {0}'.format(0))
        self.text_warning = QtGui.QLabel('No warnings')
        self.text_gate_wl0 = QtGui.QLabel('{0:5.2f} nm'.format(0))
        self.text_test_wl0 = QtGui.QLabel('{0:5.2f} nm'.format(0))
        self.text_trace_wl0 = QtGui.QLabel('{0:5.2f} nm'.format(0))
        self.text_test_fwhm = QtGui.QLabel('{0:.2f} fs'.format(0))
        self.text_gate_fwhm = QtGui.QLabel('{0:.2f} fs'.format(0))
        self.gate_fitter = PhasePolyFitter('Gate')
        self.test_fitter = PhasePolyFitter('Test')
        # Loading file:
        self.push_load_file = QtGui.QPushButton('Load acquired')

        # Connect signals
        self.push_reset.clicked.connect(self._reset_pressed)
        self.reset_flag = False
        self.check_frequency_points_same.stateChanged.connect(
            self._frequency_points_enable)
        self.check_time_range_auto.stateChanged.connect(
            self._time_range_enable)
        self.check_threshold.clicked.connect(self.update_plots)
        self.spin_threshold.valueChanged.connect(self.update_plots)
        # Set default parameters:
        self.check_time_range_auto.setChecked(True)
        self.check_frequency_points_same.setChecked(True)
        self.check_image_log10.clicked.connect(self.update_plots)
        self.push_auto_axis.clicked.connect(self.auto_axis_limits)
        self.push_load_file.clicked.connect(self.load_file)

        # Build GUI
        vbox = QtGui.QVBoxLayout()  # main vbox
        vbox.setAlignment(QtCore.Qt.AlignTop)
        # first row
        hbox = QtGui.QHBoxLayout()
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_time_range)
        hbox2.addWidget(self.check_time_range_auto)
        hbox.addWidget(wrap_in_panel(hbox2, 'Time range'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_frequency_points)
        hbox2.addWidget(self.check_frequency_points_same)
        hbox.addWidget(wrap_in_panel(hbox2, 'Time/freq samples'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_shift_t0)
        self.gbox_shift_t0.setLayout(hbox2)
        hbox.addWidget(self.gbox_shift_t0)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.check_threshold)
        hbox2.addWidget(self.spin_threshold)
        hbox.addWidget(wrap_in_panel(hbox2, 'Pre-processing'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.check_crop_left)
        hbox2.addWidget(self.spin_crop_left)
        hbox2.addWidget(self.check_crop_right)
        hbox2.addWidget(self.spin_crop_right)
        hbox.addWidget(wrap_in_panel(hbox2, 'Cropping'))
        hbox.addWidget(wrap_in_panel(self.dropdown_initial, 'Initial pulse'))
        hbox.addWidget(wrap_in_panel(self.push_reset))
        hbox.addWidget(wrap_in_panel(self.push_load_file))
        hbox.addWidget(wrap_in_panel(self.text_warning))
        vbox2 = QtGui.QVBoxLayout()
        vbox2.addWidget(self.text_iter_count)
        vbox2.addWidget(self.text_frog_error)
        hbox.addWidget(wrap_in_panel(vbox2, 'Statistics'))
        vbox.addLayout(hbox)
        # second row
        hbox = QtGui.QHBoxLayout()
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.continuous_button)
        hbox.addWidget(wrap_in_panel(hbox2, 'Iterate'))
        hbox.addWidget(wrap_in_panel(
            self.spin_redraw_period, 'Redraw period (s)'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_bandpass_min)
        hbox2.addWidget(self.spin_bandpass_max)
        self.gbox_bandpass.setLayout(hbox2)
        hbox.addWidget(self.gbox_bandpass)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.check_update_gate)
        hbox2.addWidget(self.check_project_gate)
        hbox2.addWidget(QtGui.QLabel('Method:'))
        hbox2.addWidget(self.dropdown_algo)
        hbox2.addWidget(self.check_shift)
        hbox.addWidget(wrap_in_panel(hbox2, 'Reconstruction parameters'))
        hbox.addWidget(wrap_in_panel(self.alpha_generator, 'Test update'))
        hbox.addWidget(wrap_in_panel(self.beta_generator, 'Gate update'))
        vbox.addLayout(hbox)
        # third row
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(wrap_in_panel(self.viewer))
        vbox2 = QtGui.QVBoxLayout()
        vbox2.setAlignment(QtCore.Qt.AlignTop)
        vbox2.addWidget(self.push_auto_axis)
        vbox2.addWidget(self.colormap_selector)
        vbox2.addWidget(self.check_image_log10)
        hbox2 = QtGui.QHBoxLayout()
        self.check_image_log10.setLayout(hbox2)
        hbox2.addWidget(QtGui.QLabel('Min:'))
        hbox2.addWidget(self.spin_log10_min)
        vbox3 = QtGui.QVBoxLayout()
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Trace:'))
        hbox3.addWidget(self.text_trace_wl0)
        vbox3.addLayout(hbox3)
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Gate:'))
        hbox3.addWidget(self.text_gate_wl0)
        vbox3.addLayout(hbox3)
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Pulse:'))
        hbox3.addWidget(self.text_test_wl0)
        vbox3.addLayout(hbox3)
        vbox2.addWidget(wrap_in_panel(vbox3, 'Centre wavelength'))
        vbox3 = QtGui.QVBoxLayout()
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Gate:'))
        hbox3.addWidget(self.text_gate_fwhm)
        vbox3.addLayout(hbox3)
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Pulse:'))
        hbox3.addWidget(self.text_test_fwhm)
        vbox3.addLayout(hbox3)
        vbox2.addWidget(wrap_in_panel(vbox3, 'Pulse duration'))
        vbox2.addWidget(QtGui.QLabel('Phase fitting:'))
        vbox2.addWidget(self.test_fitter)
        vbox2.addWidget(self.gate_fitter)
        hbox.addWidget(wrap_in_panel(vbox2))
        vbox.addLayout(hbox)

        self.setLayout(vbox)
        self.colormap_selector.set_colormap('jet_white')
        self.raw_wavelengths = np.array([1, 2])
        self.raw_omega = 2 * np.pi * c / self.raw_wavelengths
        self.raw_z = np.array([0, 1])
        self.raw_trace = np.ones((2, 2))
        self.raw_trace_omega0 = 1
        self.gate_raw_wl = None
        self.gate_raw_omega = None
        self.gate_raw_spectrum = None
        self.gate_raw_omega0 = None
        self.test_omega0_inferred = None
        self.gate_frog_E = None
        self.gate_frog_omega = None
        self.set_test_spectrum()

    def set_input(self, wavelengths=np.array([1, 2]),
                  z=np.array([0, 1]), trace=np.ones((2, 2))):
        """Set input trace

        Args:
            wavelengths (np.array(float), optional): wavelength array
            z (np.array(float), optional): array of z positions in scan
            trace (np.array(float), optional): Shape (len(z),len(wavelengths))
                XFROG trace
        """
        self.raw_wavelengths = wavelengths
        self.raw_omega = 2 * np.pi * c / self.raw_wavelengths
        self.raw_z = z
        self.raw_trace = trace
        self.raw_trace_omega0 = moment(
            self.raw_omega, self.raw_trace.sum(0), 1)
        self.reset_reconstruction()

    def load_file(self):
        path = QtGui.QFileDialog.getOpenFileName()
        if not path:
            return
        with open(path, 'rb') as file:
            d = pickle.load(file)
        if 'acquisition' in d:
            acq = d['acquisition']
        else:
            acq = d
        self.set_input(acq['wavelengths'],
                       acq['scan_positions'],
                       acq['trace'])
        if 'reconstruction' in d:
            self.set_gate_spectrum(
                d['reconstruction']['gate_spectrum']['raw_wavelengths'],
                d['reconstruction']['gate_spectrum']['raw_spectrum'])

    def _reset_pressed(self):
        """Initiate manual reset
        Sets a flag instead of just re-setting, in order to let the current
        iteration finish"""
        self.reset_flag = True

    def reset_reconstruction(self):
        """Re-sets the reconstruction, either if the input trace has changed
        or upon request by the user"""
        if self.gate_raw_omega0 is None and self.gate_frog_E is None:
            self.text_warning.setText('Gate not set!')
            self.test_omega0_inferred = None
            return
        else:
            self.text_warning.setText('No warnings')

        raw_z = self.raw_z
        raw_trace = self.raw_trace
        if self.check_crop_left.isChecked():
            idx = self.spin_crop_left.value()
            raw_z = raw_z[idx:]
            raw_trace = raw_trace[idx:, :]
        if self.check_crop_right.isChecked():
            idx = self.spin_crop_right.value()
            raw_z = raw_z[:-idx]
            raw_trace = raw_trace[:-idx, :]
        # Delay axis (centred on 0)
        self.tau = 2 * raw_z / 2.998e-4
        self.tau0 = self.tau[raw_trace.sum(1).argmax()]
        if self.gbox_shift_t0.isChecked():
            self.tau0 += self.spin_shift_t0.value()
        self.tau -= self.tau0
        self.tau_samples = len(self.tau)

        # Time/frequency axis (centred on 0)
        if self.check_frequency_points_same.isChecked():
            omega_samples = len(self.raw_wavelengths)
        else:
            omega_samples = self.spin_frequency_points.value()
        if self.check_time_range_auto.isChecked():
            time_range = 4 * (self.tau.max() - self.tau.min())
        else:
            time_range = 2 * self.spin_time_range.value()
        self.t = np.linspace(-time_range / 2, time_range / 2, omega_samples)
        self.omega = fourier.conj_axis(self.t)

        # Interpolate measured trace onto new frequency grid
        self.measured = np.ones((self.tau_samples, omega_samples))
        for ii, tau in enumerate(self.tau):
            self.measured[ii, :] = interp1d(
                self.raw_omega - self.raw_trace_omega0,
                raw_trace[ii, :],
                bounds_error=False,
                fill_value=0)(self.omega)
        if self.measured.max() > 0:
            self.measured /= self.measured.max()

        # Create initial test pulse
        initial = self.dropdown_initial.currentText()
        if initial == 'Random':
            self.test_pulse = np.random.random(self.t.shape).astype(complex)
        elif initial == 'Zero':
            self.test_pulse = np.zeros(self.t.shape).astype(complex)

        # Set up fourier transform
        self.ftd = fourier.FTD(sign=1, x=self.t, k=self.omega)
        self.ft = self.ftd.trans
        self.ift = self.ftd.inv_trans

        # Create initial gate pulse
        if self.gate_frog_E is not None:
            self.gate_spectrum = interp1d(
                self.gate_frog_omega - self.gate_frog_omega0,
                np.abs(self.gate_frog_E)**2,
                bounds_error=False,
                fill_value=0,
                axis=0)(self.omega)
            gate_pulse_ft = interp1d(
                self.gate_frog_omega - self.gate_frog_omega0,
                self.gate_frog_E,
                bounds_error=False,
                fill_value=0)(self.omega)
            self.test_omega0_inferred = (self.gate_frog_omega0 +
                                         self.raw_trace_omega0)
            self.gate_pulse = self.ift(gate_pulse_ft)
        else:
            self.gate_spectrum = interp1d(
                self.gate_raw_omega - self.gate_raw_omega0,
                self.gate_raw_spectrum * (self.gate_raw_spectrum > 0),
                bounds_error=False,
                fill_value=0)(self.omega)
            self.test_omega0_inferred = (self.gate_raw_omega0 +
                                         self.raw_trace_omega0)
            self.gate_pulse = self.ift(np.sqrt(self.gate_spectrum))
            # self.gate_pulse = np.random.random(self.omega.shape)
        if self.gate_spectrum.max() > 0:
            self.gate_spectrum /= self.gate_spectrum.max()
        self.gate_spectrum = np.abs(self.gate_spectrum)

        if self.gate_frog_omega is not None:
            gomega0 = self.gate_frog_omega0
        else:
            gomega0 = self.gate_raw_omega0
        
        if gomega0 is 0:
            self.text_gate_wl0.setText('{0:5.2f} nm'.format(float("inf")))    
        else:
            self.text_gate_wl0.setText('{0:5.2f} nm'.format(
                2*np.pi*c/gomega0))
            self.text_test_wl0.setText('{0:5.2f} nm'.format(
                2*np.pi*c/self.test_omega0_inferred))
            self.text_trace_wl0.setText('{0:5.2f} nm'.format(
                2*np.pi*c/self.raw_trace_omega0))

        self.recon_params = dict(
            time_range=time_range,
            time_range_auto=self.check_time_range_auto.isChecked(),
            omega_samples=omega_samples,
            omega_samples_same=self.check_frequency_points_same.isChecked(),
            tau0=self.tau0,
            tau0_shift=(
                self.spin_shift_t0.value() if self.gbox_shift_t0.isChecked
                else 0),
            initial_pulse=initial,
            raw_trace_omega0=self.raw_trace_omega0,
            gate_raw_omega0=self.gate_raw_omega0,
            test_omega0_inferred=self.test_omega0_inferred,
            thresholding=self.check_threshold.isChecked(),
            threshold_val=self.spin_threshold.value()
        )
        # Re-set diagnostics
        self.min_error = np.inf
        self.iter_count = 0
        self.errors = []
        self.last_redraw = datetime(2000, 1, 1)
        self.update_reconstructed()
        self.update_arrays()
        self.update_plots()
        self.update_test_ref_plot()

    def taushift(self, Et, tau):
        """Shift a given pulse in the time domain by an amount tau

        Args:
            Et (np.array(float)): Field as fct of time
            tau (float): Time by which to shift Et

        Returns:
            np.array(float): Shifted field
        """
        return self.ift(self.ft(Et) * np.exp(1j * self.omega * tau))

    def do_iteration(self):
        """Do a single iteration of the ptychographic algorithm"""
        alpha = self.alpha_generator.get_alpha()
        beta = self.beta_generator.get_alpha()
        for ii in np.random.permutation(self.tau_samples):
            algorithm = self.dropdown_algo.currentText()
            # Shift both gate and test by current delay value:
            gate_shift = self.taushift(self.gate_pulse, self.tau[ii])
            test_prev = self.test_pulse.copy()

            # Calculate XFROG trace slice from current estimates:
            Psi = np.conj(gate_shift) * self.test_pulse
            Psift = self.ft(Psi)
            # Replace amplitude with that of the measured trace:
            Phi = np.exp(1j * np.angle(Psift))
            if self.check_threshold.isChecked():
                meas = self.measured[ii, :] * (self.measured[ii, :]
                                               > self.spin_threshold.value())
            else:
                meas = self.measured[ii, :]
            amp = np.sqrt(np.abs(meas))
            Phi = amp * Phi
            # Phi[no_support] = (
            # fgamma(np.real(Psift[no_support])) +
            # 1j*fgamma(np.imag(Psift[no_support])))
            Psi_new = self.ift(Phi)
            # Weight function times difference between traces:
            if algorithm == 'ePIE':
                tmp = (alpha
                       * divide0(gate_shift, (np.abs(gate_shift)**2).max())
                       * (Psi_new - Psi))
            elif algorithm == 'rPIE':
                tmp = (divide0(gate_shift,
                               ((1-alpha)*np.abs(gate_shift)**2
                                + alpha*(np.abs(gate_shift)**2).max()))
                       * (Psi_new - Psi))
            self.test_pulse += tmp.astype(complex)

        # Update gate pulse:
        if self.check_update_gate.isChecked():
            if algorithm == 'ePIE':
                tmp = (beta
                       * divide0(test_prev,
                                 (np.abs(test_prev)**2).max())
                       * np.conj(Psi_new - Psi))
            elif algorithm == 'rPIE':
                tmp = (divide0(test_prev,
                               ((1-beta)*np.abs(test_prev)**2
                                + beta*(np.abs(test_prev)**2).max()))
                       * np.conj(Psi_new - Psi))
            gate_shift += tmp.astype(complex)
            if self.check_project_gate.isChecked():
                gate_f = (np.sqrt(self.gate_spectrum)
                          * np.exp(1j*np.angle(self.ft(gate_shift))))
                gate_shift = self.ift(gate_f)
            self.gate_pulse = self.taushift(gate_shift, -self.tau[ii])

        # Shift pulses to t=0 if requested:
        if self.check_shift.isChecked():
            if self.check_update_gate.isChecked():
                self.gate_pulse = self.taushift(
                    self.gate_pulse,
                    -self.t[np.abs(self.gate_pulse).argmax()])
            self.test_pulse = self.taushift(
                self.test_pulse,
                -self.t[np.abs(self.test_pulse).argmax()])

        def errfun_window(x, x_min, x_max, width):
            return 0.5*(
                erf((x-x_min)/width) + erfc((x-x_max)/width) - 1)
        if self.gbox_bandpass.isChecked():
            tmin = self.spin_bandpass_min.value()
            tmax = self.spin_bandpass_max.value()
            window = errfun_window(self.t, tmin, tmax, 5)
            self.test_pulse *= window

        self.iter_count += 1
        self.text_iter_count.setText('Iterations: {0}'.format(self.iter_count))

        if self.reset_flag:
            self.reset_flag = False
            self.reset_reconstruction()

        # Only redraw if the redraw period has passed:
        if ((datetime.now() - self.last_redraw).total_seconds()
                > self.spin_redraw_period.value()):
            self.update_reconstructed()
            self.update_arrays()
            self.update_plots()
            self.update_phase_fits()

    def update_reconstructed(self):
        """Update the reconstructed trace given the current estimates of
        test and gate pulses"""
        self.reconstructed = np.ones_like(self.measured)
        for ii, taui in enumerate(self.tau):
            gate_shift = self.taushift(self.gate_pulse, taui)
            self.reconstructed[ii, :] = np.abs(
                self.ft(np.conj(gate_shift) * self.test_pulse))**2
        meas = norm_max(self.measured)
        rec = norm_max(self.reconstructed)
        mu = (meas*rec).sum() / (rec**2).sum()
        err = np.sqrt(1/rec.size * ((meas-mu*rec)**2).sum())
        self.errors.append(err)

    def update_arrays(self):
        def pulse_dict(Et, omega0):
            Ef = fourier.trans(self.t, 1, Et, self.omega)
            to, Eto, _ = fourier.oversample(self.t, Et, 2)
            omegao, Efo, _ = fourier.oversample(self.omega, Ef, 2)

            def zeroed_phase(t, E, t0):
                phi = np.unwrap(np.angle(E))
                return phi - phi[np.abs(t-t0).argmin()]

            return dict(
                t=self.t,
                to=to,
                omega=self.omega+omega0,
                omegao=omegao+omega0,
                omega0=omega0,
                wl=2*np.pi*c/(self.omega+omega0),
                wlo=2*np.pi*c/(omegao+omega0),
                wl0=2*np.pi*c/omega0,
                Et=Et,
                Eto=Eto,
                It=np.abs(Et)**2,
                Ito=np.abs(Eto)**2,
                phit=zeroed_phase(self.t, Et, 0),
                phito=zeroed_phase(to, Eto, 0),
                Ef=Ef,
                Efo=Efo,
                If=np.abs(Ef)**2,
                Ifo=np.abs(Efo)**2,
                phif=zeroed_phase(self.omega, Ef, 0),
                phifo=zeroed_phase(omegao, Efo, 0),
            )

        self.test = pulse_dict(self.test_pulse, self.test_omega0_inferred)
        if self.gate_frog_omega is not None:
            omega0 = self.gate_frog_omega0
        else:
            omega0 = self.gate_raw_omega0
        self.gate = pulse_dict(self.gate_pulse, omega0)

    def update_plots(self):
        """Update all plots"""
        if self.check_threshold.isChecked():
            measured = self.measured * (
                self.measured > self.spin_threshold.value())
        else:
            measured = self.measured
        if self.check_image_log10.isChecked():
            try:
                meas_log10 = log10_bounded(measured)
            except ValueError:
                meas_log10 = np.zeros_like(measured)
            self.viewer.set_measured(self.tau, self.omega,
                                     meas_log10)
            try:
                rec_log10 = log10_bounded(self.reconstructed)
            except ValueError:
                rec_log10 = np.zeros_like(self.reconstructed)
            self.viewer.set_reconstructed(self.tau, self.omega,
                                          rec_log10)
            for img in self.viewer.images.values():
                img.setLevels((self.spin_log10_min.value(), 0))
        else:
            self.viewer.set_measured(self.tau, self.omega, (self.measured))
            self.viewer.set_reconstructed(
                self.tau, self.omega, (self.reconstructed))

        self.viewer.lines['test']['time']['amp'].setData(
            self.test['to'], self.test['Ito']/self.test['Ito'].max())

        self.viewer.lines['test']['time']['phase'].setData(
            self.test['to'], self.test['phito'])

        self.viewer.lines['test']['freq']['amp'].setData(
            self.test['wlo'], norm_max(self.test['Ifo']))

        self.viewer.lines['test']['freq']['phase'].setData(
            self.test['wlo'], self.test['phifo'])

        self.viewer.lines['gate']['time']['amp'].setData(
            self.gate['to'], self.gate['Ito']/self.gate['Ito'].max())

        self.viewer.lines['gate']['time']['phase'].setData(
            self.gate['to'], self.gate['phito'])

        self.viewer.lines['gate']['freq']['amp'].setData(
            self.gate['wlo'], norm_max(self.gate['Ifo']))

        self.viewer.lines['gate']['freq']['phase'].setData(
            self.gate['wlo'], self.gate['phifo'])

        if self.gate_frog_E is not None:
            self.viewer.lines['gate']['freq']['amp_ref'].setData(
                self.gate_frog_wl, self.gate_frog_spectrum)
        else:
            self.viewer.lines['gate']['freq']['amp_ref'].setData(
                self.gate_raw_wl, self.gate_raw_spectrum)

        self.text_frog_error.setText('Error: {0:7.5f}'.format(self.errors[-1]))
        self.text_gate_fwhm.setText('{0:.2f} fs'.format(
            fwhm(self.gate['to'], self.gate['Ito'])))
        self.text_test_fwhm.setText('{0:.2f} fs'.format(
            fwhm(self.test['to'], self.test['Ito'])))

        self.last_redraw = datetime.now()

    def update_phase_fits(self):
        self.gate_fitter.set_input(self.gate['omegao']-self.gate['omega0'],
                                   self.gate['phifo'],
                                   self.gate['Ifo'])
        self.test_fitter.set_input(self.test['omegao']-self.test['omega0'],
                                   self.test['phifo'],
                                   self.test['Ifo'])
        self.viewer.lines['gate']['freq']['phase_fit'].setData(
            self.gate['wlo'], self.gate_fitter.get_fit_curve())
        self.viewer.lines['test']['freq']['phase_fit'].setData(
            self.test['wlo'], self.test_fitter.get_fit_curve())

    def auto_axis_limits(self):
        self.viewer.auto_range()

    def set_gate_spectrum(self, wavelengths, spectrum):
        self.gate_raw_wl = wavelengths
        self.gate_raw_omega = 2 * np.pi * c / self.gate_raw_wl
        self.gate_raw_spectrum = divide0(spectrum, spectrum.max())
        self.gate_raw_omega0 = moment(
            self.gate_raw_omega, self.gate_raw_spectrum, 1)
        self.gate_frog_E = None
        self.gate_frog_omega = None
        self.reset_reconstruction()

    def set_gate_pulse(self, omega, Ef):
        self.gate_frog_omega = omega.squeeze()
        self.gate_frog_E = Ef.squeeze()
        self.gate_frog_omega0 = moment(
            omega, np.abs(Ef)**2, 1)
        self.gate_frog_spectrum = np.abs(Ef.squeeze())**2
        self.gate_frog_spectrum = divide0(self.gate_frog_spectrum,
                                          self.gate_frog_spectrum.max())
        self.gate_frog_wl = 2*np.pi*c/self.gate_frog_omega.squeeze()
        self.reset_reconstruction()

    def set_test_spectrum(self, wavelengths=None, spectrum=None):
        self.test_raw_wl = wavelengths
        self.test_raw_spectrum = spectrum
        if any((wavelengths is None, spectrum is None)):
            self.test_spectrum = None
            self.update_test_ref_plot()
            return
        self.test_raw_omega = 2*np.pi*c / self.test_raw_wl
        self.update_test_ref_plot()

    def update_test_ref_plot(self):
        if (self.test_raw_spectrum is None
                or self.test_omega0_inferred is None):
            self.viewer.lines['test']['freq']['amp_ref'].hide()
            return
        self.test_spectrum = interp1d(
            self.test_raw_omega - self.test_omega0_inferred,
            self.test_raw_spectrum,
            bounds_error=False,
            fill_value=0)(self.omega)
        self.test_spectrum = divide0(self.test_spectrum,
                                     self.test_spectrum.max())
        self.viewer.lines['test']['freq']['amp_ref'].setData(
            self.test_raw_wl, norm_max(self.test_raw_spectrum))
        self.viewer.lines['test']['freq']['amp_ref'].show()

    def _frequency_points_enable(self, val):
        self.spin_frequency_points.setEnabled(not val)

    def _time_range_enable(self, val):
        self.spin_time_range.setEnabled(not val)


class PtychoAlphaGenerator(QtGui.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.dropdown_method = QtGui.QComboBox()
        self.dropdown_method.addItems(['Gauss', 'Uniform', 'Constant'])
        self.spin_const = QtWidgets.QDoubleSpinBox()
        self.spin_const.setRange(0, 100)
        self.spin_const.setSingleStep(0.1)
        self.spin_const.setValue(0.5)
        self.text_unif_min = QtGui.QLabel('Min:')
        self.spin_unif_min = QtWidgets.QDoubleSpinBox()
        self.spin_unif_min.setRange(0, 10)
        self.spin_unif_min.setSingleStep(0.1)
        self.spin_unif_min.setValue(0.1)
        self.text_unif_max = QtGui.QLabel('Max:')
        self.spin_unif_max = QtWidgets.QDoubleSpinBox()
        self.spin_unif_max.setRange(0, 10)
        self.spin_unif_max.setSingleStep(0.1)
        self.spin_unif_max.setValue(0.8)
        self.text_gauss_mean = QtGui.QLabel('Mean:')
        self.spin_gauss_mean = QtWidgets.QDoubleSpinBox()
        self.spin_gauss_mean.setRange(0, 10)
        self.spin_gauss_mean.setSingleStep(0.1)
        self.spin_gauss_mean.setValue(0.3)
        self.text_gauss_std = QtGui.QLabel('Std. dev.:')
        self.spin_gauss_std = QtWidgets.QDoubleSpinBox()
        self.spin_gauss_std.setRange(0, 10)
        self.spin_gauss_std.setSingleStep(0.1)
        self.spin_gauss_std.setValue(0.2)
        self.method_widgets = dict(
            const=[self.spin_const],
            unif=[self.text_unif_min, self.spin_unif_min,
                  self.text_unif_max, self.spin_unif_max],
            gauss=[self.text_gauss_mean, self.spin_gauss_mean,
                   self.text_gauss_std, self.spin_gauss_std])

        self.dropdown_method.currentIndexChanged.connect(self._method_changed)

        hbox = QtGui.QHBoxLayout()
        hbox.setSpacing(5)
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox.addWidget(self.dropdown_method)
        for v in self.method_widgets.values():
            for w in v:
                hbox.addWidget(w)
        self.setLayout(hbox)
        self._method_changed()

    def _method_changed(self):
        # hide all method-specific widgets
        for v in self.method_widgets.values():
            for w in v:
                w.hide()
        method = self.dropdown_method.currentText()
        if method == 'Constant':
            self.spin_const.show()
        elif method == 'Uniform':
            for w in self.method_widgets['unif']:
                w.show()
        elif method == 'Gauss':
            for w in self.method_widgets['gauss']:
                w.show()

    def get_alpha(self):
        method = self.dropdown_method.currentText()
        if method == 'Constant':
            alpha = self.spin_const.value()
        elif method == 'Uniform':
            min = self.spin_unif_min.value()
            max = self.spin_unif_max.value()
            alpha = np.abs((max - min) * np.random.random() + min)
        elif method == 'Gauss':
            alpha = np.abs(
                np.random.normal(
                    self.spin_gauss_mean.value(), self.spin_gauss_std.value()))
        return alpha


class ScanningAcquirer(QtGui.QWidget):
    trace_changed = QtCore.pyqtSignal()

    def __init__(self, spectrometer_widget, stage_widget, parent=None):
        super().__init__(parent=parent)
        self.spectrometer_widget = spectrometer_widget
        self.stage_widget = stage_widget
        self.scan_controls = ScanningParameterControls(stage_widget)
        self.viewer = CameraImageViewer(show_buffer_controls=False)
        self.button_run = QtGui.QPushButton('Run')
        self.button_run.setMaximumWidth(35)
        self.button_cancel = QtGui.QPushButton('Cancel')
        self.button_cancel.setMaximumWidth(50)
        self.text_status = QtGui.QLabel(
            '[{0:%Y-%m-%d %H:%M:%S}] Status: Waiting'.format(datetime.now()))
        self.check_plot_log10 = QtGui.QCheckBox('Plot Log10')
        self.check_plot_log10.setChecked(True)

        self.button_run.clicked.connect(self.run)
        self.button_cancel.clicked.connect(self.cancel)
        self.button_cancel.setEnabled(False)
        self._cancel_scan = False
        self.check_plot_log10.clicked.connect(self.update_plot)

        vbox = QtGui.QVBoxLayout()
        vbox2 = QtGui.QVBoxLayout()
        vbox2.addWidget(self.scan_controls)
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(self.button_run)
        hbox.addWidget(self.button_cancel)
        hbox.addWidget(self.text_status)
        vbox2.addWidget(wrap_in_panel(hbox))
        vbox.addWidget(wrap_in_panel(vbox2))
        vbox.addWidget(wrap_in_panel(self.viewer))
        vbox.addLayout(hbox)
        vbox.addWidget(self.check_plot_log10)
        self.setLayout(vbox)

        self.viewer.mainplot.plots['vert'].setLabel('left', 'Wavelength')
        self.viewer.mainplot.plots['horz'].setLabel('bottom', 'Distance')

        self.scan_positions = np.array([0, 1])
        self.wavelengths = np.array([0, 1])
        self.trace = np.ones((2, 2))
        self.scan_params = dict()
        self.update_plot()

    def run(self):
        if not self.spectrometer_widget.online:
            raise Exception('Spectrometer is not online')
        if not self.stage_widget.online:
            raise Exception('Stage is not online')
        self.button_cancel.setEnabled(True)
        self.button_run.setEnabled(False)
        old_scan_positions = self.scan_positions.copy()
        old_wavelengths = self.wavelengths.copy()
        old_trace = self.trace.copy()

        def reset_trace():
            self.scan_positions = old_scan_positions.copy()
            self.wavelengths = old_wavelengths.copy()
            self.trace = old_trace.copy()
            self.update_plot()

        start = self.scan_controls.start.spinner.value()
        end = self.scan_controls.end.spinner.value()
        centre = self.scan_controls.centre.spinner.value()
        steps = self.scan_controls.spin_steps.value()
        avg = self.scan_controls.spin_avg.value()

        self.spectrometer_widget.acquire_spectrum()
        self.scan_positions = np.linspace(start, end, steps)
        self.wavelengths = self.spectrometer_widget.wavelengths
        self.trace = np.zeros((steps, len(self.wavelengths)))

        for jj in range(avg):
            for ii, pos in enumerate(self.scan_positions):
                ret = self.stage_widget.move(pos)
                if not ret:
                    reset_trace()
                    self.text_status.setText(
                        '[{0:%Y-%m-%d %H:%M:%S}] Status: Failed to move stage. \
                        Cancelled scan.'.format(datetime.now()))
                # only necessary for mock setup to allow signals to propagate
                sleep(0.01)
                self.spectrometer_widget.acquire_spectrum()
                if jj == 0:  # first scan
                    self.trace[ii, :] = self.spectrometer_widget.spectrum
                else:  # subsequent scans (if averaging is >1)
                    self.trace[ii, :] = (
                        jj * self.trace[ii, :]
                        + self.spectrometer_widget.spectrum) / (jj+1)
                self.update_plot()
                self.text_status.setText(
                    '[{0:%Y-%m-%d %H:%M:%S}] Status: Running scan {1} of {2}.\
                    Step {3} of {4}'.format(
                        datetime.now(), jj+1, avg, ii, steps))
                if self._cancel_scan:
                    reset_trace()
                    self.text_status.setText(
                        '[{0:%Y-%m-%d %H:%M:%S}] Status: Last scan cancelled by user. \
                        Waiting.'.format(datetime.now()))
                    self._cancel_scan = False
                    self.button_cancel.setEnabled(False)
                    self.button_run.setEnabled(True)
                    return

        self.button_cancel.setEnabled(False)
        self.button_run.setEnabled(True)
        self.text_status.setText(
            '[{0:%Y-%m-%d %H:%M:%S}] Status: Scan finished. \
            Waiting.'.format(datetime.now()))
        self.trace_changed.emit()
        self.scan_params = dict(
            start=start,
            end=end,
            centre=centre,
            steps=steps,
            avg=avg,
            spectrometer_config=self.spectrometer_widget.get_config()
        )
        self.stage_widget.trigger(centre)

    def cancel(self):
        self._cancel_scan = True

    def update_plot(self):
        if self.check_plot_log10.isChecked():
            try:
                log_trace = log10_bounded(self.trace)
                self.viewer.mainplot.set(
                    self.scan_positions,
                    self.wavelengths,
                    log_trace,
                    horz_proj=self.trace.sum(1),
                    vert_proj=self.trace.sum(0),
                    pen=pg.mkPen('k'))
                self.viewer.mainplot.image.setLevels((0, log_trace.max()))
            except ValueError:
                QtGui.QApplication.processEvents()
        else:
            self.viewer.mainplot.set(
                self.scan_positions,
                self.wavelengths,
                self.trace,
                horz_proj=self.trace.sum(1),
                vert_proj=self.trace.sum(0),
                pen=pg.mkPen('k'))


class ScanningParameterControls(QtGui.QWidget):
    """
    Group of GUI controls setting parameters for a FROG scan
    """

    def __init__(self, stage, parent=None):
        class GoReadSpinner(QtGui.QGroupBox):
            def __init__(self, name, parent=None):
                super().__init__(parent=parent)
                hbox = QtGui.QHBoxLayout()
                self.spinner = QtWidgets.QDoubleSpinBox()
                self.spinner.setRange(0, 100000)
                self.spinner.setDecimals(4)
                self.spinner.setSingleStep(1e-3)
                self.go_button = QtGui.QPushButton('Go')
                self.go_button.setMaximumWidth(30)
                self.read_button = QtGui.QPushButton('Read')
                self.read_button.setMaximumWidth(50)
                hbox.addWidget(self.spinner)
                hbox.addWidget(self.read_button)
                hbox.addWidget(self.go_button)
                hbox.setSpacing(2)
                self.setLayout(hbox)
                self.setTitle(name)
                self.read_button.clicked.connect(
                    lambda: self.spinner.setValue(stage.position))
                self.go_button.clicked.connect(
                    lambda: stage.trigger(self.spinner.value()))
        super().__init__(parent=parent)
        # Create GUI parts
        self.start = GoReadSpinner('Start')
        self.start.spinner.setValue(0.9)
        self.end = GoReadSpinner('End')
        self.end.spinner.setValue(1.1)
        self.centre = GoReadSpinner('Centre')
        self.centre.spinner.setValue(1)
        self.text_stepsize = QtGui.QLabel()
        self.spin_steps = QtGui.QSpinBox()
        self.spin_steps.setRange(1, 10000)
        self.spin_range = QtWidgets.QDoubleSpinBox()
        self.spin_range.setRange(1, 100000)
        self.spin_range.setSingleStep(10)
        self.spin_avg = QtGui.QSpinBox()
        self.spin_avg.setRange(1, 100)

        # Connect signals
        self.start.spinner.valueChanged.connect(self.start_end_changed)
        self.end.spinner.valueChanged.connect(self.start_end_changed)
        self.centre.spinner.valueChanged.connect(self.centre_changed)
        self.spin_steps.valueChanged.connect(self.steps_changed)
        self.spin_range.valueChanged.connect(self.range_changed)
        # needed to avoid valueChanged signals causing infinite loop
        self.callback_flag = True
        self.spin_range.setValue(0.2*2/2.998e-4)
        self.spin_steps.setValue(50)
        # Build Layout
        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        # HBox with positions (start,end,centre)
        hbox.addWidget(self.start)
        hbox.addWidget(self.end)
        hbox.addWidget(self.centre)
        hbox.addWidget(wrap_in_panel(self.text_stepsize, 'Stepsize [fs]'))
        hbox.addWidget(wrap_in_panel(self.spin_range, 'Range [fs]'))
        hbox.addWidget(wrap_in_panel(self.spin_steps, 'Steps'))
        hbox.addWidget(wrap_in_panel(self.spin_avg, 'Average'))
        # HBox with other scan parameters
        hbox = QtGui.QHBoxLayout()

        self.setLayout(vbox)

    def start_end_changed(self):
        if self.callback_flag:
            range = 2 * (self.end.spinner.value()
                         - self.start.spinner.value()) / 2.998e-4
            centre = (self.end.spinner.value()
                      + self.start.spinner.value()) / 2
            self.spin_range.setValue(range)
            self.centre.spinner.setValue(centre)

    def centre_changed(self):
        if self.callback_flag:
            range = self.spin_range.value()
            centre = self.centre.spinner.value()
            start = centre - 2.998e-4*range/2/2
            end = centre + 2.998e-4*range/2/2
            self.callback_flag = False
            self.end.spinner.setValue(end)
            self.start.spinner.setValue(start)
            self.callback_flag = True

    def steps_changed(self):
        stepsize = self.spin_range.value() / self.spin_steps.value()
        self.text_stepsize.setText('{:05.3f}'.format(stepsize))

    def range_changed(self):
        self.centre_changed()
        self.steps_changed()

    def get_config(self):
        return dict(
            start=self.start.spinner.value(),
            end=self.end.spinner.value(),
            centre=self.centre.spinner.value(),
            range=self.spin_range.value(),
            steps=self.spin_steps.value(),
            avg=self.spin_avg.value())

    def set_config(self, config):
        self.start.spinner.setValue(config.pop('start', 0.9))
        self.end.spinner.setValue(config.pop('end', 1.1))
        self.centre.spinner.setValue(config.pop('centre', 1))
        self.spin_range.setValue(config.pop('range', 0.2 * 2 / 2.998e-4))
        self.spin_steps.setValue(config.pop('steps', 50))
        self.spin_avg.setValue(config.pop('avg', 1))
        if len(config) > 0:
            raise Exception(
                'Found unused config keys {0}'.format(config.keys()))


class PhasePolyFitter(QtGui.QGroupBox):
    def __init__(self, title='Fit'):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(True)
        self.setTitle(title)

        self.spin_order = QtGui.QSpinBox()
        self.spin_order.setRange(2, 4)
        self.spin_order.setValue(3)
        self.text_phi2 = QtGui.QLabel()
        self.text_phi3 = QtGui.QLabel()
        self.text_phi4 = QtGui.QLabel()

        self.phi_string = 'Phi{0} = {1:5.1f} fs^{0}'

        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(QtGui.QLabel('Order:'))
        hbox.addWidget(self.spin_order)
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        vbox.addLayout(hbox)
        vbox.addWidget(self.text_phi2)
        vbox.addWidget(self.text_phi3)
        vbox.addWidget(self.text_phi4)
        vbox.setAlignment(QtCore.Qt.AlignTop)

        self.omega = []
        self.phi = []
        self.intensity = []
        self.fit_p = []

        self.setLayout(vbox)

    def set_input(self, omega, phi, intensity):
        self.omega = omega
        self.phi = phi
        self.intensity = intensity
        self.update()

    def update(self):
        order = self.spin_order.value()
        self.fit_p = np.polyfit(
            self.omega,
            self.phi,
            order,
            w=self.intensity
        )
        self.text_phi2.setText(self.phi_string.format(
            2, 2*self.fit_p[-3]))
        if order > 2:
            self.text_phi3.setText(self.phi_string.format(
                3, 6*self.fit_p[-4]))
        if order > 3:
            self.text_phi4.setText(self.phi_string.format(
                4, 24*self.fit_p[-5]))

    def get_fit_curve(self):
        if not (self.omega.any() and self.phi.any() and self.fit_p.any()):
            return []
        return np.polyval(self.fit_p, self.omega)

class DscanReconstructor(QtGui.QWidget):
    """Widget that takes an input XFROG trace and a gate pulse spectrum and
    reconstructs both the gate and test pulse from these
    TODO:
         -get_config and set_config
         -soft thresholding
         -rPIE and mPIE
    """

    def __init__(self, acquirer, parent=None):
        super().__init__(parent=parent)
        # Create GUI parts
        self.acquirer = acquirer
        self.alpha_generator = PtychoAlphaGenerator()
        self.beta_generator = PtychoAlphaGenerator()
        self.viewer = DscanViewer()
        self.colormap_selector = ColormapSelector(
            list(self.viewer.images.values()))
        self.check_image_log10 = QtGui.QGroupBox()
        self.check_image_log10.setCheckable(True)
        self.check_image_log10.setChecked(True)
        self.check_image_log10.setTitle('Log10')
        self.spin_log10_min = QtGui.QSpinBox()
        self.spin_log10_min.setRange(-20, -1)
        self.spin_log10_min.setValue(-5)
        self.push_auto_axis = QtGui.QPushButton('Auto Axis Limits')
        self.continuous_button = ContinuousButton(self.do_iteration)
        self.push_reset = QtGui.QPushButton('Reset')
        self.spin_redraw_period = QtWidgets.QDoubleSpinBox()
        self.spin_redraw_period.setValue(1)
        self.spin_redraw_period.setSingleStep(0.5)
        # No. of points on freq/time axis:
        self.spin_frequency_points = QtGui.QSpinBox()
        self.spin_frequency_points.setRange(1, 2**17)
        self.spin_frequency_points.setValue(1024)
        self.check_frequency_points_same = QtGui.QCheckBox('Same as input')
        # Time range:
        self.spin_time_range = QtWidgets.QDoubleSpinBox()
        self.spin_time_range.setRange(0, 2**17)
        self.spin_time_range.setValue(800)
        self.check_time_range_auto = QtGui.QCheckBox('Auto')
        # T0:
        self.gbox_shift_t0 = QtGui.QGroupBox('Shift t0')
        self.gbox_shift_t0.setCheckable(True)
        self.spin_shift_t0 = QtWidgets.QDoubleSpinBox()
        self.spin_shift_t0.setRange(-2**17, 2**17)
        # Thresholding:
        self.check_threshold = QtGui.QCheckBox('Threshold:')
        self.spin_threshold = QtWidgets.QDoubleSpinBox()
        self.spin_threshold.setRange(-2**17, 1)
        self.spin_threshold.setSingleStep(0.0001)
        self.spin_threshold.setDecimals(4)
        # Cropping:
        self.check_crop_left = QtGui.QCheckBox('Left:')
        self.spin_crop_left = QtGui.QSpinBox()
        self.check_crop_right = QtGui.QCheckBox('Right:')
        self.spin_crop_right = QtGui.QSpinBox()
        # Reconstruction options:
        self.dropdown_initial = QtGui.QComboBox()
        self.dropdown_initial.addItems(['Zero', 'Random'])
        self.check_update_gate = QtGui.QCheckBox('Update gate')
        self.check_update_gate.setChecked(True)
        self.check_project_gate = QtGui.QCheckBox('Project gate')
        self.check_project_gate.setChecked(True)
        self.dropdown_algo = QtGui.QComboBox()
        self.dropdown_algo.addItems(['ePIE', 'rPIE'])
        self.check_shift = QtGui.QCheckBox('Shift to t=0')
        self.check_shift.setChecked(True)
        self.gbox_bandpass = QtGui.QGroupBox('Bandpass')
        self.gbox_bandpass.setCheckable(True)
        self.spin_bandpass_min = QtWidgets.QDoubleSpinBox()
        self.spin_bandpass_min.setRange(-2**17, 2**17)
        self.spin_bandpass_min.setSingleStep(1)
        self.spin_bandpass_min.setValue(-50)
        self.spin_bandpass_max = QtWidgets.QDoubleSpinBox()
        self.spin_bandpass_max.setRange(-2**17, 2**17)
        self.spin_bandpass_max.setSingleStep(1)
        self.spin_bandpass_max.setValue(50)
        # Parameter display:
        self.text_frog_error = QtGui.QLabel('Error: {0:5.2f}'.format(0))
        self.text_iter_count = QtGui.QLabel('Iterations: {0}'.format(0))
        self.text_warning = QtGui.QLabel('No warnings')
        self.text_gate_wl0 = QtGui.QLabel('{0:5.2f} nm'.format(0))
        self.text_test_wl0 = QtGui.QLabel('{0:5.2f} nm'.format(0))
        self.text_trace_wl0 = QtGui.QLabel('{0:5.2f} nm'.format(0))
        self.text_test_fwhm = QtGui.QLabel('{0:.2f} fs'.format(0))
        self.text_gate_fwhm = QtGui.QLabel('{0:.2f} fs'.format(0))
        self.gate_fitter = PhasePolyFitter('Gate')
        self.test_fitter = PhasePolyFitter('Test')
        # Loading file:
        self.push_load_file = QtGui.QPushButton('Load acquired')

        # Connect signals
        self.push_reset.clicked.connect(self._reset_pressed)
        self.reset_flag = False
        self.check_frequency_points_same.stateChanged.connect(
            self._frequency_points_enable)
        self.check_time_range_auto.stateChanged.connect(
            self._time_range_enable)
        self.check_threshold.clicked.connect(self.update_plots)
        self.spin_threshold.valueChanged.connect(self.update_plots)
        # Set default parameters:
        self.check_time_range_auto.setChecked(True)
        self.check_frequency_points_same.setChecked(True)
        self.check_image_log10.clicked.connect(self.update_plots)
        self.push_auto_axis.clicked.connect(self.auto_axis_limits)
        self.push_load_file.clicked.connect(self.load_file)

        # Build GUI
        vbox = QtGui.QVBoxLayout()  # main vbox
        vbox.setAlignment(QtCore.Qt.AlignTop)
        # first row
        hbox = QtGui.QHBoxLayout()
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_time_range)
        hbox2.addWidget(self.check_time_range_auto)
        hbox.addWidget(wrap_in_panel(hbox2, 'Time range'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_frequency_points)
        hbox2.addWidget(self.check_frequency_points_same)
        hbox.addWidget(wrap_in_panel(hbox2, 'Time/freq samples'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_shift_t0)
        self.gbox_shift_t0.setLayout(hbox2)
        hbox.addWidget(self.gbox_shift_t0)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.check_threshold)
        hbox2.addWidget(self.spin_threshold)
        hbox.addWidget(wrap_in_panel(hbox2, 'Pre-processing'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.check_crop_left)
        hbox2.addWidget(self.spin_crop_left)
        hbox2.addWidget(self.check_crop_right)
        hbox2.addWidget(self.spin_crop_right)
        hbox.addWidget(wrap_in_panel(hbox2, 'Cropping'))
        hbox.addWidget(wrap_in_panel(self.dropdown_initial, 'Initial pulse'))
        hbox.addWidget(wrap_in_panel(self.push_reset))
        hbox.addWidget(wrap_in_panel(self.push_load_file))
        hbox.addWidget(wrap_in_panel(self.text_warning))
        vbox2 = QtGui.QVBoxLayout()
        vbox2.addWidget(self.text_iter_count)
        vbox2.addWidget(self.text_frog_error)
        hbox.addWidget(wrap_in_panel(vbox2, 'Statistics'))
        vbox.addLayout(hbox)
        # second row
        hbox = QtGui.QHBoxLayout()
        hbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.continuous_button)
        hbox.addWidget(wrap_in_panel(hbox2, 'Iterate'))
        hbox.addWidget(wrap_in_panel(
            self.spin_redraw_period, 'Redraw period (s)'))
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.spin_bandpass_min)
        hbox2.addWidget(self.spin_bandpass_max)
        self.gbox_bandpass.setLayout(hbox2)
        hbox.addWidget(self.gbox_bandpass)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(self.check_update_gate)
        hbox2.addWidget(self.check_project_gate)
        hbox2.addWidget(QtGui.QLabel('Method:'))
        hbox2.addWidget(self.dropdown_algo)
        hbox2.addWidget(self.check_shift)
        hbox.addWidget(wrap_in_panel(hbox2, 'Reconstruction parameters'))
        hbox.addWidget(wrap_in_panel(self.alpha_generator, 'Test update'))
        hbox.addWidget(wrap_in_panel(self.beta_generator, 'Gate update'))
        vbox.addLayout(hbox)
        # third row
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(wrap_in_panel(self.viewer))
        vbox2 = QtGui.QVBoxLayout()
        vbox2.setAlignment(QtCore.Qt.AlignTop)
        vbox2.addWidget(self.push_auto_axis)
        vbox2.addWidget(self.colormap_selector)
        vbox2.addWidget(self.check_image_log10)
        hbox2 = QtGui.QHBoxLayout()
        self.check_image_log10.setLayout(hbox2)
        hbox2.addWidget(QtGui.QLabel('Min:'))
        hbox2.addWidget(self.spin_log10_min)
        vbox3 = QtGui.QVBoxLayout()
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Trace:'))
        hbox3.addWidget(self.text_trace_wl0)
        vbox3.addLayout(hbox3)
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Gate:'))
        hbox3.addWidget(self.text_gate_wl0)
        vbox3.addLayout(hbox3)
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Pulse:'))
        hbox3.addWidget(self.text_test_wl0)
        vbox3.addLayout(hbox3)
        vbox2.addWidget(wrap_in_panel(vbox3, 'Centre wavelength'))
        vbox3 = QtGui.QVBoxLayout()
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Gate:'))
        hbox3.addWidget(self.text_gate_fwhm)
        vbox3.addLayout(hbox3)
        hbox3 = QtGui.QHBoxLayout()
        hbox3.addWidget(QtGui.QLabel('Pulse:'))
        hbox3.addWidget(self.text_test_fwhm)
        vbox3.addLayout(hbox3)
        vbox2.addWidget(wrap_in_panel(vbox3, 'Pulse duration'))
        vbox2.addWidget(QtGui.QLabel('Phase fitting:'))
        vbox2.addWidget(self.test_fitter)
        vbox2.addWidget(self.gate_fitter)
        hbox.addWidget(wrap_in_panel(vbox2))
        vbox.addLayout(hbox)

        self.setLayout(vbox)
        self.colormap_selector.set_colormap('jet_white')
        self.raw_wavelengths = np.array([1, 2])
        self.raw_omega = 2 * np.pi * c / self.raw_wavelengths
        self.raw_z = np.array([0, 1])
        self.raw_trace = np.ones((2, 2))
        self.raw_trace_omega0 = 1
        self.gate_raw_wl = None
        self.gate_raw_omega = None
        self.gate_raw_spectrum = None
        self.gate_raw_omega0 = None
        self.test_omega0_inferred = None
        self.gate_frog_E = None
        self.gate_frog_omega = None
        self.set_test_spectrum()

    def set_input(self, wavelengths=np.array([1, 2]),
                  z=np.array([0, 1]), trace=np.ones((2, 2))):
        """Set input trace

        Args:
            wavelengths (np.array(float), optional): wavelength array
            z (np.array(float), optional): array of z positions in scan
            trace (np.array(float), optional): Shape (len(z),len(wavelengths))
                XFROG trace
        """
        self.raw_wavelengths = wavelengths
        self.raw_omega = 2 * np.pi * c / self.raw_wavelengths
        self.raw_z = z
        self.raw_trace = trace
        self.raw_trace_omega0 = moment(
            self.raw_omega, self.raw_trace.sum(0), 1)
        self.reset_reconstruction()

    def load_file(self):
        path = QtGui.QFileDialog.getOpenFileName()
        if not path:
            return
        with open(path, 'rb') as file:
            d = pickle.load(file)
        if 'acquisition' in d:
            acq = d['acquisition']
        else:
            acq = d
        self.set_input(acq['wavelengths'],
                       acq['scan_positions'],
                       acq['trace'])
        if 'reconstruction' in d:
            self.set_gate_spectrum(
                d['reconstruction']['gate_spectrum']['raw_wavelengths'],
                d['reconstruction']['gate_spectrum']['raw_spectrum'])

    def _reset_pressed(self):
        """Initiate manual reset
        Sets a flag instead of just re-setting, in order to let the current
        iteration finish"""
        self.reset_flag = True

    def reset_reconstruction(self):
        """Re-sets the reconstruction, either if the input trace has changed
        or upon request by the user"""
        if self.gate_raw_omega0 is None and self.gate_frog_E is None:
            self.text_warning.setText('Gate not set!')
            self.test_omega0_inferred = None
            return
        else:
            self.text_warning.setText('No warnings')

        raw_z = self.raw_z
        raw_trace = self.raw_trace
        if self.check_crop_left.isChecked():
            idx = self.spin_crop_left.value()
            raw_z = raw_z[idx:]
            raw_trace = raw_trace[idx:, :]
        if self.check_crop_right.isChecked():
            idx = self.spin_crop_right.value()
            raw_z = raw_z[:-idx]
            raw_trace = raw_trace[:-idx, :]
        # Delay axis (centred on 0)
        self.tau = 2 * raw_z / 2.998e-4
        self.tau0 = self.tau[raw_trace.sum(1).argmax()]
        if self.gbox_shift_t0.isChecked():
            self.tau0 += self.spin_shift_t0.value()
        self.tau -= self.tau0
        self.tau_samples = len(self.tau)

        # Time/frequency axis (centred on 0)
        if self.check_frequency_points_same.isChecked():
            omega_samples = len(self.raw_wavelengths)
        else:
            omega_samples = self.spin_frequency_points.value()
        if self.check_time_range_auto.isChecked():
            time_range = 4 * (self.tau.max() - self.tau.min())
        else:
            time_range = 2 * self.spin_time_range.value()
        self.t = np.linspace(-time_range / 2, time_range / 2, omega_samples)
        self.omega = fourier.conj_axis(self.t)

        # Interpolate measured trace onto new frequency grid
        self.measured = np.ones((self.tau_samples, omega_samples))
        for ii, tau in enumerate(self.tau):
            self.measured[ii, :] = interp1d(
                self.raw_omega - self.raw_trace_omega0,
                raw_trace[ii, :],
                bounds_error=False,
                fill_value=0)(self.omega)
        if self.measured.max() > 0:
            self.measured /= self.measured.max()

        # Create initial test pulse
        initial = self.dropdown_initial.currentText()
        if initial == 'Random':
            self.test_pulse = np.random.random(self.t.shape).astype(complex)
        elif initial == 'Zero':
            self.test_pulse = np.zeros(self.t.shape).astype(complex)

        # Set up fourier transform
        self.ftd = fourier.FTD(sign=1, x=self.t, k=self.omega)
        self.ft = self.ftd.trans
        self.ift = self.ftd.inv_trans

        # Create initial gate pulse
        if self.gate_frog_E is not None:
            self.gate_spectrum = interp1d(
                self.gate_frog_omega - self.gate_frog_omega0,
                np.abs(self.gate_frog_E)**2,
                bounds_error=False,
                fill_value=0,
                axis=0)(self.omega)
            gate_pulse_ft = interp1d(
                self.gate_frog_omega - self.gate_frog_omega0,
                self.gate_frog_E,
                bounds_error=False,
                fill_value=0)(self.omega)
            self.test_omega0_inferred = (self.gate_frog_omega0 +
                                         self.raw_trace_omega0)
            self.gate_pulse = self.ift(gate_pulse_ft)
        else:
            self.gate_spectrum = interp1d(
                self.gate_raw_omega - self.gate_raw_omega0,
                self.gate_raw_spectrum * (self.gate_raw_spectrum > 0),
                bounds_error=False,
                fill_value=0)(self.omega)
            self.test_omega0_inferred = (self.gate_raw_omega0 +
                                         self.raw_trace_omega0)
            self.gate_pulse = self.ift(np.sqrt(self.gate_spectrum))
            # self.gate_pulse = np.random.random(self.omega.shape)
        if self.gate_spectrum.max() > 0:
            self.gate_spectrum /= self.gate_spectrum.max()
        self.gate_spectrum = np.abs(self.gate_spectrum)

        if self.gate_frog_omega is not None:
            gomega0 = self.gate_frog_omega0
        else:
            gomega0 = self.gate_raw_omega0
        self.text_gate_wl0.setText('{0:5.2f} nm'.format(
            2*np.pi*c/gomega0))
        self.text_test_wl0.setText('{0:5.2f} nm'.format(
            2*np.pi*c/self.test_omega0_inferred))
        self.text_trace_wl0.setText('{0:5.2f} nm'.format(
            2*np.pi*c/self.raw_trace_omega0))

        self.recon_params = dict(
            time_range=time_range,
            time_range_auto=self.check_time_range_auto.isChecked(),
            omega_samples=omega_samples,
            omega_samples_same=self.check_frequency_points_same.isChecked(),
            tau0=self.tau0,
            tau0_shift=(
                self.spin_shift_t0.value() if self.gbox_shift_t0.isChecked
                else 0),
            initial_pulse=initial,
            raw_trace_omega0=self.raw_trace_omega0,
            gate_raw_omega0=self.gate_raw_omega0,
            test_omega0_inferred=self.test_omega0_inferred,
            thresholding=self.check_threshold.isChecked(),
            threshold_val=self.spin_threshold.value()
        )
        # Re-set diagnostics
        self.min_error = np.inf
        self.iter_count = 0
        self.errors = []
        self.last_redraw = datetime(2000, 1, 1)
        self.update_reconstructed()
        self.update_arrays()
        self.update_plots()
        self.update_test_ref_plot()

    def taushift(self, Et, tau):
        """Shift a given pulse in the time domain by an amount tau

        Args:
            Et (np.array(float)): Field as fct of time
            tau (float): Time by which to shift Et

        Returns:
            np.array(float): Shifted field
        """
        return self.ift(self.ft(Et) * np.exp(1j * self.omega * tau))

    def do_iteration(self):
        """Do a single iteration of the ptychographic algorithm"""
        alpha = self.alpha_generator.get_alpha()
        beta = self.beta_generator.get_alpha()
        for ii in np.random.permutation(self.tau_samples):
            algorithm = self.dropdown_algo.currentText()
            # Shift both gate and test by current delay value:
            gate_shift = self.taushift(self.gate_pulse, self.tau[ii])
            test_prev = self.test_pulse.copy()

            # Calculate XFROG trace slice from current estimates:
            Psi = np.conj(gate_shift) * self.test_pulse
            Psift = self.ft(Psi)
            # Replace amplitude with that of the measured trace:
            Phi = np.exp(1j * np.angle(Psift))
            if self.check_threshold.isChecked():
                meas = self.measured[ii, :] * (self.measured[ii, :]
                                               > self.spin_threshold.value())
            else:
                meas = self.measured[ii, :]
            amp = np.sqrt(np.abs(meas))
            Phi = amp * Phi
            # Phi[no_support] = (
            # fgamma(np.real(Psift[no_support])) +
            # 1j*fgamma(np.imag(Psift[no_support])))
            Psi_new = self.ift(Phi)
            # Weight function times difference between traces:
            if algorithm == 'ePIE':
                tmp = (alpha
                       * divide0(gate_shift, (np.abs(gate_shift)**2).max())
                       * (Psi_new - Psi))
            elif algorithm == 'rPIE':
                tmp = (divide0(gate_shift,
                               ((1-alpha)*np.abs(gate_shift)**2
                                + alpha*(np.abs(gate_shift)**2).max()))
                       * (Psi_new - Psi))
            self.test_pulse += tmp.astype(complex)

        # Update gate pulse:
        if self.check_update_gate.isChecked():
            if algorithm == 'ePIE':
                tmp = (beta
                       * divide0(test_prev,
                                 (np.abs(test_prev)**2).max())
                       * np.conj(Psi_new - Psi))
            elif algorithm == 'rPIE':
                tmp = (divide0(test_prev,
                               ((1-beta)*np.abs(test_prev)**2
                                + beta*(np.abs(test_prev)**2).max()))
                       * np.conj(Psi_new - Psi))
            gate_shift += tmp.astype(complex)
            if self.check_project_gate.isChecked():
                gate_f = (np.sqrt(self.gate_spectrum)
                          * np.exp(1j*np.angle(self.ft(gate_shift))))
                gate_shift = self.ift(gate_f)
            self.gate_pulse = self.taushift(gate_shift, -self.tau[ii])

        # Shift pulses to t=0 if requested:
        if self.check_shift.isChecked():
            if self.check_update_gate.isChecked():
                self.gate_pulse = self.taushift(
                    self.gate_pulse,
                    -self.t[np.abs(self.gate_pulse).argmax()])
            self.test_pulse = self.taushift(
                self.test_pulse,
                -self.t[np.abs(self.test_pulse).argmax()])

        def errfun_window(x, x_min, x_max, width):
            return 0.5*(
                erf((x-x_min)/width) + erfc((x-x_max)/width) - 1)
        if self.gbox_bandpass.isChecked():
            tmin = self.spin_bandpass_min.value()
            tmax = self.spin_bandpass_max.value()
            window = errfun_window(self.t, tmin, tmax, 5)
            self.test_pulse *= window

        self.iter_count += 1
        self.text_iter_count.setText('Iterations: {0}'.format(self.iter_count))

        if self.reset_flag:
            self.reset_flag = False
            self.reset_reconstruction()

        # Only redraw if the redraw period has passed:
        if ((datetime.now() - self.last_redraw).total_seconds()
                > self.spin_redraw_period.value()):
            self.update_reconstructed()
            self.update_arrays()
            self.update_plots()
            self.update_phase_fits()

    def update_reconstructed(self):
        """Update the reconstructed trace given the current estimates of
        test and gate pulses"""
        self.reconstructed = np.ones_like(self.measured)
        for ii, taui in enumerate(self.tau):
            gate_shift = self.taushift(self.gate_pulse, taui)
            self.reconstructed[ii, :] = np.abs(
                self.ft(np.conj(gate_shift) * self.test_pulse))**2
        meas = norm_max(self.measured)
        rec = norm_max(self.reconstructed)
        mu = (meas*rec).sum() / (rec**2).sum()
        err = np.sqrt(1/rec.size * ((meas-mu*rec)**2).sum())
        self.errors.append(err)

    def update_arrays(self):
        def pulse_dict(Et, omega0):
            Ef = fourier.trans(self.t, 1, Et, self.omega)
            to, Eto, _ = fourier.oversample(self.t, Et, 2)
            omegao, Efo, _ = fourier.oversample(self.omega, Ef, 2)

            def zeroed_phase(t, E, t0):
                phi = np.unwrap(np.angle(E))
                return phi - phi[np.abs(t-t0).argmin()]

            return dict(
                t=self.t,
                to=to,
                omega=self.omega+omega0,
                omegao=omegao+omega0,
                omega0=omega0,
                wl=2*np.pi*c/(self.omega+omega0),
                wlo=2*np.pi*c/(omegao+omega0),
                wl0=2*np.pi*c/omega0,
                Et=Et,
                Eto=Eto,
                It=np.abs(Et)**2,
                Ito=np.abs(Eto)**2,
                phit=zeroed_phase(self.t, Et, 0),
                phito=zeroed_phase(to, Eto, 0),
                Ef=Ef,
                Efo=Efo,
                If=np.abs(Ef)**2,
                Ifo=np.abs(Efo)**2,
                phif=zeroed_phase(self.omega, Ef, 0),
                phifo=zeroed_phase(omegao, Efo, 0),
            )

        self.test = pulse_dict(self.test_pulse, self.test_omega0_inferred)
        if self.gate_frog_omega is not None:
            omega0 = self.gate_frog_omega0
        else:
            omega0 = self.gate_raw_omega0
        self.gate = pulse_dict(self.gate_pulse, omega0)

    def update_plots(self):
        """Update all plots"""
        if self.check_threshold.isChecked():
            measured = self.measured * (
                self.measured > self.spin_threshold.value())
        else:
            measured = self.measured
        if self.check_image_log10.isChecked():
            try:
                meas_log10 = log10_bounded(measured)
            except ValueError:
                meas_log10 = np.zeros_like(measured)
            self.viewer.set_measured(self.tau, self.omega,
                                     meas_log10)
            try:
                rec_log10 = log10_bounded(self.reconstructed)
            except ValueError:
                rec_log10 = np.zeros_like(self.reconstructed)
            self.viewer.set_reconstructed(self.tau, self.omega,
                                          rec_log10)
            for img in self.viewer.images.values():
                img.setLevels((self.spin_log10_min.value(), 0))
        else:
            self.viewer.set_measured(self.tau, self.omega, (self.measured))
            self.viewer.set_reconstructed(
                self.tau, self.omega, (self.reconstructed))

        self.viewer.lines['test']['time']['amp'].setData(
            self.test['to'], self.test['Ito']/self.test['Ito'].max())

        self.viewer.lines['test']['time']['phase'].setData(
            self.test['to'], self.test['phito'])

        self.viewer.lines['test']['freq']['amp'].setData(
            self.test['wlo'], norm_max(self.test['Ifo']))

        self.viewer.lines['test']['freq']['phase'].setData(
            self.test['wlo'], self.test['phifo'])

        self.viewer.lines['gate']['time']['amp'].setData(
            self.gate['to'], self.gate['Ito']/self.gate['Ito'].max())

        self.viewer.lines['gate']['time']['phase'].setData(
            self.gate['to'], self.gate['phito'])

        self.viewer.lines['gate']['freq']['amp'].setData(
            self.gate['wlo'], norm_max(self.gate['Ifo']))

        self.viewer.lines['gate']['freq']['phase'].setData(
            self.gate['wlo'], self.gate['phifo'])

        if self.gate_frog_E is not None:
            self.viewer.lines['gate']['freq']['amp_ref'].setData(
                self.gate_frog_wl, self.gate_frog_spectrum)
        else:
            self.viewer.lines['gate']['freq']['amp_ref'].setData(
                self.gate_raw_wl, self.gate_raw_spectrum)

        self.text_frog_error.setText('Error: {0:7.5f}'.format(self.errors[-1]))
        self.text_gate_fwhm.setText('{0:.2f} fs'.format(
            fwhm(self.gate['to'], self.gate['Ito'])))
        self.text_test_fwhm.setText('{0:.2f} fs'.format(
            fwhm(self.test['to'], self.test['Ito'])))

        self.last_redraw = datetime.now()

    def update_phase_fits(self):
        self.gate_fitter.set_input(self.gate['omegao']-self.gate['omega0'],
                                   self.gate['phifo'],
                                   self.gate['Ifo'])
        self.test_fitter.set_input(self.test['omegao']-self.test['omega0'],
                                   self.test['phifo'],
                                   self.test['Ifo'])
        self.viewer.lines['gate']['freq']['phase_fit'].setData(
            self.gate['wlo'], self.gate_fitter.get_fit_curve())
        self.viewer.lines['test']['freq']['phase_fit'].setData(
            self.test['wlo'], self.test_fitter.get_fit_curve())

    def auto_axis_limits(self):
        self.viewer.auto_range()

    def set_gate_spectrum(self, wavelengths, spectrum):
        self.gate_raw_wl = wavelengths
        self.gate_raw_omega = 2 * np.pi * c / self.gate_raw_wl
        self.gate_raw_spectrum = divide0(spectrum, spectrum.max())
        self.gate_raw_omega0 = moment(
            self.gate_raw_omega, self.gate_raw_spectrum, 1)
        self.gate_frog_E = None
        self.gate_frog_omega = None
        self.reset_reconstruction()

    def set_gate_pulse(self, omega, Ef):
        self.gate_frog_omega = omega.squeeze()
        self.gate_frog_E = Ef.squeeze()
        self.gate_frog_omega0 = moment(
            omega, np.abs(Ef)**2, 1)
        self.gate_frog_spectrum = np.abs(Ef.squeeze())**2
        self.gate_frog_spectrum = divide0(self.gate_frog_spectrum,
                                          self.gate_frog_spectrum.max())
        self.gate_frog_wl = 2*np.pi*c/self.gate_frog_omega.squeeze()
        self.reset_reconstruction()

    def set_test_spectrum(self, wavelengths=None, spectrum=None):
        self.test_raw_wl = wavelengths
        self.test_raw_spectrum = spectrum
        if any((wavelengths is None, spectrum is None)):
            self.test_spectrum = None
            self.update_test_ref_plot()
            return
        self.test_raw_omega = 2*np.pi*c / self.test_raw_wl
        self.update_test_ref_plot()

    def update_test_ref_plot(self):
        if (self.test_raw_spectrum is None
                or self.test_omega0_inferred is None):
            self.viewer.lines['test']['freq']['amp_ref'].hide()
            return
        self.test_spectrum = interp1d(
            self.test_raw_omega - self.test_omega0_inferred,
            self.test_raw_spectrum,
            bounds_error=False,
            fill_value=0)(self.omega)
        self.test_spectrum = divide0(self.test_spectrum,
                                     self.test_spectrum.max())
        self.viewer.lines['test']['freq']['amp_ref'].setData(
            self.test_raw_wl, norm_max(self.test_raw_spectrum))
        self.viewer.lines['test']['freq']['amp_ref'].show()

    def _frequency_points_enable(self, val):
        self.spin_frequency_points.setEnabled(not val)

    def _time_range_enable(self, val):
        self.spin_time_range.setEnabled(not val)



def main():
    qapp = QtGui.QApplication(sys.argv)
    from hardware.qt.mock import XFROG
    mock_xfrog = XFROG()
    o = ScanningPtychoXFROG(mock_xfrog.spectrometer, mock_xfrog.stage)
    o.reconstructor.set_gate_spectrum(
        mock_xfrog.wl, mock_xfrog.gate_spectrum)
    o.reconstructor.set_test_spectrum(
        mock_xfrog.wl, mock_xfrog.test_spectrum)
    o.acquirer.scan_controls.spin_range.setValue(400)
    o.tabs.setCurrentIndex(2)
    o.reconstructor.viewer.lines['gate']['freq']['phase_ref'].setData(
        mock_xfrog.wl, mock_xfrog.gate_phase)
    o.reconstructor.viewer.lines['test']['freq']['phase_ref'].setData(
        mock_xfrog.wl, mock_xfrog.test_phase)
    o.reconstructor.viewer.lines['gate']['time']['amp_ref'].setData(
        mock_xfrog.t, np.abs(mock_xfrog.gate)**2)
    o.reconstructor.viewer.lines['test']['time']['amp_ref'].setData(
        mock_xfrog.t, np.abs(mock_xfrog.test)**2/(np.abs(mock_xfrog.test)**2).max())
    o.show()
    o.acquirer.run()
    qapp.exec()


if __name__ == '__main__':
    if QtGui.QApplication.instance() is None:
        main()
    else:
        from hardware.qt.mock import XFROG
        mock_xfrog = XFROG()
        o = ScanningPtychoXFROG(mock_xfrog.spectrometer, mock_xfrog.stage)
        o.show()
        o.reconstructor.set_gate_spectrum(
            mock_xfrog.wl, mock_xfrog.gate_spectrum)
        o.reconstructor.set_test_spectrum(
            mock_xfrog.wl, mock_xfrog.test_spectrum)
        o.acquirer.scan_controls.spin_range.setValue(400)
        o.acquirer.run()
        o.tabs.setCurrentIndex(2)
