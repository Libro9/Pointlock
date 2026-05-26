Each folder contains the necessary things to run an app:
    a.  The .py script which actually runs the app and sets everything up
    b.  The .cmd script which simply runs the .py script without a command line
        and makes sure it's run with the "lab" environment activated
    c.  The .png file which is used as the taskbar icon and window icon for the app
    d.  The .ico file (should be the same image as the .png) which is used as the
        icon for the shortcut created with make_shortcuts.py (see below)

The apps are run with some extra features added:
    1.  Any python exceptions (errors) that occur will be displayed in a message box
        This makes a simultaneous command line unnecessary except for debugging
        (which would be done in an IDE anyway)
    2.  Each app is given a taskbar icon. These are stored here as .png files.
        They are not unique, e.g. at the moment all spectrometer viewers have the rainbow.
    3.  The script make_shortcuts.py creates a folder on the Desktop with a shortcut to each 
        app. It does this by searching each folder for the files listed above.