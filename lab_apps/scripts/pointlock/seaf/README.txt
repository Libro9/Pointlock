Notes on the SEA-F-SPIDER, T Barnard 28/03/2023:

To run, ensure the python repository is properly installed, then run run_app.py using python.

When installing, keep in mind that pyqtgraph extensions is homebrew code by Dane, and doesn't work properly. 
If you comment out the offending sections it seems to be ok.

The sea spider app requires the vimba camera viewer software to be installed - you may have to restart the PC to get the drivers properly installed

To align, ensure the ancilla beams go through the filters and then overlap on the webcam, before overlapping the IR beam to be measured. 
If they are slightly off the chip that is expected - overlap can be optimised using the 2nd harmonic from the BBO.
Try not to touch any mirrors in the sea spider itself, although the last mirror before the spectrometer can be adjusted to get the beam through the slit.

For temporal overlap, attach a fast scope to the photodiode and remove the piece of cardboard that blocks the 2nd harmonic of the 800 beams and the IR fundamental.
This may also require some adjusting of the last mirror, as the alignment into the photodiode is not exactly the same as into the slit.
It is very helpful to have a long adjustable delay stage, as light moves ~30 cm in one ns. Currently a PI stage is set up, which can be moved using PIMikroMove software.
Move quickly through the delays and look for the 'flash' (two vertical dots, green for 1800nm, blue for 1400nm), use micrometer in IR arm for fine adjust.
 
The servo motors should be controlled using the Pololu Maestro software - it seems to be ok to keep this open even when the sea-spider app is running.

In the software, unclick every box except AB shear (including the reconstruction ones), then set to continuous. 
Adjust the trace for contrast in the interference fringes, then move the left hand rectangle such that it covers the trace.
You can ignore the lines on the right hand of the screen - if you can cut them out then that is better.
Once this is good retick everything (including reconstruction), and take a single trace.
The reconstruction should be ok - make sure the box is over one of the side peaks in the fourier transform.
Use best judgement to see if the reconstructed trace is reasonable - in particular check if the spectrum matches the measured one.
(the units of the spectrum are fs^-1, so it is inverted from wavelength).

You can take multiple traces at once by selecting the number desired and clicking fill, but this usually doesn't work.

The software can save a file, but for some bizarre reason all it does is pickle the input to the software and not the reconstruction itself.
In order to reinterpret the saved files you can use the seaf-interpreter.py program that is saved in scripts, which will reconstruct the traces, display them and save the display as a JSON

To calibrate the spectrometer, use a Kr lamp (or other thing with well defined spectral lines). 
Adjust the image plane of the camera until the lines are sharp, then compare to a spectrometer trace for the correct values. 
The spec_cal.py script doesn't work, but the config file is human readable so the calibration can be put in there by hand.

Good luck, and have fun :)
