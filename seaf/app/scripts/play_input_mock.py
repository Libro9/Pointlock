import seaf,seaf.app,optics.ssi,seaf.app.mock_pulse
#mock=seaf.MockTrace()
mock_trace=seaf.mock_trace.MockTrace()

#mock.ancillae_blocked=True
config=mock_trace.make_config(include_shear_cal=True)
print(config)
w=seaf.Input(config=config,mock=mock_trace)
w.show()
print(w.get_config())
