import os


vuv = os.path.abspath('L:\\reddragon\\data-rep\\VUV')
# vuv = os.path.abspath('E:\\Liquid HHG')
combined_folder = os.path.join(vuv,'Combined_scans')
processed_folder = os.path.join(vuv,'processed_scans')
energy_calib_folder = os.path.join(vuv,'MCP_calib')
scattering_folder = os.path.join(vuv,'collision_probabilities','lookup_table')
movie_folder = os.path.join(vuv,'processed_scans','animations')
if not os.path.exists(processed_folder): os.makedirs(processed_folder) # if the folder for processed data does not exist, create it.

scan_dict = {'intensity_2.5_030719_bgd2':\
{'data_path': os.path.join(vuv,'20190703','20190703_125815__WP_Polarizer_idler_IPA_420mw_800mbar_MCPH_2pt5_iris_open_wedge_in_cutoffScan_2'),\
'background_path': os.path.join(vuv,'20190703','Background_after_second_scan'),
'harmonic_window': ((100,850),(520,670)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'intensity'},

             'CEP_forward_back_050719_bgdf':\
{'data_path':  os.path.join(vuv,'20190705','20190705_171633_Wedge_Polarizer_idler_IPA_420mw_1300mbar_MCPH_2pt5_iris_clipped_cutoffScan'),\
'background_path': os.path.join(vuv,'20190705','Background_at_start_of_final_scan_20s_5frames'),
'harmonic_window': ((100,850),(520,670)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

             'intensity_290719_MCP3pt5':\
{'data_path': os.path.join(vuv,'20190729','20190729_160742_WP_Polarizer_idler_IPA_500mw_1000mbar_MCPH_3pt5_iris_open_wedge_0mm_focus_34mm_topOfJet_12s'),\
'background_path': os.path.join(vuv,'20190729','BeforeScan_12BackgroudSeries_2'),
'harmonic_window': ((100,850),(620,720)),
'find_islands_harshness': 0.15,
'enlarge_by': 5,
'mask_x': 0.86,
'positive_outlier_tolerance': 3,
'blacklisted_files': [],
'type': 'intensity'},

             'intensity_290719_MCP5':\
{'data_path': os.path.join(vuv,'20190729','20190729_174349_WP_Polarizer_idler_IPA_500mw_1000mbar_MCPH_5_iris_open_wedge_0mm_focus_34mm_topOfJet_12s'),\
'background_path': os.path.join(vuv,'20190729','BEforeScan_12BackGroundSeries_3_3frames'),
'harmonic_window': ((100,600),(660,720)),
'find_islands_harshness': 0.15,
'positive_outlier_tolerance': 3,
'blacklisted_files': [],
'type': 'intensity'},

             'CEP_300719_ipa':\
{'data_path': os.path.join(vuv,'20190730','20190730_132652_Wedge_Polarizer_idler_IPA_460mw_800mbar_MCPH_3pt5_iris_clipped_cutoffScan'),\
'background_path': os.path.join(vuv,'20190730','CEPScan_800mbarArgon_BackgroundSeries_1_20s_3frames'),
'harmonic_window': ((100,850),(570,670)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 8,
'blacklisted_files': [*range(45,61)],#, 7,12,29],
'type': 'CEP'},

			 'CEP_310719_ipa':\
{'data_path': os.path.join(vuv,'20190730','20190731_121528_Wedge_Polarizer_idler_IPA_2750mbar_470mw_1000mbar_MCPH_4_iris_clipped_cutoffScan'),\
'background_path': os.path.join(vuv,'20190730','HCF_800mbarArgon_MCPH4_10s_backg_3frames'),
'harmonic_window': ((100,850),(520,670)),	
'positive_outlier_tolerance': 6},

             'CEP_300719_krypton':\
{'data_path': os.path.join(vuv,'20190730','20190730_180720_Wedge_Polarizer_idler_Krypton_1750mbar_460mw_800mbar_MCPH_6_iris_open_cutoffScan'),\
'background_path': os.path.join(vuv,'20190730','Krypton_1750mbar_HCF_800mbarArgon_MCPH6_2_s_backg_3frames'),
'harmonic_window': ((100,850),(520,670)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

             'CEP_310719_krypton':\
{'data_path': os.path.join(vuv, '20190731','20190731_181156_Wedge_Polarizer_idler_Krypton_500mbar_500mw_800mbar_MCPH_5pt5_iris_open_cutoffScan'),\
'background_path': os.path.join(vuv,'20190731','HCF_800mbarArgon_MCPH4pt5_500ms_gasooff_backg_10frames'),
'harmonic_window': ((100,850),(600,750)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

			 'intensity_120819_MCP2.5':\
{'data_path': [os.path.join(vuv,'20190812','20190812_164101_WP_Polarizer_idler_IPA_260mw_1100mbar_MCPH_2pt5_iris_open_2slash3OfJet_10s_x3_x10'),\
                    os.path.join(vuv,'20190812','20190812_172112_WP_Polarizer_idler_IPA_260mw_1100mbar_MCPH_2pt5_iris_open_2slash3OfJet_10s_x3_x10_continued')],\
'background_path': os.path.join(vuv,'20190812','HCF_600mbarArgon_MCPH2pt5_10s_backg_2_6frames'),
'harmonic_window': ((0,850),(500,750)),
'find_islands_harshness': 0.15,
'enlarge_by': 5,
'mask_x': 0.86,
'positive_outlier_tolerance': 20,
'blacklisted_files': [[1],[239,241,233,251,252,258,220,216]],
'type': 'intensity'},

			 'intensity_120819_MCP2.5_pt1':\
{'data_path': os.path.join(vuv,'20190812','20190812_164101_WP_Polarizer_idler_IPA_260mw_1100mbar_MCPH_2pt5_iris_open_2slash3OfJet_10s_x3_x10'),\
'background_path': os.path.join(vuv,'20190812','HCF_600mbarArgon_MCPH2pt5_10s_backg_2_6frames'),
'harmonic_window': ((0,850),(400,800)),
'find_islands_harshness': 0.15,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'intensity'},

             'Marys_horizontal_scan':\
{'data_path': os.path.join(vuv,'20190813','Marys_horizontal_scan'),\
'background_path': os.path.join(vuv,'20190813','1s_backgrounds_10frames'),
'harmonic_window': ((0,850),(400,800)),
'find_islands_harshness': 0.15,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'static'},

             'intensity_120819_MCP2.5_pt2':\
{'data_path': os.path.join(vuv,'20190812','20190812_172112_WP_Polarizer_idler_IPA_260mw_1100mbar_MCPH_2pt5_iris_open_2slash3OfJet_10s_x3_x10_continued'),\
'background_path': os.path.join(vuv,'20190812','HCF_600mbarArgon_MCPH2pt5_10s_backg_2_6frames'),
'harmonic_window': ((0,850),(400,800)),
'find_islands_harshness': 0.15,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'intensity'},

			 'intensity_130819_MCP2.5_pt2':\
{'data_path': os.path.join(vuv,'20190813','20190813_143632_WP_Polarizer_idler_IPA_280mw_870mbar_MCPH_2pt5_iris_open_1slash3OfJet_10s_x3_x9'),\
'background_path': os.path.join(vuv,'20190813','5_s_backg_b4_scan_5frames'),
'harmonic_window': ((0,850),(400,800)),
'find_islands_harshness': 0.15,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'intensity'},
			 
			 'CEP_310719_ipa':\
{'data_path': os.path.join(vuv, '20190731','20190731_121528_Wedge_Polarizer_idler_IPA_2750mbar_470mw_1000mbar_MCPH_4_iris_clipped_cutoffScan'),\
'background_path': os.path.join(vuv,'20190731','HCF_800mbarArgon_MCPH4pt5_500ms_gasooff_backg_10frames'),
'harmonic_window': ((100,850),(600,690)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

             'CEP_280819_ipa_270mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_154012_CEPscan_15s_MCPH4cm_HCF_1000mbarArgon_280mWbeforeiris_270mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((100,850),(600,690)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

             'CEP_280819_ipa_150mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_135618_CEPscan_15s_MCPH5cm_HCF_1000mbarArgon_280mWbeforeiris_150mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((100,850),(600,690)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

             'CEP_280819_ipa_140mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_142817_CEPscan_15s_MCPH4cm_HCF_1000mbarArgon_280mWbeforeiris_140mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((100,850),(600,690)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

             'CEP_280819_ipa_210mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_150305_CEPscan_15s_MCPH4cm_HCF_1000mbarArgon_280mWbeforeiris_210mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((100,850),(600,690)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},
			 
			 'CEP_190819_ipa':\
{'data_path': os.path.join(vuv, '20190819','20190819_151820_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_280mW before iris_180mWafter_2'),\
'background_path': os.path.join(vuv,'20190819','1415_beforeScan_60s_MCPH5cm_HCF_1100mbarArgon_15s_background_series_3frames'),
'harmonic_window': ((0,900),(575,725)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 5,
'blacklisted_files': [*range(1,33),123,124],
'type': 'CEP'},

			 'CEP_270819_ipa':\
{'data_path': os.path.join(vuv, '20190827','20190827_153701_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_260mWbeforeiris_165mWafter'),\
'background_path': os.path.join(vuv,'20190827','MCPH5cm_set_of_3_bkgs_15s_3frames'),
'harmonic_window': ((75,900),(600,675)),
'find_islands_harshness': 0.3,
'positive_outlier_tolerance': 4,
'blacklisted_files': [],
'type': 'CEP'},

			 'CEP_280819_ipa_150mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_135618_CEPscan_15s_MCPH5cm_HCF_1000mbarArgon_280mWbeforeiris_150mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((75,900),(600,675)),
'find_islands_harshness': 0.25,
'positive_outlier_tolerance': 4,
'blacklisted_files': [],
'type': 'CEP'},

			 'CEP_280819_ipa_140mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_142817_CEPscan_15s_MCPH4cm_HCF_1000mbarArgon_280mWbeforeiris_140mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((75,900),(600,675)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 12,
'blacklisted_files': [],
'type': 'CEP'},

			 'CEP_280819_ipa_210mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_150305_CEPscan_15s_MCPH4cm_HCF_1000mbarArgon_280mWbeforeiris_210mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((75,900),(600,675)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},

			 'CEP_280819_ipa_270mW':\
{'data_path': os.path.join(vuv, '20190828','20190828_154012_CEPscan_15s_MCPH4cm_HCF_1000mbarArgon_280mWbeforeiris_270mWafter'),\
'background_path': os.path.join(vuv,'20190828','15_background_series_3frames'),
'harmonic_window': ((75,900),(575,675)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 6,
'blacklisted_files': [],
'type': 'CEP'},


			 'CEP_071119_ipa_fullscan':\
{'data_path': os.path.join(vuv, '20191107','20191107_115843_20191107_111419_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_280mW_before iris_1cm_MCPH5_2piscan'),\
'background_path': os.path.join(vuv,'20191107','15s_bgd_series_end_of_scan'),
'harmonic_window': ((75,900),(630,700)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 5,
'blacklisted_files': [*range(32,60)],
'type': 'CEP'},

			 'CEP_071119_ipa_twothirdsscan':\
{'data_path': os.path.join(vuv, '20191107','20191107_111419_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_280mW_before iris_1cm'),\
'background_path': os.path.join(vuv,'20191107','15s_bgd_series_end_of_scan'),
'harmonic_window': ((75,900),(575,675)),
'find_islands_harshness': 0.2,
'positive_outlier_tolerance': 5,
'blacklisted_files': [],
'type': 'CEP'},

			 'CEP_081119_ipa_fullscan':\
{'data_path': os.path.join(vuv, '20191108','20191108_154342_20191107_111419_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_checklbmW_before iris_9mm_MCPH5_2piscan'),\
'background_path': os.path.join(vuv,'20191108','15s_bgd_series_end_of_scan'),
'harmonic_window': ((75,900),(630,700)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 5,
'blacklisted_files': [],
'type': 'CEP'},

			 'CEP_211119_ipa_fullscan':\
{'data_path': os.path.join(vuv, '20191121','20191121_122637_CEPscan_15s_MCPH5cm_HCF_1100mbarArgon_checklbmW_before_iris_checklb_MCPH5_2piscan'),\
'background_path': os.path.join(vuv,'20191121','15s_bgd_series_end_of_scan'),
'harmonic_window': ((75,900),(580,700)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 5,
'blacklisted_files': [*range(63,63)],
'type': 'CEP'},

			 'CEP_221119_ipa_fullscan':\
{'data_path': os.path.join(vuv, '20191122','20191122_165103_CEPscan_5s_MCPH5cm_HCF_1100mbarArgon_260mW_before_iris_checklb_MCPH5_2piscan'),\
'background_path': os.path.join(vuv,'20191122','5s_bgd_series_of_10_end_of_scan_10frames'),
'harmonic_window': ((75,900),(605,700)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 6,
'blacklisted_files': [*range(110,123)],
'type': 'CEP'},

			 '271119_ellipticity_scan':\
{'data_path': os.path.join(vuv, '20191127','20191127_142802_QWP_scan_ArPressure_1200_mbar_jet_pressure_3pr5_bar_mcp_5cm'),\
'background_path': os.path.join(vuv,'20191127','bgrnd_series_of_3_qwp_scan_10s_after_scan_3frames'),
'harmonic_window': ((0,900),(600,710)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 8,
'blacklisted_files': [x for x in range(167) if x not in [*range(122)]],
'type': 'ellipticity',
'length': 61},

			 '181219_ellipticity_scan':\
{'data_path': os.path.join(vuv, '20191218','20191218_161138_QWP_finer_scan_ArPressure_1100_mbar_jet_pressure_4pt5_bar_mcp_5cm_2'),\
'background_path': os.path.join(vuv,'20191218','backgroundd_series_of_3_5seconds_after_second_scan_3frames'),
'harmonic_window': ((0,900),(450,710)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 8,
'blacklisted_files': [*range(120,130),274,275],
'type': 'ellipticity',
'length': 60},

			 '130819_horizontal_scan':\
{'data_path': os.path.join(vuv, '20190813'),\
'background_path': os.path.join(vuv,'20191218','backgroundd_series_of_3_5seconds_after_second_scan_3frames'),
'harmonic_window': ((0,900),(450,710)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 8,
'blacklisted_files': [*range(120,130),274,275],
'type': 'ellipticity',
'length': 60},

			 '190819_MCPH_scan':\
{'data_path': os.path.join(vuv, '20190819'),\
'background_path': os.path.join(vuv,'20190819','MCP_position_scan'),
'harmonic_window': ((0,900),(450,710)),
'find_islands_harshness': 0.4,
'positive_outlier_tolerance': 8,
'blacklisted_files': [*range(120,130),274,275],
'type': 'ellipticity',
'length': 60},

			 'basti_CEP':\
{'data_path': os.path.join(vuv, '20190128','20190128_182203_wedge_scan_idler_MCP_2250_MCPH_0_lens_25mm_iris_10mm_wedge_0mm_fibre_1100_10_sec_realigned'),\
'background_path': os.path.join(vuv,'20190128','background_idler_MCP_2250_MCPH_0_lens_25mm_iris_9mm_wedge_0mm_fibre_1100_10_sec_DMSO'),
'harmonic_window': ((0,900),(450,710)),
'find_islands_harshness': 0.1,
'positive_outlier_tolerance': 8,
'blacklisted_files': [],
'type': 'CEP',
'length': 26}


}
