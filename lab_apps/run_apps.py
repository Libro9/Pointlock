from PyQt5 import QtGui, QtWidgets,QtCore
import sys
import logging
import lab_apps

def _Qtsetup(func):
    def Qtsetup_wrapper():
        if QtGui.QApplication.instance() is None:
            app = QtGui.QApplication(sys.argv)
        else:
            app = QtGui.QApplication.instance()
        _font = QtGui.QFont("Tahoma", 8)
        app.setFont(_font)
        out = func()
        if app is not None:
            sys.exit(app.exec_())
        return out
    return Qtsetup_wrapper

@_Qtsetup
def generic_beam_recorder():
    logging.basicConfig()
    logging.getLogger(lab_apps.LoggerWidget.__module__).setLevel(logging.DEBUG)
    widget=lab_apps.BeamRecorder()
    widget.setWindowTitle('BeamRecorder')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget

@_Qtsetup    
def generic_3beam_recorder():
    widget=lab_apps.ThreeBeamRecorder()
    widget.setWindowTitle('BeamRecorder')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget

@_Qtsetup  
def generic_4beam_recorder():
    widget=lab_apps.FourBeamRecorder()
    widget.setWindowTitle('BeamRecorder')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget
    
@_Qtsetup  
def webcam_viewer():
    from hardware.webcam import WebcamWidget
    widget=lab_apps.CameraViewer(WebcamWidget())
    widget.setWindowTitle('Webcam')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget

@_Qtsetup
def EHD_viewer():
    from hardware.EHD_407UV import EHDCamWidget
    widget=lab_apps.CameraViewer(EHDCamWidget())
    widget.setWindowTitle('UV Camera')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget
    
@_Qtsetup  
def RD_stage1_stretcher_cams():
    logging.basicConfig()
    logging.getLogger(lab_apps.LoggerWidget.__module__).setLevel(logging.DEBUG)
    widget=lab_apps.ThreeBeamRecorder(folders=['stage1_coll','stage1_foc','stretcher'],tags=['Stage 1 Beam','Stage 1 Focus','Stretcher'])
    widget.setWindowTitle('BeamRecorder')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget
    
@_Qtsetup
def TwoPointStabiliser():
    from hardware.webcam import WebcamWidget
    from hardware.picomotor import NewFocus8742MirrorWidget,NewFocus8742Mirror,NewFocus8742
    base_controller = NewFocus8742()
    mirrors = [NewFocus8742Mirror(base_controller) for i in range(2)]
    mirror_widgets = [NewFocus8742MirrorWidget(mirror) for mirror in mirrors]
    widget = lab_apps.TwoPointStabiliser(mirror_widgets,[WebcamWidget(),WebcamWidget()])
    widget.setWindowTitle('Stabiliser')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget
    
@_Qtsetup
def RGBSpectrometerViewer():
    from hardware.RGBphotonics import RGBSpectrometerWidget
    widget = lab_apps.SpectrometerViewer(RGBSpectrometerWidget())
    widget.setWindowTitle('RGB photonics')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget
    
@_Qtsetup
def OscillatorSpectrometer():
    from hardware.photon_control import PhotonControlSpectrometerWidget
    widget = lab_apps.SpectrometerRecorder(PhotonControlSpectrometerWidget(),tag='Oscillator')
    widget.setWindowTitle('Oscillator Spectrum')
    widget.show()
    widget.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    return widget
    

