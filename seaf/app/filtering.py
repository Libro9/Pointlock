import logging
from ..filtering import *
from PyQt5 import QtGui, QtWidgets,QtCore
import pyqtgraph_extended as pg

logger=logging.getLogger(__name__)

class FiltererObject(Filterer,QtCore.QObject):
    # emits the trace key
    filtered_changed=QtCore.pyqtSignal(tuple)
    filtered_axes_changed=QtCore.pyqtSignal()
    
    def __init__(self,parent=None,*args,**kwargs):
        QtCore.QObject.__init__(self,parent)
        Filterer.__init__(self,finalize=False,*args,**kwargs)  
        self.plots_widget=self._setup_plots()
        self.settings_widget=self._setup_settings()
        self.input_online_changed(self.input.online)
        
    def _setup_plots(self):
        """One row for each trace categ."""
        self.plots={}
        glw=pg.GraphicsLayoutWidget()
        glw.addLabel('Input',col=1)
        glw.addLabel('Transform',col=4)
        glw.addLabel('Ampl.',col=7)
        glw.addLabel('Phase',col=11)
        glw.nextRows()
        def make_row(trace_categ,bottom):
            # Input
            plt=glw.addAlignedPlot(labels={'left':'y (pix)'})
            if bottom:
                plt.setLabel('bottom','x (pix)')
            else:
                plt.hideAxis('bottom')
            image=plt.image(np.zeros((2,2)),lut=pg.get_colormap_lut())
            input=dict(plot=plt,image=image)
            # Transform
            plt=glw.addAlignedPlot(labels={'left':'ky (rad/pix)'})
            if bottom:
                plt.setLabel('bottom','kx (rad/pix)')
            else:
                plt.hideAxis('bottom')
            image=plt.image(np.zeros((2,2)),lut=pg.get_colormap_lut())
            rect=self.rects[trace_categ]
            roi=pg.RectROI(rect.ll,rect.size,centered=True,sideScalers=True,pen=pg.mkPen('g',width=2))
            roi.sigRegionChangeFinished.connect(lambda roi,trace_categ=trace_categ:self.roi_changed(roi,trace_categ))
            plt.addItem(roi)
            transform=dict(plot=plt,image=image,roi=roi)
            # Ampl
            plt=glw.addAlignedPlot(labels={'left':'y (pix)'})
            if bottom:
                plt.setLabel('bottom','x (pix)')
            else:
                plt.hideAxis('bottom')
            image=plt.image(np.zeros((2,2)),lut=pg.get_colormap_lut())
            ampl=dict(plot=plt,image=image)
            glw.addHorizontalSpacer(10)
            # Phase
            plt=glw.addAlignedPlot()
            plt.hideAxis('left')
            if bottom:
                plt.setLabel('bottom','x (pix)')
            else:
                plt.hideAxis('bottom')
            image=plt.image(np.zeros((2,2)),lut=pg.get_colormap_lut())
            phase=dict(plot=plt,image=image)
            # Finishing
            glw.nextRows(space=10)
            row=dict(input=input,transform=transform,ampl=ampl,phase=phase)
            if not bottom:
                for plot in row.values():
                    plot['plot'].hideAxis('bottom')
            return row
        self.plots={trace_categ:make_row(trace_categ,trace_categ=='shear') for trace_categ in trace_categs}
        rows=list(self.plots.values())
        ref_x_plot=rows[0]['input']['plot']
        ref_k_plot=rows[0]['transform']['plot']
        for row in rows[1:]:
            def setXYLink(a,b):
                a.setXLink(b)
                a.setYLink(b)
            setXYLink(row['input']['plot'],ref_x_plot)
            setXYLink(row['transform']['plot'],ref_k_plot)
            setXYLink(row['ampl']['plot'],ref_x_plot)
            setXYLink(row['phase']['plot'],ref_x_plot)
        return glw
        
    def _setup_settings(self):
        return QtGui.QWidget()
        
    # def process_input_axes(self):
    #     super().process_input_axes()
    #     # Update plot rects
    #     for row in self.plots.values():
    #         def set_rect(plot,x,y):
    #             row[plot]['image'].setRect(pg.axes_to_rect(x,y))
    #         set_rect('input',self.xi,self.yi)
    #         set_rect('transform',self.kxi,self.kyi)
    
    def input_online_changed(self,value):
        if value:
            self.process_input_axes()
           
    def transform(self,key):
        super().transform(key)
        if key not in trace_plot_key_to_categ:
            return
        trace_categ=trace_plot_key_to_categ[key]
        def set_image(plot,data,x,y):
            if data.ndim==3:
                data=data[-1]
            item=self.plots[trace_categ][plot]['image']
            item.setImage(data.T)
            item.setRect(pg.axes_to_rect(x,y))
        if key in self.input.traces:
            set_image('input',self.input.traces[key],self.xi,self.yi)
            set_image('transform',np.log10(abs(self.transformed[key])),self.kxi,self.kyi)
        else:
            set_image('input',np.zeros((2,2)),self.xi,self.yi)
            set_image('transform',np.ones((2,2)),self.kxi,self.kyi)
                
    def process_filtered_axes(self):
        super().process_filtered_axes()
        # # Update plot rects
        # for trace_categ,row in self.plots.items():
        #     def set_image(plot,x,y):
        #         item=row[plot]['image']
        #         item.setRect(pg.axes_to_rect(x,y))
        #     set_image('ampl',self.x,self.y)
        #     set_image('phase',self.x,self.y)
        self.filtered_axes_changed.emit()
        
    def filter(self,key,internal=False):
        super().filter(key)        
        if key in trace_plot_key_to_categ:
            logger.debug('Updating %s filtered plot',' '.join(key))
            trace_categ=trace_plot_key_to_categ[key]
            row=self.plots[trace_categ]
            def set_image(plot,data,x,y):
                item=row[plot]['image']
                if data.ndim==3:
                    data=data[-1]
                item.setImage(data.T)
                item.setRect(pg.axes_to_rect(x,y))
            if key in self.filtered:
                filtered=self.filtered[key]
                set_image('ampl',abs(filtered),self.x,self.y)
                set_image('phase',np.angle(filtered),self.x,self.y)
            else:
                set_image('ampl',np.zeros((2,2)),self.x,self.y)
                set_image('phase',np.zeros((2,2)),self.x,self.y)
        if not internal:
            self.filtered_changed.emit(key)
    
    def roi_changed(self,roi,trace_categ):
        self.rects[trace_categ].set_ll_size(roi.pos(),roi.size())
        self.process_filtered_axes()
