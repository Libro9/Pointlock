from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, QModelIndex, QEvent
from PyQt5.QtWidgets import QMenu, QListView, QTreeView, QVBoxLayout, QHBoxLayout, QGridLayout, QApplication, QMainWindow, QPushButton, QToolBar, QAction, QFileDialog, QLabel, QWidget, QGroupBox
from PyQt5.QtGui import QStandardItemModel, QStandardItem, QBrush, QColor, QIcon, QPixmap, QFont
import sys
import seaf.app.offline as rec
import usp.plot
import mathx
import copy
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
import pickle as pkl
import os
import pyqtgraph as pg
from scipy.interpolate import interp1d
import json
from physdata import c2pi_nmpfs


class SeafInterpreter(QMainWindow):
    """
    Gui interpreter for the pickle files spat out by the sea-f-spider software. 
    Should be able to load the file, reconstruct the result using the existing offline reconstruction and maybe do some averaging and saving of it"s own.
    """
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Sea-F-Spider pickled data interpreter")
        self.fname = ""
        self.fname_blacklist = []

        toolbar = QToolBar("Toolbar")
        toolbar.toggleViewAction().setEnabled(False)
        toolbar.toggleViewAction().setVisible(False)
        self.addToolBar(toolbar)

        Load_action = QAction("Load",self)
        Load_action.setStatusTip("Load a pickled file from the sea-f-spider")
        Load_action.triggered.connect(self.set_current_file)
        toolbar.addAction(Load_action)

        Save_action = QAction("Save",self)
        Save_action.setStatusTip("Save the currently plotted data in a JSON file")
        Save_action.triggered.connect(self.save_plotted)
        toolbar.addAction(Save_action)

        self.default_file_path = "c:\\"
        Default_file_action = QAction("Set default filepath",self)
        Default_file_action.setStatusTip("Set the location the save and load dialogs open up to")
        Default_file_action.triggered.connect(self.set_default_location)
        toolbar.addAction(Default_file_action)

        # self.Average_action = QAction("Show average",self)
        # self.Average_action.setStatusTip("Display the average of the plotted traces")
        # self.Average_action.setCheckable(True)
        # self.Average_action.stateChanged.connect(self.average_plotted_checked)
        # toolbar.addAction(Average_action)

        # self.fwhm = []
        self.fwhm_string = "FWHM = %.1f\u2009\u00B1\u2009%.1f fs"%(0.0,0.0)
        self.fwhm_display = QLabel(self.fwhm_string)
        self.fwhm_display.setAlignment(Qt.AlignCenter)
        self.fwhm_display.setFont(QFont("Arial",20))

        Rec_button = QPushButton("Reconstruct")
        Rec_button.clicked.connect(self.load_rec_current_file)
        self.File_name = QLabel(self.fname)

        self.frame_list = TreeView()
        self.model = QStandardItemModel()
        self.frame_list.setModel(self.model)
        self.frame_list.setObjectName("frame_list") 
        self.frame_list.doubleClicked[QModelIndex].connect(self.frame_clicked) 
        self.frame_list.setHeaderHidden(True)

        self.display_list = QListView()
        self.display_model = QStandardItemModel()
        self.display_list.setModel(self.display_model)
        self.display_list.setObjectName("display_list")
        self.display_list.installEventFilter(self)

        solid_colour_r = QPixmap(100,100)
        solid_colour_r.fill(QColor(*(255*x for x in to_rgb("r"))))
        solid_colour_g = QPixmap(100,100)
        solid_colour_g.fill(QColor(*(255*x for x in to_rgb("g"))))
        solid_colour_b = QPixmap(100,100)
        solid_colour_b.fill(QColor(*(255*x for x in to_rgb("b"))))
        solid_colour_c = QPixmap(100,100)
        solid_colour_c.fill(QColor(*(255*x for x in to_rgb("c"))))
        solid_colour_m = QPixmap(100,100)
        solid_colour_m.fill(QColor(*(255*x for x in to_rgb("m"))))
        solid_colour_y = QPixmap(100,100)
        solid_colour_y.fill(QColor(*(255*x for x in to_rgb("y"))))
        solid_colour_k = QPixmap(100,100)
        solid_colour_k.fill(QColor(*(255*x for x in to_rgb("k"))))


        self.separator = QAction(self)
        self.separator.setSeparator(True)
        self.remove_action = QAction(QIcon(),"Remove trace",self)
        self.rename_action = QAction(QIcon(),"Rename trace",self)
        # self.colour_action = QAction(QIcon(),"Change colour",self)
        self.red_action = QAction(QIcon(solid_colour_r),"Red",self)
        self.green_action = QAction(QIcon(solid_colour_g),"Green",self)
        self.blue_action = QAction(QIcon(solid_colour_b),"Blue",self)
        self.cyan_action = QAction(QIcon(solid_colour_c),"Cyan",self)
        self.magenta_action = QAction(QIcon(solid_colour_m),"Magenta",self)
        self.yellow_action = QAction(QIcon(solid_colour_y),"Yellow",self)
        self.black_action = QAction(QIcon(solid_colour_k),"Black",self)

        self.remove_action.triggered.connect(self.remove_trace)
        self.rename_action.triggered.connect(self.rename_trace)
        self.red_action.triggered.connect(self.colour_red)
        self.green_action.triggered.connect(self.colour_green)
        self.blue_action.triggered.connect(self.colour_blue)
        self.cyan_action.triggered.connect(self.colour_cyan)
        self.magenta_action.triggered.connect(self.colour_magenta)
        self.yellow_action.triggered.connect(self.colour_yellow)
        self.black_action.triggered.connect(self.colour_black)

        self.display_menu = QMenu("Display menu",self)
        colour_menu = QMenu("Change colour",self)
        colour_menu.addAction(self.red_action)
        colour_menu.addAction(self.green_action)
        colour_menu.addAction(self.blue_action)
        colour_menu.addAction(self.cyan_action)
        colour_menu.addAction(self.magenta_action)
        colour_menu.addAction(self.yellow_action)
        colour_menu.addAction(self.black_action)

        self.display_menu.addAction(self.remove_action)
        self.display_menu.addAction(self.separator)
        self.display_menu.addAction(self.rename_action)
        self.display_menu.addMenu(colour_menu)

        self.linecolours = ["r","g","b","c","m","y","k"]

        self.time_intensity_graphWidget = pg.PlotWidget()
        self.time_intensity_graphWidget.setTitle("Temporal profile")
        self.time_intensity_graphWidget.setLabel("left","Normalised intensity")
        self.time_intensity_graphWidget.setLabel("bottom","Time (fs)")
        self.time_intensity_graphWidget.setXRange(-30,30)
        self.time_intensity_graphWidget.setYRange(0,1)
        self.spectrum_intensity_graphWidget = pg.PlotWidget()
        self.spectrum_intensity_graphWidget.setTitle("Spectral profile")
        self.spectrum_intensity_graphWidget.setLabel("left","Normalised intensity")
        self.spectrum_intensity_graphWidget.setLabel("bottom","Wavelength (nm)")
        self.spectrum_intensity_graphWidget.setXRange(c2pi_nmpfs/0.8,c2pi_nmpfs/1.5)
        self.spectrum_intensity_graphWidget.setYRange(0,1)
        self.time_phase_graphWidget = pg.PlotWidget()
        self.time_phase_graphWidget.setTitle("Temporal phase")
        self.time_phase_graphWidget.setLabel("left","Phase (rad)")
        self.time_phase_graphWidget.setLabel("bottom","Time (fs)")
        self.time_phase_graphWidget.setXRange(-30,30)
        self.time_phase_graphWidget.setYRange(-2*np.pi,2*np.pi)
        self.spectrum_phase_graphWidget = pg.PlotWidget()
        self.spectrum_phase_graphWidget.setTitle("Spectral phase")
        self.spectrum_phase_graphWidget.setLabel("left","Phase (rad)")
        self.spectrum_phase_graphWidget.setLabel("bottom","Wavelength (nm)")
        self.spectrum_phase_graphWidget.setXRange(c2pi_nmpfs/0.8,c2pi_nmpfs/1.5)
        self.spectrum_phase_graphWidget.setYRange(-2*np.pi,2*np.pi)
        self.t_axis = np.linspace(-30, 30, 101)
        self.omega_axis = c2pi_nmpfs/np.linspace(0.8,1.5,101)

        main_pen = pg.mkPen(color=(255,0,0),width=4)
        super_layout = QHBoxLayout()
        layout = QVBoxLayout()
        layout_2 = QGridLayout()
        layout_title = QVBoxLayout()
        sub_layout = QVBoxLayout()
        file_layout = QVBoxLayout()
        plotted_layout = QVBoxLayout()
        fwhm_layout = QHBoxLayout()

        load_box = QGroupBox("Loaded file")
        file_box = QGroupBox("Frame list")
        plotted_box = QGroupBox("Plotted frames")
        # display_box = QGroupBox()
        fwhm_box = QGroupBox()
        
        sub_layout.addWidget(self.File_name)
        sub_layout.addWidget(Rec_button)

        load_box.setLayout(sub_layout)

        file_layout.addWidget(self.frame_list)
        file_box.setLayout(file_layout)
        plotted_layout.addWidget(self.display_list)
        plotted_box.setLayout(plotted_layout)

        layout.addWidget(load_box)
        layout.addWidget(file_box)
        layout.addWidget(plotted_box)

        layout_2.addWidget(self.time_intensity_graphWidget,0,0)
        layout_2.addWidget(self.spectrum_intensity_graphWidget,0,1)
        layout_2.addWidget(self.time_phase_graphWidget,1,0)
        layout_2.addWidget(self.spectrum_phase_graphWidget,1,1)

        buffer_label = QLabel("")
        fwhm_layout.addWidget(buffer_label)
        fwhm_layout.addWidget(self.fwhm_display)
        fwhm_layout.addWidget(buffer_label)
        fwhm_box.setLayout(fwhm_layout)

        layout_title.addWidget(fwhm_box)
        layout_title.addLayout(layout_2)
        # display_box.setLayout(layout_title)

        super_layout.addLayout(layout_title)
        super_layout.addLayout(layout)

        widget = QWidget()
        widget.setLayout(super_layout)
        self.setCentralWidget(widget)

    def load_rec_current_file(self):
        if self.fname in self.fname_blacklist:
            return
        self.fname_blacklist.append(self.fname)
        with open(self.fname[0],"rb") as test_pickle:
            file = pkl.load(file=test_pickle)
        count = 0
        number_frames = 0
        for key in file["input"].traces.keys():
            if count != 0:
                break
            number_frames = len(file["input"].traces[key])
        frame_dict = {}
        for num in range(number_frames):
            traces={key:mathx.index(value,num,-4) for key,value in file["input"].traces.items()}
            datetimes={key:(value[num] if hasattr(value,"__getitem__") else value) for key,value in file["input"].datetimes.items()}
            inputdata = rec.InputDataSingleFrame(input=file["input"],traces=traces,datetimes=datetimes,frame_num=num)
            frame_dict["frame_{}".format(num)] = inputdata
        processed_dict = {}
        for idx,key in enumerate(frame_dict.keys()):
            try:
                sacrificial_config = copy.deepcopy(file["config"])
                recon = rec.SingleFrameOfflineReconstruction(input=frame_dict[key],config = sacrificial_config,filename=test_pickle.name)
                processed_dict[key] = recon
            except Exception as e:
                # print(traceback.format_exc())
                print(repr(e))
        print(processed_dict.keys())

        standard_file_item = QStandardItem(os.path.basename(self.fname[0]))
        self.model.appendRow(standard_file_item)
        for key in sorted(processed_dict.keys()):
            tmp = QStandardItem(key)
            standard_file_item.appendRow(tmp)
            tmp.setData(processed_dict[key])

        return 

    def set_current_file(self):
        self.fname = QFileDialog.getOpenFileName(self,"Load file",self.default_file_path,"Pickle files (*.p)")
        print(self.fname)
        self.File_name.setText(os.path.basename(self.fname[0]))

    def frame_clicked(self,index):
        item = self.model.itemFromIndex(index)
        if item.parent() is None:
            return

        colours = [di.name() for di in self.time_intensity_graphWidget.plotItem.dataItems]
        colour_count = [colours.count(c) for c in self.linecolours]
        colour = self.linecolours[colour_count.index(min(colour_count))]

        save_dict = self.plot_trace(item.data(),colour)
        display_name = item.data(Qt.DisplayRole) 
        plotted_trace = QStandardItem(display_name)
        self.display_model.appendRow(plotted_trace)
        plotted_trace.setData(save_dict)
        self.display_model.setData(self.display_model.index(self.display_model.rowCount()-1,0),QBrush(QColor(*(255*x for x in to_rgb(colour)),180)),Qt.BackgroundRole)

        self.recalculate_fwhm()

        return

    def plot_trace(self,rec,colour):
        temporal_result=rec.result.oversample_y(3).oversample_t(3)
        spectral_result=rec.result.oversample_y(3).oversample_omega(3)

        signal_t=temporal_result.pick_y().It#[:,0,:]
        signal_omega = spectral_result.pick_y().If
        phase_t=temporal_result.pick_y().phit#[:,0,:]
        phase_omega = spectral_result.pick_y().phif
        duration = temporal_result.pick_y().fwhm

        l_t = signal_t/np.max(signal_t)
        l_spec = signal_omega/np.max(signal_omega)
        interpolator_t_int = interp1d(temporal_result.t, l_t, kind="cubic")
        interpolator_spec_int = interp1d(c2pi_nmpfs/spectral_result.omega,l_spec,kind="cubic")
        interpolator_t_phi = interp1d(temporal_result.t, phase_t, kind="cubic")
        interpolator_spec_phi = interp1d(c2pi_nmpfs/spectral_result.omega,phase_omega,kind="cubic")

        norm = interpolator_t_int(self.t_axis).max()
        norm_2 = interpolator_spec_int(self.omega_axis).max()

        t_int_item = self.time_intensity_graphWidget.plot(self.t_axis,interpolator_t_int(self.t_axis)/norm, pen=pg.mkPen(color=colour,width=1,style=Qt.SolidLine),name=colour)
        spec_int_item = self.spectrum_intensity_graphWidget.plot(self.omega_axis,interpolator_spec_int(self.omega_axis)/norm_2, pen=pg.mkPen(color=colour,width=1,style=Qt.SolidLine),name=colour)
        t_phi_item = self.time_phase_graphWidget.plot(self.t_axis,interpolator_t_phi(self.t_axis), pen=pg.mkPen(color=colour,width=1,style=Qt.SolidLine),name=colour)
        spec_phi_item = self.spectrum_phase_graphWidget.plot(self.omega_axis,interpolator_spec_phi(self.omega_axis), pen=pg.mkPen(color=colour,width=1,style=Qt.SolidLine),name=colour)

        save_dict = {"t_int":interpolator_t_int(self.t_axis)/norm,"spec_int":interpolator_spec_int(self.omega_axis)/norm_2,
                     "t_phi":interpolator_t_phi(self.t_axis),"spec_phi":interpolator_spec_phi(self.omega_axis),"duration":duration}
        graph_dict = {"t_int":t_int_item,"spec_int":spec_int_item,"t_phi":t_phi_item,"spec_phi":spec_phi_item}

        total_dict = {"save_dict":save_dict,"graph_dict":graph_dict}

        return total_dict

    def recalculate_fwhm(self):
        fwhm_bucket = []
        for index in range(self.display_model.rowCount()):
            item = self.display_model.item(index)
            duration = item.data()["save_dict"]["duration"] 
            fwhm_bucket.append(duration)

        self.fwhm_string = "FWHM = %.1f\u2009\u00B1\u2009%.1f fs"%(np.nanmean(fwhm_bucket),np.nanstd(fwhm_bucket))
        self.fwhm_display.setText(self.fwhm_string)
        return

    def save_plotted(self):
        save_file = QFileDialog.getSaveFileName(self,"Save file",self.default_file_path,"JSON files (*.json)")
        json_bucket = {}
        for index in range(self.display_model.rowCount()):
            item = self.display_model.item(index)
            json_bucket[item.text()] = item.data()['save_dict']
        # print(json_bucket)
        with open(save_file[0],"w") as f:
            json.dump(json_bucket,f,cls=NumpyEncoder)

    def set_default_location(self):
        self.default_file_path = QFileDialog.getExistingDirectory(self,'Set default filepath',self.default_file_path,QFileDialog.ShowDirsOnly)
        return

    def eventFilter(self, source, event):
        if event.type() == QEvent.ContextMenu and source is self.display_list:

            self.display_menu.exec_(event.globalPos())

            return True

        return super().eventFilter(source,event)

    def remove_trace(self):
        index = self.display_list.selectedIndexes()[0]
        item = index.model().itemFromIndex(index)

        data = item.data()

        self.time_intensity_graphWidget.removeItem(data["graph_dict"]["t_int"])
        self.spectrum_intensity_graphWidget.removeItem(data["graph_dict"]["spec_int"])
        self.time_phase_graphWidget.removeItem(data["graph_dict"]["t_phi"])
        self.spectrum_phase_graphWidget.removeItem(data["graph_dict"]["spec_phi"])

        self.display_model.removeRow(item.row())

        self.recalculate_fwhm()

        return

    def rename_trace(self):
        index = self.display_list.selectedIndexes()[0]

        self.display_list.edit(index)

        return

    def change_colour(self,colour):
        index = self.display_list.selectedIndexes()[0]
        item = index.model().itemFromIndex(index)

        data = item.data()

        tmp = data["graph_dict"]["t_int"].getData()
        data["graph_dict"]["t_int"].setData(x=tmp[0],y=tmp[1],name=colour)
        data["graph_dict"]["t_int"].setPen(pg.mkPen(color=colour,width=1,style=Qt.SolidLine))
        tmp = data["graph_dict"]["spec_int"].getData()
        data["graph_dict"]["spec_int"].setData(x=tmp[0],y=tmp[1],name=colour)
        data["graph_dict"]["spec_int"].setPen(pg.mkPen(color=colour,width=1,style=Qt.SolidLine))
        tmp = data["graph_dict"]["t_phi"].getData()
        data["graph_dict"]["t_phi"].setData(x=tmp[0],y=tmp[1],name=colour)
        data["graph_dict"]["t_phi"].setPen(pg.mkPen(color=colour,width=1,style=Qt.SolidLine))
        tmp = data["graph_dict"]["spec_phi"].getData()
        data["graph_dict"]["spec_phi"].setData(x=tmp[0],y=tmp[1],name=colour)
        data["graph_dict"]["spec_phi"].setPen(pg.mkPen(color=colour,width=1,style=Qt.SolidLine))

        print(data["graph_dict"]["spec_phi"].name())

        self.display_model.setData(self.display_model.index(item.row(),item.column()),QBrush(QColor(*(255*x for x in to_rgb(colour)),180)),Qt.BackgroundRole)

        return

    def colour_red(self):
        self.change_colour("r")
        return

    def colour_green(self):
        self.change_colour("g")
        return

    def colour_blue(self):
        self.change_colour("b")
        return

    def colour_cyan(self):
        self.change_colour("c")
        return

    def colour_magenta(self):
        self.change_colour("m")
        return

    def colour_yellow(self):
        self.change_colour("y")
        return

    def colour_black(self):
        self.change_colour("k")
        return

    # def average_plotted_checked(self):
    #     if self.Average_action.isChecked():
    #         t_int_item = self.time_intensity_graphWidget.plot(self.t_axis,interpolator_t_int(self.t_axis)/norm, pen=pg.mkPen(color="k",width=1,style=Qt.DashLine),name="k")
    #         spec_int_item = self.spectrum_intensity_graphWidget.plot(self.omega_axis,interpolator_spec_int(self.omega_axis)/norm_2, pen=pg.mkPen(color="k",width=1,style=Qt.DashLine),name="k")
    #         t_phi_item = self.time_phase_graphWidget.plot(self.t_axis,interpolator_t_phi(self.t_axis), pen=pg.mkPen(color="k",width=1,style=Qt.DashLine),name="k")
    #         spec_phi_item = self.spectrum_phase_graphWidget.plot(self.omega_axis,interpolator_spec_phi(self.omega_axis), pen=pg.mkPen(color="k",width=1,style=Qt.DashLine),name="k")

    #         save_dict = {"t_int":interpolator_t_int(self.t_axis)/norm,"spec_int":interpolator_spec_int(self.omega_axis)/norm_2,
    #                      "t_phi":interpolator_t_phi(self.t_axis),"spec_phi":interpolator_spec_phi(self.omega_axis)}
    #         graph_dict = {"t_int":t_int_item,"spec_int":spec_int_item,"t_phi":t_phi_item,"spec_phi":spec_phi_item}

    #         total_dict = {"save_dict":save_dict,"graph_dict":graph_dict,"This is the average":True}

    #         plotted_trace = QStandardItem(display_name)
    #         self.display_model.appendRow(plotted_trace)
    #         plotted_trace.setData(total_dict)
    #         self.display_model.setData(self.display_model.index(self.display_model.rowCount()-1,0),QBrush(QColor(*(255*x for x in to_rgb("k")),180)),Qt.BackgroundRole)

    #         return
    #     else:
    #         flag = 0
    #         for index in range(self.display_model.rowCount()):
    #             print(index)
    #             item = self.display_model.item(index)
    #             data = item.data()
    #             if "This is the average" in data:
    #                 flag = 1
    #                 break
    #         print(flag)

    #         self.time_intensity_graphWidget.removeItem(data["graph_dict"]["t_int"])
    #         self.spectrum_intensity_graphWidget.removeItem(data["graph_dict"]["spec_int"])
    #         self.time_phase_graphWidget.removeItem(data["graph_dict"]["t_phi"])
    #         self.spectrum_phase_graphWidget.removeItem(data["graph_dict"]["spec_phi"])

    #         self.display_model.removeRow(item.row())

    #         return

class TreeView(QtGui.QTreeView):    
    def edit(self, index, trigger, event):
        if trigger == QtGui.QAbstractItemView.DoubleClicked:
            # print("DoubleClick Killed!")
            return False
        return QtGui.QTreeView.edit(self, index, trigger, event)

class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return json.JSONEncoder.default(self, obj)

if __name__=="__main__":

    app = QApplication(sys.argv)

    window = SeafInterpreter()
    window.show()

    app.exec()
