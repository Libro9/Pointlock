"""Simple script to create shortcuts to QOLSLC apps.
Iterates through all subfolders and uses the name of the .cmd file
as the name for the shortcut, and finds the .ico file to use as the icon
"""
import os
import winshell
from win32com.client import Dispatch


def make_shortcut(shell, dir, name, target, icon_path):
    """Generic function to make a shortcut given its parameters

    Args:
        shell (shell object): The shell object
        dir (string): path to the directory in which the shortcut is created
        name (string): File name of the shortcut
        target (string): path to the .cmd file
                         which the shortcut should point to
        icon_path (string): path to the .ico file for the icon
    """
    shortcut = shell.CreateShortCut(os.path.join(dir, name) + '.lnk')
    working_dir = os.path.split(target)[0]  # directory containing the target
    shortcut.Targetpath = target
    shortcut.WorkingDirectory = working_dir
    shortcut.IconLocation = icon_path
    shortcut.save()


def main():
    """Main function: First, create folder on the desktop for the shortcuts.
    Then create a Windows shell which can be used to create shortcuts.
    Then loop through subfolders (of the folder containing
    this script) and find .cmd and .ico files. The .cmd file is the target
    of the shortcut and the name of the .cmd file becomes the name of the
    shortcut. The .ico is used as the icon for the shortcut.

    Raises:
        Exception: Raised if .ico file was not found
    """
    desktop = winshell.desktop()  # path to desktop
    shortcut_dir = os.path.join(desktop, 'QOLSLC apps')
    if not os.path.isdir(shortcut_dir):
        os.mkdir(shortcut_dir)  # make folder if it doesnt exist
    shell = Dispatch('WScript.Shell')  # shell "object"
    subfolders = [item for item in os.listdir('.')
                  if os.path.isdir(item)]  # subfolders of current folder
    for folder in subfolders:
        path = os.path.abspath(folder)
        cmd_file = [item for item in os.listdir(path)
                    if item.endswith('.cmd')][0]
        name = cmd_file.split('.')[0]  # only the name without extension
        target = os.path.join(path, cmd_file)  # full path to .cmd
        icon_file = [item for item in os.listdir(path)
                     if item.endswith('.ico')][0]
        if not icon_file:
            raise Exception('Could not find .ico file - aborting')
        icon_path = os.path.join(path, icon_file)  # full path to .ico
        make_shortcut(shell, shortcut_dir, name, target, icon_path)


if __name__ == '__main__':
    main()
