import sys
import numpy as np

from lab_apps.BeamRecorder import *
from lab_apps.CameraViewer import *
if np.log2(sys.maxsize) > 40: from lab_apps.stabilisation import *
from lab_apps.SpectrometerViewer import *
from lab_apps.SpectrometerRecorder import *
from lab_apps.app_utils import *
