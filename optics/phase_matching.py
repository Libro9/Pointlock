from optics.dispersion import material_dispersion,refractive_index,refractive_index_uniaxial
from physdata import SI

def longitudinal_phase_mismatch_BBO(lamb_1,sign_1,pol_1,lamb_2,sign_2,pol_2,pol_3,theta):    
    def klamb_pol(pol):
        if pol=='o':
            return lambda lamb:2*np.pi/lamb*refractive_index(lamb,name='BBOo')
        elif pol=='e':
            return lambda lamb:2*np.pi/lamb*refractive_index_uniaxial('BBO',lamb,theta)
    klamb_1=klamb_pol(pol_1)
    klamb_2=klamb_pol(pol_2)
    klamb_3=klamb_pol(pol_3)
    
    omega_1=2*pi*SI['c']/lamb_1
    omega_2=2*pi*SI['c']/lamb_2
    omega_3=omega_1*sign_1+omega_2*sign_2
    lamb_3=2*pi*SI['c']/omega_3
    
    Deltak=klamb_1(lamb_1)*sign_1+klamb_2(lamb_2)*sign_2-klamb_3(lamb_3)
    k_1
    
    
    
    
    

    
