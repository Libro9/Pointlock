import sys
import traceback
from PyQt5 import QtGui, QtWidgets, QtWidgets


def error_window(title='Python Application'):
    """Creates a function that can be set as the
    sys.excepthook in order to be run when an exception occurs.
    This one displays the exception in a message box with a
    "Show details" button that shows the full traceback.
    Therefore no command line is needed to see errors.

    Args:
        title (str, optional): Title for the message box
                               (should be same as application)

    Returns:
        function: function to be set as excepthook as in
                  sys.excepthook = error_window(title)
    """
    def mye(type, value, tback):
        msg = QtWidgets.QMessageBox()
        msg.setWindowTitle(title)
        msg.setIcon(QtWidgets.QMessageBox.Critical)
        msg.setText('An Exception occurred:')
        msg.setInformativeText(''.join(
            traceback.format_exception_only(type, value)) +
            (100 * '_') + '\n' +  # hack to make window larger
            'For full traceback click "Show Details".')
        msg.setDetailedText(''.join(
            traceback.format_exception(type, value, tback)))
        msg.exec()  # exec() instead of show() blocks other windows
        sys.__excepthook__(type, value, tback)
    return mye
