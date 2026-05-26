import numpy as np
import math,logging
from scipy.sparse import spdiags
from numpy import linalg

logger=logging.getLogger(__name__)

def remove_column(matrix,ind):
    """Remove column from a matrix and return the results.
    
    Args:
        matrix (2D array)
        ind (int): the column to remove
    
    Returns:
        tuple: containing the removed column as a 1D array, and the new matrix
    """ 
    column=matrix[:,ind]
    rest=np.c_[matrix[:,:ind],matrix[:,ind+1:]]
    return column,rest
    
def insert_row_column(matrix,ind):
    """Insert a row and column of zeros into a matrix.
    
    Args:
        matrix (2D array)
        ind (int): the row and column index of the zeros in the output matrix
    
    Returns:
        2D array: the matrix
    """
    n=matrix.shape[0]
    row=np.zeros(ind)
    col=row[:,None]
    return np.r_[np.c_[matrix[:ind,:ind],np.zeros((ind,1)),matrix[:ind,ind:]],
                 np.zeros((1,n+1)),
                 np.c_[matrix[ind:,:ind],np.zeros((n-ind,1)),matrix[ind:,ind:]]]
                 
"""Spectral shearing interferometry."""
def multishear_recon_complex(D,C,k_adjust=0):
    """Multiple spectral shearing interferometry reconstruction
    
    Args:
        D (...xKxN array): complex interferometric products, absolute value of which
            equals inverse of noise standard deviation.
        C (Kx1 array): shears in units of indices. Must be ordered in increasing
            absolute value.
        k_adjust (int): index of the shear for which the phase offset eta is taken 
            as zero. If None, defaults to the largest shear, since this is the
            most accurate. Note that for simulations, this means that the group
            delay of the reconstructed pulse can be out by 2*pi/(Omega*C_{k_adjust}).
            For trace with additional spatial dimensions, need k_adjust=0 (default) to
            get the correct relative delay between each slice.
            
    The equations solved are
        arg(D_{n,k}) -eta_k = arg[ E_{n+C_k} * conj(E_n) ]
    where k=0,...,K-1 runs over shears and n=max(0,-C),...,N-1-max(0,C) runs over
    frequency samples. eta_k is the unknown phase offset for each shear.
    
    Returns:
        tuple: containing:
            ephi (...xKxN array): exp(i*phi) where phi is the reconstructed phase at each
                shear iteration (usually only the final one is needed)
            eeta (...xKx1 array) of retrieved phase offsets such that eeta[...,k_adjust,0]=0
            resids (list of length K): a list of ...x1xN-abs(C_k) arrays for k=0,...,K-1 of 
                phase residuals
            slices_1 (list of length K): slices that pick out the entries of D that
                refer to sampled frequencies
    
    (c) Dane R Austin 2010, 2015, 0216
    
    Notation:
    Gamma = argD - eta
    exxx = exp(1i*xxx), where xxx is strictly real e.g. ephi
    zxxx = complex number acting as proxy for exxx, allowed to have non-unity
        magnitude
    """
    # shape of 'extra' 
    Ls=D.shape[:-2]
    K,N=D.shape[-2:]
    logger.debug('D.shape=%s, C.shape=%s',D.shape,C.shape)
    assert C.shape==(K,1)
    ## Index of maximum SNR. ephi will be set to 1 there
    #ind_max=abs(D).max(-2).argmax(-1)[...,None,None]
    # Indices into D/phi, such 
    #   phi[slices_2[k]]-phi[slices_1[k]]=arg(k,D[slices_1][k])-eta[k]
    slices_1=[slice(max(0,-C),min(N,N-C)) for C in C[:,0]]
    slices_2=[slice(max(0,C),min(N,N+C)) for C in C[:,0]]
    # Allocate arrays (for efficiency I think)
    ephi=np.ones(Ls+(K,N),dtype=complex)
    eeta=np.ones(Ls+(K,1),dtype=complex)
    eGamma=np.ones(Ls+(K,N),dtype=complex)
    
    def solve(D,C,slice_1,slice_2,ephi_p=None,dif_cov_p=None,WGC=None):
        """Form difference equations and solve for one shear
        Args:
            ephi_p: ephi from previous shear. Omit this and following arguments for
                first shear.
            div_cov_p: difference covariance matrix from previous shear
            WGC: finite difference matrix from all previous shears
        """
        absD=abs(D)
        Dn=D/absD
        Dn[np.isclose(absD,0)]=1
        if ephi_p is None:
            eeta=1;
            WGC=np.zeros((0,N))
        else:
            # Additional shear. Need to estimate eta using previous calculation.
            # From previous ephi, calculate 
            # D[slice_1]*ephi[slice_1]*conj(ephi[slice_2]) and take weighted average to get zeta.
            eetas=Dn[slice_1]*ephi_p[slice_1]*ephi_p[slice_2].conj()
            # Add variances of D and phase difference to get SNR of the eetas
            abszetas=(absD[slice_1]**(-2)+np.diag(dif_cov_p,C))**(-0.5)
            abszetas[~np.isfinite(abszetas)]=0
            zetas=eetas*abszetas
            zeta=zetas.sum()
            eeta=zeta/abs(zeta)
        eGamma=Dn*np.conj(eeta)
        # 'Complex exponential difference matrix'
        Gk=spdiags([eGamma,-np.ones(N)],[0,C],N,N).toarray()
        # Gk with weights, omitting zero-weighted rows
        inds=~np.isclose(absD,0)
        WGk=absD[inds][:,None]*Gk[inds,:]
        # Vertically concatenated WGKs
        WGC=np.concatenate([WGC,WGk],0)
        # Will only solve for zphis that have a nonzero entry in WGC. Call these
        # 'active'
        active=WGC.any(-2).nonzero()[0]
        WGC_active=WGC[:,active]
        # Partition into zero index and rest
        ind_max=WGC_active.max(0).argmax()
        WGC0_active,WGCr_active=remove_column(WGC_active,ind_max)
        # Solve
        zphir_active=-linalg.lstsq(WGCr_active,WGC0_active)[0]
        zphir_active[np.isclose(zphir_active,0)]=1
        zphi_active=np.r_[zphir_active[:ind_max],1,zphir_active[ind_max:]]
        zphi=np.ones(N,dtype=complex)
        zphi[active]=zphi_active
        # Covariance of zphi
        cov_zphir_active=linalg.inv(np.dot(WGCr_active.conj().T,WGCr_active))
        #cov_zphir[~np.isfinite(cov_zphir)]=0
        cov_zphi_active=insert_row_column(cov_zphir_active,ind_max)
        cov_zphi=np.full((N,N),cov_zphi_active.max(),dtype=complex)
        cov_zphi[active[:,None],active]=cov_zphi_active
        # Normalize
        abszphi=abs(zphi)
        ephi=zphi/abszphi
        # Covariance matrix of (Delta ephi)/ephi 
        cov_ephi_sc=cov_zphi/np.outer(zphi,zphi.conj())
        diag_cov_ephi_sc=np.diag(cov_ephi_sc).real
        dif_cov=np.add.outer(diag_cov_ephi_sc,diag_cov_ephi_sc.conj())-2*cov_ephi_sc.real
        return ephi,dif_cov,WGC,eeta,eGamma
    
    prod_Ls=np.prod(Ls) if len(Ls)>0 else 1
    for l in range(prod_Ls):
        ls=np.unravel_index(l,Ls) if len(Ls)>0 else ()
        for k,(slice_1,slice_2) in enumerate(zip(slices_1,slices_2)):
            if k==0:
                # First shear, set eta based on whole trace
                args=()
            else:
                args=ephi[ls+(k-1,)],dif_cov,WGC
            index=ls+(k,)
            ephi[index],dif_cov,WGC,eeta[index],eGamma[index]=solve(D[index],C[k,0],slice_1,slice_2,*args) #ind_max[ls+(0,0)],
            # try:
            #     ephi[index],dif_cov,WGC,eeta[index],eGamma[index]=solve(D[index],C[k,0],slice_1,slice_2,*args) #ind_max[ls+(0,0)],
            # except Exception as e:
            #     print(repr(e))
        
    # Adjust group delays, eta and Gamma so that eta of shear number k_adjust is zero
    Dphi_off=np.angle(eeta[...,[k_adjust],:])/C[k_adjust,0]
    eeta_off=np.exp(1j*Dphi_off*C)
    eeta=eeta*eeta_off.conj()
    eGamma=eGamma*eeta_off
    ephi=ephi*np.exp(1j*np.arange(N)*Dphi_off)
    
    # Compute residuals
    resids=[np.angle(ephi[...,[-1],slice_2]*ephi[...,[-1],slice_1].conj()*eGamma[...,[k],slice_1].conj()) for k,(slice_1,slice_2) in enumerate(zip(slices_1,slices_2))]
    if 1:
        return ephi,eeta,resids,slices_1,eGamma
    else:
        return ephi[...,[-1],:],eeta,resids,slices_1
        
if __name__=="__main__":
    np.array_equal(insert_row_column(np.array([[1,2,3],[4,5,6],[7,8,9]]),1),
      np.array([[ 1.,  0.,  2.,  3.],
                [ 0.,  0.,  0.,  0.],
                [ 4.,  0.,  5.,  6.],
                [ 7.,  0.,  8.,  9.]]))
                    
    import fourier as ft
    import pyqtgraph_extended as pg
    np.random.seed()
    
    def test_multishear(omega,Ef_orig,C,noise,make_plot):
        C=np.asarray(C)[:,None]
        Omega=omega[1]-omega[0]
        phi_orig=np.angle(Ef_orig)
        t=ft.conj_axis(omega)
        ftd=ft.FTD(x=t,k=omega,sign=1)
        Et=ftd.inv_trans(Ef_orig)
        Et2=Et*np.exp(1j*Omega*C*t)
        Ef_shear=ftd.trans(Et2)
        D=Ef_shear*Ef_orig.conj()
        D[1:,:]*=np.exp(1j*np.random.random_sample((C.shape[0]-1,1))*2*math.pi)#  0.5)#1j#1#np.exp(1j*np.random.random_sample((len(C)-1,1))*2*math.pi)
        D+=(np.random.standard_normal(D.shape)+1j*np.random.standard_normal(D.shape))*noise/2**0.5
    
        ephi,eeta,resids,slices=multishear_recon_complex(D,C,0) 
        ephi=ephi[-1]
        ephi*=np.exp(1j*np.angle((Ef_orig*abs(Ef_orig)*ephi.conj()).sum(-1,keepdims=True)))
        phi_rec=np.angle(ephi)
        phi_rec+=2*math.pi*np.round((phi_orig-phi_rec)/(2*math.pi))
        
        Ef_rec=abs(Ef_orig)*np.exp(1j*phi_rec)
        
        error=((abs(Ef_orig-Ef_rec)**2).sum()/(abs(Ef_orig)**2).sum())**0.5
        
        if make_plot:
            glw=pg.GraphicsLayoutWidget()
            plt=glw.addAlignedPlot(labels={'left':'D','bottom':'omega'},title='error %g'%error)
            plt.plot(omega,abs(Ef_orig),pen='k')
            for k,Ef in enumerate(Ef_shear):
                plt.plot(omega,abs(Ef),pen=pg.tableau10[k])
            lplt=plt
            glw.nextRows()
            
            plt=glw.addAlignedPlot(labels={'left':'phi','bottom':'omega'})
            plt.setXLink(lplt)
            plt.plot(omega,phi_orig,pen='b')
            plt.plot(omega,phi_rec[-1],pen='r')
            lplt=plt
            glw.nextRows()
            plt=glw.addAlignedPlot(labels={'left':'resids','bottom':'omega'})
            plt.setXLink(lplt)
            for k,(resid,slc) in enumerate(zip(resids,slices)):
                plt.plot(omega[slc],resid.squeeze(),pen=pg.tableau10[k])
            lplt=plt
            glw.nextRows()
            plt=glw.addAlignedPlot(labels={'left':'abs resids','bottom':'omega'})
            plt.setXLink(lplt)
            for k,(resid,tD,slc) in enumerate(zip(resids,D,slices)):
                plt.plot(omega[slc],abs((np.exp(1j*resid.squeeze())-1)*tD[slc]),pen=pg.tableau10[k])
            glw.show()
            return error,glw
        else:
            return error
    
    Omega=0.01
    omega=np.arange(1.65,3.0,Omega)
    a=0.8
    tau=105
    omega_0=2.35
    Ef_orig=np.exp(-((omega-omega_0)/0.1)**2+1j*(omega-omega_0)**2*0.5*200)*(np.exp(1j*omega*tau/2)+a*np.exp(-1j*omega*tau/2))
    Cs=[1],[-1],[1,1],[1,-1],[-1,1],[1,2],[-1,2],[1,-2],[1,3],[1,-3],[1,4],[1,-4] # 
    for C in Cs:
        error=test_multishear(omega,Ef_orig,C,0,False)
        print(C,error)
        assert error<1e-4
    noise=0.1
    errors=[np.array([test_multishear(omega,Ef_orig,C,0.1,False) for _ in range(100)]) for C in Cs]
    print('For same number of shears, error should decrease with absolute value of shear ratio')
    for C,error in zip(Cs,errors):
        print(C,error.mean())
    
    #error,glw=test_multishear(omega,Ef_orig,C,0.1,True)
    
    
    
    
    
    
    
    
    
    
    
    
