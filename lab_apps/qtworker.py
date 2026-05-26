from PyQt5.QtGui import *
from PyQt5.QtCore import *
import traceback, sys


class WorkerSignals(QObject):
    '''
    Defines the signals available from a running worker thread.

    Supported signals are:

    finished
        No data
    
    error
        `tuple` (exctype, value, traceback.format_exc() )
    
    result
        `object` data returned from processing, anything

    progress
        `int` indicating % progress 

    '''
    finished = pyqtSignal()
    error = pyqtSignal(tuple)
    result = pyqtSignal(object)
    progress = pyqtSignal(int)


class Worker(QRunnable):
    """
    Worker thread

    Inherits from QRunnable to handler worker thread setup, signals and wrap-up.

    param callback: The function callback to run on this worker thread. Supplied args and 
                        kwargs will be passed through to the runner.
    type callback:  function
    param args:     Arguments to pass to the callback function
    param kwargs:   Keywords to pass to the callback function

    """

    def __init__(self, fn, *args, **kwargs):
        super(Worker, self).__init__()

        # Store constructor arguments (re-used for processing)
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()    

        # Add the callback to our kwargs
        # self.kwargs['progress_callback'] = self.signals.progress        

    @pyqtSlot()
    def run(self):
        '''
        Initialise the runner function with passed args, kwargs.
        '''
        
        # Retrieve args/kwargs here; and fire processing using them
        try:
            result = self.fn(*self.args, **self.kwargs)
        except:
            traceback.print_exc()
            exctype, value = sys.exc_info()[:2]
            self.signals.error.emit((exctype, value, traceback.format_exc()))
        else:
            self.signals.result.emit(result)  # Return the result of the processing
        finally:
            self.signals.finished.emit()  # Done
            
if __name__ == "__main__":
    """
    DO NOT TRY AND RUN THIS FROM THE SCRIPT
    It doesn't like runnign from anything other than the actual command prompt.
    Open up an IPython console (just type ipython) and then copy and paste the following in to test    
    """

    import time, qtworker
    from PyQt5.QtGui import *
    from PyQt5.QtCore import *

    def testfn():
        for a in range(10000):
            if a%1000 == 0:
                print("Test is at {}%".format(a/100))
                time.sleep(1)

    worker = qtworker.Worker(testfn)
    threadpool = QThreadPool()
    threadpool.start(worker)
    print("One running")
    time.sleep(1.3)
    threadpool.start(worker)
    print("Two running")
    time.sleep(1.1)
    threadpool.start(worker)
    print("Three running")
