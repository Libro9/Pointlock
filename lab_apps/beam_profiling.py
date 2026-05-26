import sys
import numpy as np
from PyQt5 import QtGui, QtWidgets, QtCore
from collections import deque
from mathx import moment
import pyqtgraph_extended as pg


class BeamProfilerWidget(QtGui.QGroupBox):
    def __init__(self, plot=None, parent=None):
        super().__init__(parent=parent)
        self.setCheckable(True)
        self.setChecked(False)
        self.setTitle('Beam Profiling')
        self.plot = plot

        self.formstr = '{0:6.2f}'

        self.check_centroid = QtGui.QCheckBox('Find centroid')
        self.check_centroid.setChecked(True)
        self.text_centroid_x = QtGui.QLabel(self.formstr.format(0))
        self.text_centroid_y = QtGui.QLabel(self.formstr.format(0))
        self.text_mean_x = QtGui.QLabel(self.formstr.format(0))
        self.text_mean_y = QtGui.QLabel(self.formstr.format(0))
        self.text_rms_x = QtGui.QLabel(self.formstr.format(0))
        self.text_rms_y = QtGui.QLabel(self.formstr.format(0))
        self.spin_stats_length = QtGui.QSpinBox()
        self.spin_stats_length.setRange(1, 1000)
        self.spin_stats_length.setSingleStep(1)
        self.spin_stats_length.setValue(20)

        self.spin_stats_length.valueChanged.connect(self.renew_buffer)

        self.data_grid = QtGui.QGridLayout()
        self.data_grid.addWidget(QtGui.QLabel('Current'), 0, 1)
        self.data_grid.addWidget(QtGui.QLabel('Mean'), 0, 2)
        self.data_grid.addWidget(QtGui.QLabel('RMS'), 0, 3)
        self.data_grid.addWidget(QtGui.QLabel('X'), 1, 0)
        self.data_grid.addWidget(self.text_centroid_x, 1, 1)
        self.data_grid.addWidget(self.text_mean_x, 1, 2)
        self.data_grid.addWidget(self.text_rms_x, 1, 3)
        self.data_grid.addWidget(QtGui.QLabel('Y'), 2, 0)
        self.data_grid.addWidget(self.text_centroid_y, 2, 1)
        self.data_grid.addWidget(self.text_mean_y, 2, 2)
        self.data_grid.addWidget(self.text_rms_y, 2, 3)

        vbox = QtGui.QVBoxLayout()
        vbox.setAlignment(QtCore.Qt.AlignLeft)
        hbox = QtGui.QHBoxLayout()
        hbox.addWidget(self.check_centroid)
        hbox.addLayout(self.data_grid)
        hbox.addWidget(QtGui.QLabel(
            'Buffer length:'))
        hbox.addWidget(self.spin_stats_length)
        vbox.addLayout(hbox)
        self.setLayout(vbox)

        self.renew_buffer()

        self.clicked.connect(self.show_hide_crosshair)
        self.check_centroid.clicked.connect(self.show_hide_crosshair)

        self.input = dict(x=None, y=None, img=None)

        self.crosshair = dict(
            h=pg.InfiniteLine(angle=0, pen=pg.mkPen('r')),
            v=pg.InfiniteLine(pen=pg.mkPen('r')))

        if self.plot is not None:
            for line in self.crosshair.values():
                self.plot.addItem(line)
                line.hide()

    def set_input(self, x, y, img):
        if img.shape != (len(x.squeeze()), len(y.squeeze())):
            raise Exception('Inconsistent shapes: Image has shape {0},\
                x has shape {1} and y has shape {2}'.format(
                img.shape, x.shape, y.shape))
        self.input['x'] = x.squeeze()
        self.input['y'] = y.squeeze()
        self.input['img'] = img
        self.update()

    def show_hide_crosshair(self):
        if (self.isChecked()
            and self.check_centroid.isChecked()
                and self.plot is not None):
            for line in self.crosshair.values():
                line.show()
        else:
            for line in self.crosshair.values():
                line.hide()

    def update(self):
        if self.isChecked() and self.check_centroid.isChecked():
            self.update_centroid()

    def update_centroid(self):
        x = self.input['x']
        y = self.input['y']
        img = self.input['img']
        x_marg = img.sum(1)
        y_marg = img.sum(0)
        centroid_x = moment(x, x_marg, 1)
        centroid_y = moment(y, y_marg, 1)
        self.stats_buffers['centroid_x'].append(centroid_x)
        self.stats_buffers['centroid_y'].append(centroid_y)
        mean_x = np.mean(self.stats_buffers['centroid_x'])
        mean_y = np.mean(self.stats_buffers['centroid_y'])
        sq = (np.array(self.stats_buffers['centroid_x'])-mean_x)**2
        rms_x = sq.mean()**0.5
        sq = (np.array(self.stats_buffers['centroid_y'])-mean_y)**2
        rms_y = sq.mean()**0.5

        self.text_centroid_x.setText(self.formstr.format(centroid_x))
        self.text_centroid_y.setText(self.formstr.format(centroid_y))
        self.text_mean_x.setText(self.formstr.format(mean_x))
        self.text_mean_y.setText(self.formstr.format(mean_y))
        self.text_rms_x.setText(self.formstr.format(rms_x))
        self.text_rms_y.setText(self.formstr.format(rms_y))

        if self.plot is not None:
            self.crosshair['h'].setValue(centroid_y)
            self.crosshair['v'].setValue(centroid_x)

    def renew_buffer(self):
        self.stats_buffers = dict(
            centroid_x=deque(
                maxlen=self.spin_stats_length.value()),
            centroid_y=deque(
                maxlen=self.spin_stats_length.value()))


def main():
    app = QtGui.QApplication(sys.argv)
    o = BeamProfilerWidget()
    o.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    if QtGui.QApplication.instance() is None:
        main()
    else:
        o = BeamProfilerWidget()
        o.show()
