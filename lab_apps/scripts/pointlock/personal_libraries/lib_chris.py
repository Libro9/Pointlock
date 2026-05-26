import numpy as np
import matplotlib as mpl
import os
import shutil
from scipy.interpolate import interp1d


def cmap_white(cmap, N=512, n=8):
    vals = np.linspace(0, 1, n)
    vals_i = np.linspace(0, 1, N)
    inferno = mpl.cm.get_cmap(cmap)
    clist = inferno(vals)
    clist[0, :] = [1, 1, 1, 1]
    clist_i = interp1d(vals, clist, axis=0)(vals_i)
    return mpl.colors.ListedColormap(clist_i)


def plot_colours(num, cmap='inferno'):
    cm = mpl.cm.get_cmap(cmap)
    plot_colours = [cm(x) for x in np.linspace(0, 0.8, num)]
    return plot_colours


def thesis_mpl_setup():
    pgf_with_latex = {
        "pgf.texsystem": "pdflatex",
        "text.usetex": True,
        "font.family": "serif",
        # blank entries should cause plots to inherit fonts from the document:
        "font.serif": [],
        "font.sans-serif": [],
        "font.monospace": [],
        "axes.labelsize": 10,
        "font.size": 10,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "pgf.preamble": [
            r"\usepackage[utf8x]{inputenc}",
            r"\usepackage[T1]{fontenc}",
        ],
        "savefig.dpi": 200
    }
    mpl.rcParams.update(pgf_with_latex)


def thesis_savefig(fig, fname, **kwargs):
    pth = os.path.join(os.path.expanduser('~'),
                       'Documents', 'Thesis', 'figures', fname+'.pgf')
    fig.savefig(pth, **kwargs)


def find_data():
    folders = []
    data_rep = r'L:\reddragon\data-rep'
    for root, dirnames, _ in os.walk(data_rep):
        for dirname in dirnames:
            if dirname == 'kagome':
                this_folder = os.path.join(root, dirname)
                print('Found folder: '+this_folder)
                if this_folder not in folders:
                    folders.append(this_folder)

    return folders


def getFolderSize(folder):
    # https://stackoverflow.com/questions/1392413/calculating-a-directory-size-using-python
    total_size = os.path.getsize(folder)
    for item in os.listdir(folder):
        itempath = os.path.join(folder, item)
        if os.path.isfile(itempath):
            total_size += os.path.getsize(itempath)
        elif os.path.isdir(itempath):
            total_size += getFolderSize(itempath)
    return total_size


def all_data_size():
    folders = find_data()
    s = 0
    for folder in folders:
        s += getFolderSize(folder)
    return s


def copy_all_data():
    folders = find_data()
    for folder in folders:
        date_name = os.path.split(os.path.dirname(folder))[-1]
        dest = os.path.join('F:', os.sep, date_name)
        print('Copying {0} to {1}'.format(getFolderSize(folder), dest))
        shutil.copytree(folder, dest)
