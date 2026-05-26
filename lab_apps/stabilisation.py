import os
import sys
import logging
from PyQt5 import QtGui, QtWidgets, QtCore
from PyQt5.QtWidgets import QDialog
from collections import deque, namedtuple
from shutil import copyfile
from datetime import datetime
import yaml
import numpy as np
import scipy.io
import pyqtgraph_extended as pg
from lab_apps.gui_elements import (
    CameraImageViewer, ReferenceControls, ContinuousButton, wrap_in_panel)
from lab_apps.image_processing import ImageProcessorStd_Compact
from hardware.qt import CameraWidget, MotorisedMirrorButtonsWidget
from mathx.mathx import xcorr_fft_2d, xcorr_fft_1d
from hardware.Juno_power_meter.qt import PowerMeterReader
import hardware.Juno_power_meter.ReadPowermeter as qpr
from hardware.webcam import WebcamWidget
from hardware.picomotor import (NewFocus8742MirrorWidget,
                                NewFocus8742Mirror,
                                NewFocus8742)
from hardware.piezomotor import (KCubeMirrorWidget,
                                KCubeMirror,
                                KCubePiezo)
import ctypes as c
# from IPython import embed
logger = logging.getLogger(__name__)
# logger.setLevel(logging.DEBUG)


class BeamStabiliser(QtGui.QWidget):
    """Single point beam stabiliser using a camera and motorised mirror.
    Constructor input:

    mirror_widget:
        Instance of a subclass of lab_apps.gui_elements::MotorisedMirrorWidget.
        This bundles two axes of a controller or even two different controllers
        into a mirror mount with defined
        horizontal and vertical movement direction.
        An implemented example can be found in
        hardware.picomotor.qt::NewFocus8742MirrorWidget
    camera_widget:
        Instance of a subclass of hardware.qt.CameraWidget
    path:
        Base path for beam stabiliser reference and config data.
        "Defaults to [User]\Documents\BeamStabiliser"
    tag:
        Identifier for the particular instance.
        A subfolder in "path" will be created with
        this name for reference and config data.
        Defaults to "test"
    """

    def __init__(self,
                 mirror_widget,
                 camera_widget,
                 path=None,
                 tag='test',
                 is_child=False,
                 parent=None):
        super().__init__()
        if path is None:
            self.path = os.path.join(
                os.path.expanduser('~'), 'Documents', 'BeamStabiliser', tag)
        else:
            self.path = os.path.join(path, tag)
        self.camera_widget = camera_widget
        self.camera_widget.setWindowTitle('Camera settings: {0}'.format(tag))
        self.mirror_widget = mirror_widget
        # Construct GUI parts
        self.viewer = CameraImageViewer(show_buffer_controls=False)
        self.reference_controls = ReferenceControls()
        self.continuous_button = ContinuousButton(
            self.camera_widget.acquire_image,
            condition=lambda: self.camera_widget.online)
        self.image_processor = ImageProcessorStd_Compact(
            self.camera_widget, text='Img Proc')
        self.feedback_widget = StabiliserFeedbackWidget(
            self.mirror_widget, self.image_processor)
        # Button to show camera settings:
        self.push_camera_widget_show = QtGui.QPushButton('Camera')
        self.push_save_config = QtGui.QPushButton('Save Config')
        # Layout GUI parts
        vbox = QtGui.QVBoxLayout()
        vbox.addWidget(wrap_in_panel(self.viewer, tag))
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        vboxL = QtGui.QVBoxLayout()
        vboxL.addWidget(wrap_in_panel(self.mirror_widget, 'Mirror'))
        hbox2 = QtGui.QHBoxLayout()
        vboxL.addWidget(wrap_in_panel(hbox2, 'Settings'))
        hbox2.addWidget(self.push_camera_widget_show)
        hbox2.addWidget(self.image_processor)
        hbox2.addWidget(self.push_save_config)
        vboxL.addWidget(wrap_in_panel(self.continuous_button))
        hbox.addLayout(vboxL)
        vboxR = QtGui.QVBoxLayout()
        vboxR.addWidget(wrap_in_panel(self.reference_controls, 'Reference'))
        vboxR.addWidget(wrap_in_panel(self.feedback_widget, 'Feedback'))
        hbox.addLayout(vboxR)
        self.setLayout(vbox)

        self.push_camera_widget_show.clicked.connect(self.camera_widget.show)
        self.push_save_config.clicked.connect(self.save_config_file)

        self.reference_controls.setButton.clicked.connect(self.ref_set)
        self.reference_controls.clearButton.clicked.connect(self.ref_clear)
        self.reference_controls.loadButton.clicked.connect(self.ref_load)
        self.reference_controls.saveButton.clicked.connect(self.ref_save)

        self.image_processor.image_acquired.connect(self.update)

        # dict containing current image
        self.current = {'x': None, 'y': None, 'image': None, 'datetime': None}
        # dict containing reference
        self.reference = {'x': None, 'y': None,
                          'image': None, 'datetime': None, 'path': None}
        # Plotting lines for reference marginals (in green)
        self.reference_lines = dict(
            h=self.viewer.mainplot.plots['horz'].plot(pen=pg.mkPen('g')),
            v=self.viewer.mainplot.plots['vert'].plot(pen=pg.mkPen('g')))
        # Crosshairs to show reference and current positions
        self.crosshairs = dict(
            current=dict(
                h=pg.InfiniteLine(angle=0, pen=pg.mkPen('r')),
                v=pg.InfiniteLine(pen=pg.mkPen('r'))),
            reference=dict(
                h=pg.InfiniteLine(angle=0, pen=pg.mkPen('g')),
                v=pg.InfiniteLine(pen=pg.mkPen('g'))))
        for key1 in ['current', 'reference']:
            for key2 in ['h', 'v']:
                self.viewer.mainplot.plots['image'].addItem(
                    self.crosshairs[key1][key2])

        # If "current" is clicked in image cropper, take axis limits
        self.image_processor.processorStd.Cropper.current.clicked.connect(
            self.clicked_crop_current)
        self.image_processor.processorStd.Cropper.current.setEnabled(True)

        # If we are part of a TwoPointStabiliser or similar, is_child=True
        if not is_child:
            self.mirror_widget.controller_widget.rescan()
            self.load_config_file()
        else:
            self.continuous_button.hide()

        self._update_ref()
        self._update_crosshairs()

    def update(self):
        """Update plots and crosshairs"""
        self.current['image'] = self.image_processor.image
        self.current['x'] = self.image_processor.x
        self.current['y'] = self.image_processor.y
        self.current['datetime'] = self.image_processor.datetime.strftime(
            '%Y%m%d_%H%M%S_%f')
        if self.reference_controls.showCheck.isChecked():
            self.viewer.setImage(
                self.reference['x'],
                self.reference['y'],
                self.reference['image'])
        else:
            self.viewer.setImage(
                self.current['x'],
                self.current['y'],
                self.current['image'])
        self._update_crosshairs()

    def ref_set(self):
        """Button callback to set reference"""
        #self.reference = self.current.copy()
        self.reference.update(self.current)
        
        # Always generate a datetime string when setting reference
        self.reference['datetime'] = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self.save_ref_to_file()
        self._update_ref()

    def ref_clear(self):
        """Button callback to clear reference"""
        self.reference = {'x': None, 'y': None,
                          'image': None, 'datetime': None, 'path': None}
        self._update_ref()

    def ref_load(self):
        """Button callback for reference loading"""
        path, _ = QtGui.QFileDialog.getOpenFileName(directory=self.path)
        if path:
            self.load_ref_from_file(path)

    def ref_save(self):
        """Button callback for reference saving"""
        path, _ = QtGui.QFileDialog.getSaveFileName(directory=self.path)
        if path:
            self.save_ref_to_file(path)

    def save_ref_to_file(self, path=None):
        """Save reference to file"""

        if path is None:
            if not os.path.isdir(self.path):
                os.makedirs(self.path)

            dt = self.reference['datetime']
            savepath = os.path.join(self.path, f'ref_{dt}.mat')
        else:
            savepath = path

        self.reference['path'] = savepath

        # Convert None values safely for MATLAB
        clean_dict = {
            k: (np.array([]) if v is None else v)
            for k, v in self.reference.items()
        }

        scipy.io.savemat(savepath, clean_dict, do_compression=True)

    def load_ref_from_file(self, path=None):
        """Load reference from file"""
        if path is None:
            # Loads latest entry from standard path (/logpath/references/)
            if not os.path.isdir(self.path):
                self.reference = {'x': None, 'y': None,
                                  'image': None, 'datetime': None,
                                  'path': None}
                return
            contents = os.listdir(self.path)
            if contents:
                # find latest reference file by extracting date from filename
                files = [c for c in contents if c.endswith('.mat')]
                if not files:
                    return
                # remove ref_ and .mat from filename and convert to datetime
                timestamps = [datetime.strptime(
                    f[4:-4], '%Y%m%d_%H%M%S_%f') for f in files]
                timestamps = sorted(timestamps)
                path_latest = os.path.join(
                    self.path,
                    'ref_'+timestamps[-1].strftime('%Y%m%d_%H%M%S_%f')+'.mat')
                fload = scipy.io.loadmat(path_latest)
                self.reference = {'x': fload.get('x'),
                                  'y': fload.get('y'),
                                  'image': fload.get('image'),
                                  'datetime': str(fload.get('datetime', [''])[0]),
                                  'path': path_latest}
            else:
                # if no files are found, no reference is available
                self.reference = {'x': None, 'y': None,
                                  'image': None, 'datetime': None,
                                  'path': None}
            self._update_ref()
        elif path:
            # Loads user-specified (via command, not GUI) file
            fload = scipy.io.loadmat(path)
            self.reference = {'x': fload.get('x'),
                              'y': fload.get('y'),
                              'image': fload.get('image'),
                              'datetime': str(fload.get('datetime', [''])[0]),
                              'path': path
                              }
            self._update_ref()

    def _update_ref(self):
        # self.reference has changed, need to propagate that change
        self.feedback_widget.set_reference(self.reference)
        if self.reference['x'] is None:
            self.reference_lines['v'].clear()
            self.reference_lines['h'].clear()
            self._hide_crosshairs()
        else:
            h_data = self.reference['image'].sum(1)
            v_data = self.reference['image'].sum(0)
            self.reference_lines['v'].setData(
                v_data, self.reference['y'].squeeze())
            self.reference_lines['h'].setData(
                self.reference['x'].squeeze(), h_data)
            self._show_crosshairs()

    def _update_crosshairs(self):
        dist_x = (self.feedback_widget.dist_x if self.feedback_widget.dist_x
                  else 0)
        dist_y = (self.feedback_widget.dist_y if self.feedback_widget.dist_y
                  else 0)
        pos_x = self.crosshairs['reference']['v'].value()+dist_x
        pos_y = self.crosshairs['reference']['h'].value()+dist_y
        self.crosshairs['current']['h'].setValue(pos_y)
        self.crosshairs['current']['v'].setValue(pos_x)
        if self.reference['x'] is not None:
            ref_x = self.reference['x'].squeeze()[self.reference['image'].sum(
                1).argmax()].squeeze() + self.feedback_widget.offset[0]
            ref_y = self.reference['y'].squeeze()[self.reference['image'].sum(
                0).argmax()].squeeze() + self.feedback_widget.offset[1]
            self.crosshairs['reference']['h'].setValue(ref_y)
            self.crosshairs['reference']['v'].setValue(ref_x)

    def _show_crosshairs(self):
        self.crosshairs['current']['h'].show()
        self.crosshairs['current']['v'].show()
        self.crosshairs['reference']['h'].show()
        self.crosshairs['reference']['v'].show()

    def _hide_crosshairs(self):
        self.crosshairs['current']['h'].hide()
        self.crosshairs['current']['v'].hide()
        self.crosshairs['reference']['h'].hide()
        self.crosshairs['reference']['v'].hide()

    def get_config(self):
        return dict(camera=self.camera_widget.get_config(),
                    image_processor=self.image_processor.get_config(),
                    viewer=self.viewer.get_config(),
                    feedback=self.feedback_widget.get_config(),
                    mirror=self.mirror_widget.get_config(),
                    ref_file=self.reference['path'])

    def set_config(self, config):
        if 'camera' in config:
            self.camera_widget.set_config(config['camera'])
        if 'feedback' in config:
            self.feedback_widget.set_config(config['feedback'])
        if 'image_processor' in config:
            self.image_processor.set_config(config['image_processor'])
        if 'viewer' in config:
            self.viewer.set_config(config['viewer'])
        if 'mirror' in config:
            self.mirror_widget.set_config(config['mirror'])
        if 'ref_file' in config:
            self.load_ref_from_file(config['ref_file'])

    def save_config_file(self):
        if not os.path.isdir(self.path):
            os.makedirs(self.path)
        contents = os.listdir(self.path)
        files = [c for c in contents if c.endswith('config.yml')]
        if files:
            copyfile(os.path.join(self.path, files[0]), os.path.join(
                self.path, 'config.yml.backup'))
        with open(os.path.join(self.path, 'config.yml'), 'w') as file:
            yaml.dump(self.get_config(), file, default_flow_style=False)

    def load_config_file(self):
        if not os.path.isdir(self.path):
            return
        contents = os.listdir(self.path)
        files = [c for c in contents if c.endswith('config.yml')]
        if files:
            with open(os.path.join(self.path, 'config.yml'), 'r') as file:
                config = yaml.safe_load(file)
                if config is None:
                    config = {}
                    print('config.yml file is empty')
                self.set_config(config)

    def clicked_crop_current(self):
        rect = self.viewer.mainplot.plots['image'].viewRect()
        self.image_processor.processorStd.Cropper.set_lims(
            xmin=rect.left(),
            xmax=rect.right(),
            ymin=rect.top(),
            ymax=rect.bottom())

    def closeEvent(self, event):
        self.save_config_file()
        event.accept()


class StabiliserFeedbackWidget(QtGui.QWidget):
    """Widget with two functions:
            1. Display information and controls
               for a single-point beam-stabiliser
            2. Calculate PI(D) control signal from reference and
               input images and move mirror mount accordingly
    Constructor inputs:
        mirror: Instance of subclass of hardware::MotorisedMirror
                (can be hardware.qt::MotorisedMirrorWidget
                since that subclasses MotorisedMirror)
        camera: Instance of subclass of hardware::Camera.
                Note this can be an ImageProcessor or CameraWidget,
                as these are also Cameras
    """

    def __init__(self, mirror, camera, parent=None):
        super().__init__(parent=parent)
        # Construct parts of the GUI
        self.check_active = QtGui.QCheckBox('Active')
        self.status_text = QtGui.QLabel(' ... ')
        self.status_text.setMinimumWidth(200)
        self.spin_P = QtWidgets.QDoubleSpinBox()
        self.spin_I = QtWidgets.QDoubleSpinBox()
        self.spin_buffer = QtGui.QSpinBox()
        self.spin_max_dist = QtGui.QSpinBox()
        self.spin_min_steps = QtGui.QSpinBox()
        self.dropdown_method = QtGui.QComboBox()
        self.dropdown_method.addItems(['2D XCorr', '1D XCorr', 'Peak'])
        self.spin_min_sig = QtGui.QSpinBox()
        self.spin_min_sig.setRange(0, 100)
        self.spin_min_sig.setValue(80)
        self.dropdown_min_sig = QtGui.QComboBox()
        self.dropdown_min_sig.addItems(['sum', 'sum^2', 'peak'])
        self.spin_offset_x = QtGui.QSpinBox()
        self.spin_offset_x.setRange(-1000, 1000)
        self.spin_offset_y = QtGui.QSpinBox()
        self.spin_offset_y.setRange(-1000, 1000)
        # Arrange parts of GUI
        vbox = QtGui.QVBoxLayout()
        # Active check and status text
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.addWidget(wrap_in_panel(self.check_active))
        hbox.addWidget(wrap_in_panel(self.status_text))
        # PID controls
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.setSpacing(0)
        hbox.addWidget(wrap_in_panel(self.spin_P, 'P'))
        hbox.addWidget(wrap_in_panel(self.spin_I, 'I'))
        hbox.addWidget(wrap_in_panel(self.spin_buffer, 'Buffer'))
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.setSpacing(0)
        hbox.addWidget(wrap_in_panel(self.dropdown_method, 'Method'))
        hbox_off = QtGui.QHBoxLayout()
        hbox_off.addWidget(QtGui.QLabel("x:"))
        hbox_off.addWidget(self.spin_offset_x)
        hbox_off.addWidget(QtGui.QLabel("y:"))
        hbox_off.addWidget(self.spin_offset_y)
        hbox.addWidget(wrap_in_panel(hbox_off, "Offset"))
        # Limiting settings
        hbox = QtGui.QHBoxLayout()
        vbox.addLayout(hbox)
        hbox.setSpacing(0)
        hbox.addWidget(wrap_in_panel(self.spin_max_dist, 'Max Dist'))
        hbox.addWidget(wrap_in_panel(self.spin_min_steps, 'Min steps'))
        hbox_thresh = QtGui.QHBoxLayout()
        hbox_thresh.addWidget(self.dropdown_min_sig)
        hbox_thresh.addWidget(self.spin_min_sig)
        hbox.addWidget(wrap_in_panel(hbox_thresh, 'Threshold (%)'))
        self.setLayout(vbox)

        for spin in [self.spin_P, self.spin_I]:
            spin.setSingleStep(0.05)
            spin.setValue(0.5)
            spin.setMaximum(100)
            spin.setMaximum(10000)
        self.spin_max_dist.setValue(50)
        self.spin_min_steps.setValue(1)
        self.spin_buffer.setValue(10)
        self.spin_buffer.setMinimum(1)
        self.spin_buffer.valueChanged.connect(self._update_buffer_length)

        f = QtGui.QFont()
        f.setPointSize(10)
        self.status_text.setFont(f)

        self.mirror = mirror
        self.camera = camera
        self.camera.image_acquired.connect(self.feedback)
        self.current = {'x': None, 'y': None, 'image': None, 'datetime': None}
        self.reference = {'x': None, 'y': None,
                          'image': None, 'datetime': None, 'path': None}
        # collections.deque with set maxlen automatically forms a circular
        # buffer, which is not padded with 0s so taking average is easy.
        self.dist_buffer_x = deque(maxlen=self.spin_buffer.value())
        self.dist_buffer_y = deque(maxlen=self.spin_buffer.value())
        self.dist_x = None
        self.dist_y = None

    def feedback(self):
        """Run feedback routine. Called whenever self.camera acquires a new image

        Returns:
            None
        """
        self.current['image'] = self.camera.image
        self.current['x'] = self.camera.x
        self.current['y'] = self.camera.y
        self.current['datetime'] = datetime.strftime(
            datetime.now(),'%Y%m%d_%H%M%S_%f')
        # Check if current and reference are OK (both exist, same shape)
        # if there is no reference, no work to be done
        if self.reference['x'] is None:
            self.status_text.setText('No reference')
            self.status_text.setStyleSheet("background-color:Red;")
            return
        # ref and img need to be same shape for comparison to make sense
        if self.reference['image'].shape != self.current['image'].shape:
            self.status_text.setText('Inconsistent shapes')
            self.status_text.setStyleSheet("background-color:Red;")
            return
        enough, percentage = self._signal_threshold()
        # do not move if the signal is too low
        if not enough:
            self.status_text.setText(
                'Low signal: {0:1.0f}% of ref'.format(percentage))
            self.status_text.setStyleSheet("background-color:Red;")
            return
        # Calculate distance and steps and move if necessary
        self.dist_x, self.dist_y, steps_x, steps_y = self._calc_steps()
        # calculate total distance
        dist = np.sqrt(np.abs(self.dist_x)**2 + np.abs(self.dist_y)**2)
        # if total dist is too large, don't do anything
        if dist > self.spin_max_dist.value():
            self.status_text.setText(
                '{:1.0f} px away from reference, too far'.format(dist))
            self.status_text.setStyleSheet("background-color:Red;")
            return
        # if steps are below minimum, set to 0
        steps_x = (steps_x if np.abs(steps_x) >=
                   self.spin_min_steps.value() else 0)
        steps_y = (steps_y if np.abs(steps_y) >=
                   self.spin_min_steps.value() else 0)
        if self.check_active.isChecked():
            # if either steps_x or steps_y are nonzero, move
            if any([steps_x, steps_y]):
                self.status_text.setText(
                    'Moving ({0},{1})'.format(steps_x, steps_y))
                self.status_text.setStyleSheet("background-color:Green;")
                logging.debug('Moving ({0},{1})'.format(steps_x, steps_y))
                if steps_x:
                    ret_h = self.mirror.move('h', steps_x)
                else:
                    ret_h = True
                if steps_y:
                    ret_v = self.mirror.move('v', steps_y)
                else:
                    ret_v = True
                if not (ret_h and ret_v):
                    self.status_text.setText('Motor error or not online')
                    self.status_text.setStyleSheet("background-color:Red;")
            else:  # otherwise don't move
                self.status_text.setText('No move')
                self.status_text.setStyleSheet("background-color:Green;")
        else:  # If we're not active
            if any([steps_x, steps_y]):
                self.status_text.setText(
                    'Would have moved ({0},{1})'.format(steps_x, steps_y))
                self.status_text.setStyleSheet("background-color:Green;")
            else:
                self.status_text.setText(
                    'Would not have moved')
                self.status_text.setStyleSheet("background-color:Green;")

    def _calc_steps(self):
        """Calculate the distance from the reference and steps
        to be taken based on the reference and input images and selected method

        Returns:
            tuple: Distance and steps (d_x, d_y, s_x, s_y)

        Raises:
            ValueError: Raised if unknown method is selected
        """
        method = self.dropdown_method.currentText()
        # Cross-correlation by fourier transform method (mathx.xcorr_fft)
        if method == '2D XCorr':
            xc = xcorr_fft_2d(
                self.current['image'], self.reference['2d_ft'], b_ft=True)
            shift = np.unravel_index(np.abs(xc).argmax(), xc.shape)
            x_mean = 0.5*(self.current['x'].max() + self.current['x'].min())
            dist_x = self.current['x'].squeeze()[shift[0]] - x_mean
            y_mean = 0.5*(self.current['y'].max() + self.current['y'].min())
            dist_y = self.current['y'].squeeze()[shift[1]] - y_mean
        # Simply taking the distance between peaks of the marginals
        elif method == 'Peak':
            peak_x_idx = self.current['image'].sum(1).argmax()
            peak_y_idx = self.current['image'].sum(0).argmax()
            cur_x = self.current['x'][peak_x_idx].squeeze()
            cur_y = self.current['y'][peak_y_idx].squeeze()
            dist_x = cur_x - self.reference['marg_x_peak']
            dist_y = cur_y - self.reference['marg_y_peak']
        # Taking cross correlation of marginals (much faster than 2d)
        elif method == '1D XCorr':
            cur_marg_x = self.current['image'].sum(1)
            cur_marg_y = self.current['image'].sum(0)
            xc_x = xcorr_fft_1d(cur_marg_x, self.reference['marg_x'])
            xc_y = xcorr_fft_1d(cur_marg_y, self.reference['marg_y'])
            dist_x = (self.current['x'].squeeze()[xc_x.argmax()]
                      - 0.5*(self.current['x'].max()
                             + self.current['x'].min()))
            dist_y = (self.current['y'].squeeze()[xc_y.argmax()]
                      - 0.5*(self.current['y'].max()
                             + self.current['y'].min()))
        else:
            raise ValueError(
                'Unknown calculation method "{0}"'
                'for image/reference distance'.format(method))
        dist_x -= self.offset[0]
        dist_y -= self.offset[1]
        self.dist_buffer_x.append(dist_x)
        self.dist_buffer_y.append(dist_y)
        I_gain = self.spin_I.value()
        steps_x = int(np.round(-(dist_x*self.spin_P.value()
                                 + np.mean(self.dist_buffer_x)*I_gain)))
        steps_y = int(np.round(-(dist_y*self.spin_P.value()
                                 + np.mean(self.dist_buffer_y)*I_gain)))
        return dist_x, dist_y, steps_x, steps_y

    def _signal_threshold(self):
        thr = self.spin_min_sig.value()
        method = self.dropdown_min_sig.currentText()  # ['sum','sum^2','peak']
        if method == 'sum':
            sig = self.current['image'].sum()
            pct = sig/self.reference['sum']*100
        elif method == 'sum^2':
            sig = (self.current['image']**2).sum()
            pct = sig/self.reference['sum^2']*100
        elif method == 'peak':
            sig = self.current['image'].max()
            pct = sig/self.reference['max']*100
        logger.debug(
            'Percentage {0:1.2f}, Threshold {1:1.2f},result {2}'.format(
                pct, thr, pct >= thr))
        return (pct >= thr), pct

    def set_reference(self, ref):
        self.reference = ref
        self.spin_offset_x.setValue(0)
        self.spin_offset_y.setValue(0)
        self._clear_buffer()
        if ref['x'] is None:
            return
        self.reference['marg_x'] = self.reference['image'].sum(1)
        x_peak_idx = self.reference['marg_x'].argmax()
        self.reference['marg_x_peak'] = self.reference['x'].squeeze()[x_peak_idx].squeeze()
        self.reference['marg_y'] = self.reference['image'].sum(0)
        y_peak_idx = self.reference['marg_y'].argmax()
        self.reference['marg_y_peak'] = self.reference['y'].squeeze()[y_peak_idx].squeeze()
        self.reference['2d_ft'] = np.fft.fft2(self.reference['image'])
        self.reference['sum'] = self.reference['image'].sum()
        self.reference['sum^2'] = (self.reference['image']**2).sum()
        self.reference['max'] = self.reference['image'].max()

    def _update_buffer_length(self):
        """Re-create the buffer for the I signal if its length is changed
            (cannot change maxlen of existing deque)"""
        tmpx = self.dist_buffer_x
        tmpy = self.dist_buffer_y
        self._clear_buffer()
        [self.dist_buffer_x.append(xi) for xi in tmpx]
        [self.dist_buffer_y.append(yi) for yi in tmpy]

    def _clear_buffer(self):
        val = self.spin_buffer.value()
        self.dist_buffer_x = deque(maxlen=val)
        self.dist_buffer_y = deque(maxlen=val)

    def get_config(self):
        return dict(
            P=self.spin_P.value(),
            I=self.spin_I.value(),
            max_dist=self.spin_max_dist.value(),
            min_steps=self.spin_min_steps.value(),
            min_sig=self.spin_min_sig.value(),
            min_sig_method=self.dropdown_min_sig.currentText(),
            offset_x=self.spin_offset_x.value(),
            offset_y=self.spin_offset_y.value(),
            buffer_length=self.spin_buffer.value(),
            distance_method=self.dropdown_method.currentText())

    def set_config(self, config):
        if 'P' in config:
            self.spin_P.setValue(config['P'])
        if 'I' in config:
            self.spin_I.setValue(config['I'])
        if 'max_dist' in config:
            self.spin_max_dist.setValue(config['max_dist'])
        if 'min_steps' in config:
            self.spin_min_steps.setValue(config['min_steps'])
        if 'buffer_length' in config:
            self.spin_buffer.setValue(config['buffer_length'])
        if 'distance_method' in config:
            indx = self.dropdown_method.findText(config['distance_method'])
            if indx != -1:
                self.dropdown_method.setCurrentIndex(indx)
        if 'min_sig_method' in config:
            indx = self.dropdown_min_sig.findText(config['min_sig_method'])
            if indx is not None:
                self.dropdown_min_sig.setCurrentIndex(indx)
        if 'min_sig' in config:
            self.spin_min_sig.setValue(config['min_sig'])
        if 'offset_x' in config:
            self.spin_offset_x.setValue(config['offset_x'])
        if 'offset_y' in config:
            self.spin_offset_y.setValue(config['offset_y'])

    @property
    def offset(self):
        return (self.spin_offset_x.value(), self.spin_offset_y.value())

    @offset.setter
    def offset(self,input):
        self.spin_offset_x.setValue(input[0])
        self.spin_offset_y.setValue(input[1])


class StabiliserCouplingWidget(QtGui.QWidget):
    """For multi-point stabilisers, this widget allows
        setting the coupling between planes
        i.e. if one mirror moves, another has to move to compensate
    Constructor inputs:
        source_widget:  MotorisedMirrorWidget.
            This is the source of the coupling,
            i.e. the mirror that moves the beam in more than just one plane
        dest_widget:    MotorisedMirrorWidget.
            This is the destination of the coupling,
            i.e. the mirror that has to move to compensate
            the source mirror's movements
    """

    def __init__(self, source_widget, dest_widget, parent=None):
        super().__init__(parent=parent)
        self.source = source_widget
        self.dest = dest_widget
        self.check_active = QtGui.QCheckBox('Active')
        self.coupling_x = QtWidgets.QDoubleSpinBox()
        self.coupling_y = QtWidgets.QDoubleSpinBox()

        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(self.check_active)
        hbox2 = QtGui.QHBoxLayout()
        hbox2.addWidget(QtGui.QLabel('x:'))
        hbox2.addWidget(self.coupling_x)
        hbox2.addWidget(QtGui.QLabel('y:'))
        hbox2.addWidget(self.coupling_y)
        hbox.addWidget(wrap_in_panel(hbox2, 'Coupling'))
        self.setLayout(hbox)

        for spin in [self.coupling_x, self.coupling_y]:
            spin.setValue(0)
            spin.setMinimum(-100)
            spin.setMaximum(100)
            spin.setSingleStep(0.05)

        self.source.moved.connect(self._respond)

    def _respond(self, dir, dist, success):
        """ respond to GUI changing"""
        if not success or not self.check_active.isChecked():
            return
        if dir == 'h':
            c = self.coupling_x.value()
            d = np.round(-1*c*dist)
            self.dest.move(dir, d)
        elif dir == 'v':
            c = self.coupling_y.value()
            d = np.round(-1*c*dist)
            self.dest.move(dir, d)

    def get_config(self):
        return dict(active=self.check_active.isChecked(),
                    coupling_x=self.coupling_x.value(),
                    coupling_y=self.coupling_y.value())

    def set_config(self, config):
        if 'active' in config:
            self.check_active.setChecked(config['active'])
        if 'coupling_x' in config:
            self.coupling_x.setValue(config['coupling_x'])
        if 'coupling_y' in config:
            self.coupling_y.setValue(config['coupling_y'])


class TwoPointStabiliser(QtGui.QWidget):
    """Combines two BeamStabilisers with a StabiliserCouplingWidget
    to make a coupled two-point stabiliser. """

    def __init__(self,
                 camera_widgets,
                 base_path=None,
                 tags=["Beam", "Focus"],
                 parent=None):
        super().__init__(parent=parent)
        dlg = CubeSelectorDialog()
        dlg.exec()
        self.mirror_widgets = dlg.mirror_widgets
        self.camera_widgets = camera_widgets
        self.tags = tags
        self.base_path = (base_path if base_path is not None else os.path.join(
            os.path.expanduser('~'), 'Documents', 'TwoPointStabiliser'))
        self.paths = [os.path.join(self.base_path, tag) for tag in self.tags]
        self.coupling_widget = StabiliserCouplingWidget(
            self.mirror_widgets[0], self.mirror_widgets[1])
        self.continuous_button = ContinuousButton(
            self.single, self._run_condition)
        self.stabilisers = [BeamStabiliser(
                                           self.mirror_widgets[i],
                                           camera_widgets[i],
                                           path=self.base_path,
                                           tag=tags[i],
                                           is_child=True)
                            for i in range(2)]
        #self.alignment_widget = PowerAlignmentWidget(self.stabilisers[0], self.stabilisers[1])
        self.push_save_config = QtGui.QPushButton('Save Configs')
        self.push_save_config.clicked.connect(self.save_all_config)
        vbox = QtGui.QVBoxLayout()
        hbox = QtGui.QHBoxLayout()
        for stab in self.stabilisers:
            hbox.addWidget(stab)
        vbox.addLayout(hbox)
        hbox = QtGui.QHBoxLayout()
        #hbox.addWidget(wrap_in_panel(
           # self.alignment_widget, 'power meter alignment'))
        vbox2 = QtGui.QVBoxLayout()
        vbox2.addWidget(wrap_in_panel(
            self.coupling_widget, 'Coupling Correction'))
        vbox2.addWidget(wrap_in_panel(self.push_save_config))
        vbox2.addWidget(wrap_in_panel(self.continuous_button))
        hbox.addLayout(vbox2)
        vbox.addLayout(hbox)
        self.setLayout(vbox)

        for stab in self.stabilisers:
            stab.load_config_file()
        self.load_config_file()
        print('loaded')

    def single(self):
        for cam in self.camera_widgets:
            cam.acquire_image()

    def _run_condition(self):
        return any([cam.online for cam in self.camera_widgets])

    def get_config(self):
        return dict(coupling=self.coupling_widget.get_config())

    def set_config(self, config):
        if 'coupling' in config:
            self.coupling_widget.set_config(config['coupling'])

    def save_config_file(self):
        if not os.path.isdir(self.base_path):
            os.makedirs(self.base_path)
        contents = os.listdir(self.base_path)
        files = [c for c in contents if c.endswith('config.yml')]
        if files:
            copyfile(os.path.join(self.base_path, files[0]), os.path.join(
                self.base_path, 'config.yml.backup'))
        with open(os.path.join(self.base_path, 'config.yml'), 'w') as file:
            yaml.dump(self.get_config(), file, default_flow_style=False)

    def load_config_file(self):
        if not os.path.isdir(self.base_path):
            return
        contents = os.listdir(self.base_path)
        files = [c for c in contents if c.endswith('config.yml')]
        if files:
            with open(os.path.join(self.base_path, 'config.yml'), 'r') as file:
                config = yaml.safe_load(file)
                print("Loaded config:", config)
                self.set_config(config)


    def save_all_config(self):
        for stab in self.stabilisers:
            stab.save_config_file()
        self.save_config_file()

    def closeEvent(self, event):
        self.save_all_config()
        event.accept()


class MockTwoPointStabilizationSetup(QtGui.QWidget):
    """Mockup of a two-mirror two-camera stabilization system.

    The camera 0 catches the beam between the mirrors. Camera 1 is placed
    at the focus of a lens after mirror 1.

    Attributes:
        drift_on (QPushButton):
            toggles 'drift' - if on, then every 100 ms
            the input beam is displaced and rotated
            by normally distributed random amounts
        drift_micron (QDoubleSpinBox):
            standard deviation of displacement drift step in micron
        drift_urad (QDoubleSpinBox):
            standard deviation of rotation drift step in urad
    """
    Beam = namedtuple('Beam', ('x', 'y', 'w'))

    def __init__(self, dist_m0_c0, waist_0, f_1, waist_1, parent=None):
        """
        All passed parameters are in SI.

        Args:
            dist_m0_c0: distance from mirror 0 to camera 0
            waist_0: beam size on camera 0
            f_1: focal length onto camera 1
            waist_1: beam size on camera 1
        """
        QtGui.QWidget.__init__(self, parent)

        self.dist_m0_c0 = dist_m0_c0
        self.waist_0 = waist_0
        self.f_1 = f_1
        self.waist_1 = waist_1
        self.cameras = [self.Camera(self) for _ in range(2)]
        self.mirrors = [self.Mirror(self) for _ in range(2)]

        hbox = QtGui.QHBoxLayout()
        self.setLayout(hbox)
        # Drift toggle
        butt = QtGui.QPushButton('Drift (100 ms)')
        butt.setCheckable(True)
        self.drift_on = butt
        hbox.addWidget(butt)
        butt.toggled.connect(self.drift_toggled)
        # Drift position
        hbox.addWidget(QtGui.QLabel('micron:'))
        sb = QtWidgets.QDoubleSpinBox()
        sb.setValue(1)
        self.drift_micron = sb
        hbox.addWidget(sb)
        # Drift angle
        hbox.addWidget(QtGui.QLabel('urad:'))
        sb = QtWidgets.QDoubleSpinBox()
        sb.setValue(1)
        self.drift_urad = sb
        hbox.addWidget(sb)
        # Reset
        butt = QtGui.QPushButton('Reset all')
        hbox.addWidget(butt)
        butt.clicked.connect(self.reset_all)
        # For drift
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.drift)
        self.drift_x = 0
        self.drift_y = 0
        self.drift_thetax = 0
        self.drift_thetay = 0
        # Initialize images
        self.update()

    def update(self):
        beam_0 = self.Beam(
            (self.mirrors[0].h_angle+self.drift_thetax)*self.dist_m0_c0+self.drift_x,
            (self.mirrors[0].v_angle+self.drift_thetay)*self.dist_m0_c0+self.drift_y,
            self.waist_0)
        h_angle = sum(mirror.h_angle for mirror in self.mirrors) + self.drift_thetax
        v_angle = sum(mirror.v_angle for mirror in self.mirrors) + self.drift_thetay
        beam_1 = self.Beam(h_angle*self.f_1, v_angle*self.f_1, self.waist_1)
        self.cameras[0].set_beam(beam_0)
        self.cameras[1].set_beam(beam_1)

    def drift_toggled(self, checked):
        if checked:
            self.timer.start(100)
        else:
            self.timer.stop()

    def drift(self):
        self.drift_x += np.random.randn()*self.drift_micron.value()*1e-6
        self.drift_y += np.random.randn()*self.drift_micron.value()*1e-6
        self.drift_thetax += np.random.randn()*self.drift_urad.value()*1e-6
        self.drift_thetay += np.random.randn()*self.drift_urad.value()*1e-6
        self.update()

    def reset_all(self):
        """Reset drift and mirror movements."""
        self.drift_x = 0
        self.drift_y = 0
        self.drift_thetax = 0
        self.drift_thetay = 0
        for mirror in self.mirrors:
            mirror.h_angle = 0
            mirror.v_angle = 0
        self.update()

    class Camera(CameraWidget):
        """Mock camera with a beam on it.

        Attributes:
            u (array of shape (nx,)): x axis in SI units
            v (array of shape (ny,1)): y axis in SI units
            beam (self.Beam): current beam

            num_pix_x (QSpinBox): num. pixels in x, likewise for y
            pix_size (QDoubleSpinBox): in microns
            noise (QDoubleSpinBox): noise mean in counts
            bit_depth (QSpinBox): bit depth (log_2 of 1+max. signal)
            intensity (QSpinBox): peak intensity of beam in counts
        """
        pix_size = 5e-6

        def __init__(self, setup):  # parent=None,**kwargs):
            super().__init__()  # ,parent,**kwargs)
            vbox = QtGui.QVBoxLayout()
            self.setLayout(vbox)
            # Resolution and pixel size
            hbox = QtGui.QHBoxLayout()
            vbox.addLayout(hbox)
            hbox.addWidget(QtGui.QLabel('Num pix:'))

            def make_pix_spin_box(axis):
                hbox.addWidget(QtGui.QLabel(axis+':'))
                sb = QtGui.QSpinBox()
                hbox.addWidget(sb)
                sb.setRange(2, 1e4)
                sb.setValue({'x': 320, 'y': 240}[axis])
                sb.valueChanged.connect(self.update)
                return sb
            self.num_pix_x, self.num_pix_y = [
                make_pix_spin_box(axis) for axis in ('x', 'y')]
            hbox.addWidget(QtGui.QLabel('Pix size (micron):'))
            sb = QtWidgets.QDoubleSpinBox()
            sb.setValue(5)
            sb.setRange(1, 20)
            sb.valueChanged.connect(self.update)
            self.pix_size = sb
            hbox.addWidget(sb)
            # Noise, bit depth, intensity
            hbox = QtGui.QHBoxLayout()
            vbox.addLayout(hbox)
            # Noise
            hbox.addWidget(QtGui.QLabel('Noise (counts):'))
            sb = QtWidgets.QDoubleSpinBox()
            self.noise = sb
            sb.setValue(0)
            sb.setRange(0, 1e3)
            hbox.addWidget(sb)
            # Bit depth
            hbox.addWidget(QtGui.QLabel('Bit depth:'))
            sb = QtGui.QSpinBox()
            self.bit_depth = sb
            sb.setValue(8)
            sb.setRange(1, 16)
            hbox.addWidget(sb)
            # Intensity
            hbox.addWidget(QtGui.QLabel('Intensity:'))
            sb = QtGui.QSpinBox()
            self.intensity = sb
            sb.setRange(0, 2**17)
            sb.setValue(128)
            sb.valueChanged.connect(self.update)
            hbox.addWidget(sb)

            self.online = True
            self.set_beam(None)

        def trigger(self):
            # Apply noise to ideal beam image
            data = self.data + \
                np.random.poisson(self.noise.value(), self.data.shape)
            # Quantize and clip to maximum permitted by bit depth
            self.image = np.clip(np.round(data).astype(
                int), 0, 2**self.bit_depth.value()-1)
            # TODO hack - I think the stabilizer code requires a transposed array
            # (with respect to definition in Camera interface class)
            # Note 20180227: Yes, need to fix this - CB
            self.image = self.image.T
            self.datetime = datetime.now()
            self.image_acquired.emit()

        def wait(self, timeout=5000):
            return True

        def set_beam(self, beam):
            self.beam = beam
            self.update()

        def update(self):
            """Compute axes and ideal beam image"""
            num_pix_x = self.num_pix_x.value()
            num_pix_y = self.num_pix_y.value()
            self.x = np.arange(num_pix_x, dtype=int)
            self.y = np.arange(num_pix_y, dtype=int)[:, None]
            pix_size = self.pix_size.value()*1e-6
            self.u = (self.x-(num_pix_x-1)/2)*pix_size
            self.v = (self.y-(num_pix_y-1)/2)*pix_size
            if self.beam is not None:
                self.data = (np.exp(
                    -((self.beam.x-self.u)**2+(self.beam.y-self.v)**2)
                    / self.beam.w**2)
                    * self.intensity.value())
            else:
                self.data = np.zeros(np.broadcast(self.x, self.y).shape)

        def get_config(self):
            return dict(
                num_pix_x=self.num_pix_x.value(),
                num_pix_y=self.num_pix_y.value(),
                pix_size=self.pix_size.value(),
                noise=self.noise.value(),
                intensity=self.intensity.value())

        def set_config(self, config):
            self.num_pix_x.setValue(config['num_pix_x'])
            self.num_pix_y.setValue(config['num_pix_y'])
            self.pix_size.setValue(config['pix_size'])
            self.noise.setValue(config['noise'])
            self.intensity.setValue(config['intensity'])

    class Mirror(MotorisedMirrorButtonsWidget):
        """Mock adjustable mirror"""

        def __init__(self, setup):
            super().__init__(mirror=self)
            vbox = self.layout()
            hbox = QtGui.QHBoxLayout()
            vbox.addLayout(hbox)
            # urad per step
            hbox.addWidget(QtGui.QLabel('urad per step'))
            sb = QtWidgets.QDoubleSpinBox()
            self.urad_per_step = sb
            sb.setRange(-1e6, 1e6)
            sb.setValue(10)
            self.h_angle = 0
            self.v_angle = 0
            hbox.addWidget(sb)
            self.setup = setup

        def move(self, dir, dist):
            """ Move and wait for finish
            dir: 'v' or 'h' """
            assert dir in ('h', 'v')
            angle = dist*self.urad_per_step.value()*1e-6
            if dir == 'h':
                self.h_angle += angle
            else:
                self.v_angle += angle
            self.setup.update()
            return True

        def trigger(self, dir, dist):
            """ Trigger move and return immediately
            dir: 'v' or 'h' """
            self.move(dir, dist)

        def wait_both(self):
            """Wait for the mirror to stop moving in both directions"""
            return True

        def get_config(self):
            return dict(urad_per_step=self.urad_per_step.value())

        def set_config(self, config):
            self.urad_per_step.setValue(config['urad_per_step'])

class PowerAlignmentWidget(QtGui.QWidget):
    """Align two movable mirrors by performing iterative golden searches until the max value reached is constant"""
    def __init__(self, widgeta, widgetb, parent=None):
        super().__init__(parent=parent)
        # Construct parts of the GUI - needs changing depending on what is needed
        self.widgeta = widgeta.feedback_widget
        self.widgetb = widgetb.feedback_widget
        self.alignment_button = QtGui.QPushButton('Align')
        self.powermeterbutton = QtGui.QPushButton('Meter Settings')
        self.parameterbutton = QtGui.QPushButton('Alignment Settings')
        self.goldsearchparam = GoldSearchParameters()
        self.powermeter = PowerMeterReader()
        self.deformerbutton = PowerDeformerWidget()
        self.timer = QtCore.QTimer
        self.alignment_button.clicked.connect(self.alignmentloop)
        self.powermeterbutton.clicked.connect(self.powermeter.show)
        self.parameterbutton.clicked.connect(self.goldsearchparam.show)
        self.log = open('log.txt', 'w')
        self.log.write('Initializing...')
        # Arrange parts of GUI
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(wrap_in_panel(self.powermeterbutton))
        hbox.addWidget(wrap_in_panel(self.parameterbutton))
        hbox.addWidget(wrap_in_panel(self.alignment_button))
        hbox.addWidget(wrap_in_panel(self.deformerbutton))
        self.setLayout(hbox)
        
    @property
    def upper(self):
        return[self.goldsearchparam.upper_x.value(), self.goldsearchparam.upper_y.value()]

    @property
    def lower(self):
        return [self.goldsearchparam.lower_x.value(), self.goldsearchparam.lower_y.value()]

    @property
    def target(self):
        return [self.goldsearchparam.target_x.value(), self.goldsearchparam.target_y.value()]

    def alignmentloop(self):
        condition = False
        while not condition:
            apos, apow = self.align(self.widgeta)
            bpos, bpow = self.align(self.widgetb)
            if (apow-bpow)<0.0001:
                condition = True
        self.widgeta.offset = apos
        self.widgetb.offset = bpos


    def align(self, widget):
        # Move the x and y coordinates of the reference using a golden section search
        power = np.zeros((2,2))
        Target = False
        # determine initial bounds
        d_x = ((np.sqrt(5)-1)/2)*(self.upper[0] - self.lower[0])
        d_y = ((np.sqrt(5)-1)/2)*(self.upper[1] - self.lower[1])
        x1 = self.lower[0] + d_x
        x2 = self.upper[0]- d_x
        y1 = self.lower[1] + d_y
        y2 = self.upper[1] - d_y
        while not Target:
            # determine power at each point
            widget.offset = [x1,y1]
            widget.feedback()
            power[0,0] = self.measure_power() # interface with power meter
            self.offset = [x1,y2]
            widget.feedback()
            power[0,1] = self.measure_power()
            self.offset = [x2,y1]
            widget.feedback()
            power[1,0] = self.measure_power()
            self.offset = [x2,y2]
            widget.feedback()
            power[1,1] = self.measure_power()
            # determine coordinates of highest power and replace bounds accordingly
            if np.unravel_index(np.argmax(power),power.shape)[0] == 0:
                self.lower[0] = x2
                x2 = x1
                d_x = ((np.sqrt(5)-1)/2)*(self.upper[0]-self.lower[0])
                x1 = self.lower[0] + d_x
            else:
                self.upper[0] = x1
                x1 = x2
                d_x = ((np.sqrt(5)-1)/2)*(self.upper[0]-self.lower[0])
                x2 = self.upper[0] - d_x
            if np.unravel_index(np.argmax(power),power.shape)[1] == 0:
                self.lower[1] = y2
                y2 = y1
                d_y = ((np.sqrt(5)-1)/2)*(self.upper[1]-self.lower[1])
                y1 = self.lower[1] + d_y
            else:
                self.upper[1] = y1
                y1 = y2
                d_y = ((np.sqrt(5)-1)/2)*(self.upper[1]-self.lower[1])
                y2 = self.upper[1] - d_y
            if (self.upper[0]-self.lower[0])<self.target[0] and (self.upper[1]-self.lower[1])<self.target[1]:
                Target = True
        return [(self.upper[0]+self.lower[0])/2, (self.upper[1]+self.lower[1])/2], power[0,0]

    def measure_power(self): 
        power = self.powermeter.readpower()
        return power

    def closeEvent(self, event):
        self.log.close()
 

class GoldSearchParameters(QtGui.QWidget):
    def __init__(self, parent = None):
        super().__init__(parent = parent)
        self.lower_x = QtGui.QSpinBox()
        self.lower_y = QtGui.QSpinBox()
        self.upper_x = QtGui.QSpinBox()
        self.upper_y = QtGui.QSpinBox()
        self.target_x = QtWidgets.QDoubleSpinBox()
        self.target_y = QtWidgets.QDoubleSpinBox()
        self.target_x.setDecimals(4)
        self.target_y.setDecimals(4)
        self.target_x.setSingleStep(0.0001)
        self.target_y.setSingleStep(0.0001)
        grid = QtGui.QGridLayout()
        grid.addWidget(wrap_in_panel(self.upper_x, "x upper bound:"), 1,0)
        grid.addWidget(wrap_in_panel(self.lower_x, "x lower bound:"), 1,1)
        grid.addWidget(wrap_in_panel(self.upper_y, "y upper bound:"), 2,0)
        grid.addWidget(wrap_in_panel(self.lower_y, "y upper bound:"), 2,1)
        grid.addWidget(wrap_in_panel(self.target_x, "max error in x:"), 3,0)
        grid.addWidget(wrap_in_panel(self.target_y, "max error in y:"), 3,1)
        [spin.setValue(0) for spin in [self.lower_x, self.lower_y, self.upper_x, self.upper_y]]
        [spin.setValue(0.001) for spin in [self.target_x, self.target_y]]
        self.setLayout(grid)



class PowerDeformerWidget(QtGui.QWidget):
    """Use the deformable mirror to change the beam profile in order to optimise transmission through the fibre"""
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.deform = QtGui.QPushButton('Deform')
        #self.powermeter = PowerMeterReader()
        self.deform.clicked.connect(self.increaseThroughput)
        #layout buttons
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(self.deform)
        self.setLayout(hbox)

    def increaseThroughput(self):
        pth,dump = os.path.split(os.getcwd())
        path = os.path.normpath(os.path.join(pth,'hardware\\Juno_power_meter\\GeneticDeformer.dll' ))
        if os.path.isfile(path):
            print("Deformable mirror dll found")
            deformer = c.cdll.LoadLibrary(path)
            print("Deformer Loaded")
            deformer.geneticdeformer()
        else:
            print("Deformable mirror dll could not be found")
            

class CubeSelectorDialog(QDialog):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Select a motor controller type")

        self.button_t = QtGui.QPushButton('T-cube')
        self.button_k = QtGui.QPushButton('K-cube')
        self.button_x = QtGui.QPushButton('Exit')
        self.button_t.clicked.connect(self.button_t_clicked)
        self.button_k.clicked.connect(self.button_k_clicked)
        self.button_x.clicked.connect(self.button_x_clicked)

        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(self.button_t)
        hbox.addWidget(self.button_k)
        hbox.addWidget(self.button_x)
        self.setLayout(hbox)

    def button_t_clicked(self):
        base_controller = NewFocus8742()
        mirrors = [NewFocus8742Mirror(base_controller) for i in range(2)]
        self.mirror_widgets = [NewFocus8742MirrorWidget(mirror) for mirror in mirrors]
        print('T clicked!')
        self.close()

    def button_k_clicked(self):
        base_controllers = [[KCubePiezo(), KCubePiezo()],[KCubePiezo(), KCubePiezo()]]
        mirrors = [KCubeMirror(base_controller[0],base_controller[1]) for base_controller in base_controllers]
        self.mirror_widgets = [KCubeMirrorWidget(mirror) for mirror in mirrors]
        print('K clicked!')
        self.close()

    def button_x_clicked(self):
        exit()





if __name__ == "__main__":
    if QtGui.QApplication.instance() is None:
        app = QtGui.QApplication(sys.argv)
    else:
        app = QtGui.QApplication.instance()
    _font = QtGui.QFont("Tahoma", 8)
    app.setFont(_font)
    
    if 0:
        setup = MockTwoPointStabilizationSetup(0.5, 50e-6, 1, 30e-6)
        setup.show()
        widget = TwoPointStabiliser(setup.mirrors, setup.cameras)
        widget.show()
        meter = Align(setup.mirrors, setup.cameras)
        meter.show()
    else:
    
        # # cubetype = "t"
        # cubeselected = False
        # while not cubeselected:
        #     cubetype = input('What kind of controller are you using? Please enter K or T: ').split(" ")[0]
        #     if cubetype in ["T","t","pico"]:
        #         base_controller = NewFocus8742()
        #         mirrors = [NewFocus8742Mirror(base_controller) for i in range(2)]
        #         mirror_widgets = [NewFocus8742MirrorWidget(mirror) for mirror in mirrors]
        #         cubeselected = True
        #     elif cubetype in ["K","k","piezo"]:
        #         base_controllers = [[KCubePiezo(), KCubePiezo()],[KCubePiezo(), KCubePiezo()]]
        #         mirrors = [KCubeMirror(base_controller[0],base_controller[1]) for base_controller in base_controllers]
        #         mirror_widgets = [KCubeMirrorWidget(mirror) for mirror in mirrors]
        #         cubeselected = True
        #     elif cubetype in ["E","e","exit","Exit","EXIT"] :
        #         exit()
        #     else:
        #         print("Invalid controller type, enter k or t, or e to exit: ")
        # # widget=BeamStabiliser(mirror_widget=NewFocus8742MirrorWidget(),camera_widget=WebcamWidget())QtGui



        widget = TwoPointStabiliser([WebcamWidget(), WebcamWidget()])
        #widget = PowerDeformerWidget()
        widget.setWindowTitle('Stabiliser')
        widget.show()
        sys.exit(app.exec())
