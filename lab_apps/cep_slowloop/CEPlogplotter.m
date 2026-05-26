%%
clear d
files = dir('CEPlog_*.mat')
N = length(files)

loadfilesoffset = 0
% loadfilesoffset = 0 ; N = 4; plottunwrapped = 1

for n=1:N-loadfilesoffset
    fn = files(n+loadfilesoffset).name;
    load(fn);
    if n==1
        d.lambda_nm = lambda_nm;
        d.log_f2f = log_f2f;
        d.log_targetCEP_radians = log_targetCEP_radians;
        d.log_CEP_radians = log_CEP_radians;
        d.log_servo = log_servo;
        d.timestamp_txt{1} = timestamp_txt;
        d.timestamp_unixepoch(1) = timestamp_unixepoch;
    else
        d.log_f2f = [d.log_f2f, log_f2f];
        d.log_targetCEP_radians = [d.log_targetCEP_radians, log_targetCEP_radians];
        d.log_CEP_radians = [d.log_CEP_radians, log_CEP_radians];
        d.log_servo = [d.log_servo, log_servo];
        d.timestamp_txt{n} = timestamp_txt;
        d.timestamp_unixepoch(n) = timestamp_unixepoch;
    end
end

d
d.timestamp_txt
dt = (d.timestamp_unixepoch(end)-d.timestamp_unixepoch(1)) / size(d.log_f2f,2);

d.time_s = (1:size(d.log_f2f,2)) * dt;


%% fft filter
meanfringe = abs( fftfilter_1d(d.lambda_nm(:), makecol(mean(d.log_f2f,2)), [0 2 4], 1, [-20 20 1e-5 1]) );


%%
%fringesfiltered = abs( fftfilter_1d(d.lambda_nm(:), d.log_f2f, [0 6 4], 1, [-20 20 1e-5 1]) );
% fringesfiltered = abs( fftfilter_1d(d.lambda_nm(:), d.log_f2f, [2.6 2 4], 1, [-20 20 1e-5 1]) );
test = abs( fftfilter_1d(d.lambda_nm(:), makecol(mean(d.log_f2f,2)), [2.6 1.5 4], 1, [-20 20 1e-5 1]) );
fringesfiltered = real( fftfilter_1d(d.lambda_nm(:), d.log_f2f, [2.6 1.5 4], 0, [-20 20 1e-5 1]) );

%%
whattoplot = 'realofac'
% d.log_targetCEP_radians = d.log_targetCEP_radians-20*pi;
% d.log_CEP_radians = d.log_CEP_radians-20*pi;
% 
try close(hf); end
ah = nan(3,2);

hf = figureNF('CEPlog',0, 'Width', 20, 'FontSize', 14);clf
% colormap(parula)
%colormap(owncolourmaps.parula_white_8bit)
%colormap(owncolourmaps.hot_white)
% colormap(hot)
colormap(bone)

% figureMove(hf, [55 5])
%sp(1) = subplot(3,1,1);
ah(1,1) = axes;

% fringedata = scaleMax1_each(bsxfun(@minus, d.log_f2f, 0.8*meanfringe));
fringedata = scaleMax1_each(d.log_f2f);
% fringedata = scaleMax1_each(fringesfiltered);

imagesc_normal(d.time_s, d.lambda_nm, fringedata);
% ht = title(sprintf('data from:  %s  until:  %s', d.timestamp_txt{1}, d.timestamp_txt{end}));
% set(ht, 'FontSize', get(ht, 'FontSize')-6)
hct = cornertext(sprintf('data from:  %s  until:  %s', d.timestamp_txt{1}, d.timestamp_txt{end}), gca, 'tl');
set(hct, 'FontSize', get(hct, 'FontSize')-4)
set(hct, 'Color', 'w')
ylabel('\lambda (nm)')
set(gca, 'XTickLabel', '')

ah(1,2) = axes;
line(fringedata(:,end), d.lambda_nm, 'Col', 'k')
% line(mean(fringedata,2), d.lambda_nm, 'Col', [1,1,1]*0.5)
% ht = title(sprintf('data from:  %s  until:  %s', d.timestamp_txt{1}, d.timestamp_txt{end}));
% set(ht, 'FontSize', get(ht, 'FontSize')-4)
%ylabel('\lambda (nm)')
set(gca, 'YTickLabel', '')
set(gca, 'XTickLabel', '')
axis tight
box on

%sp(2) = subplot(3,1,2);
ah(2,1) = axes;
line(d.time_s, d.log_targetCEP_radians/pi, 'Col', 'k')
if 0
    line(d.time_s, unwrap(d.log_CEP_radians)/pi+2, 'Col', 'r')
else
    line(d.time_s, d.log_CEP_radians/pi, 'Col', 'r')
end
ylabel('CEP (\pi rad)')
ylim(ah(2,1), [-1.25,1.25])
% set(gca, 'YTick', -1:0.5:1)

box on
%hl = legend('target CEP', 'actual CEP', 'location', 'NorthWest');
hl = legend('target CEP', 'actual CEP', 'location', 'NorthEast');
set(hl, 'FontSize', get(hl, 'FontSize')-4)
set(gca, 'XTickLabel', '')

ah(2,2) = axes;
[nel, cen] = hist(d.log_CEP_radians/pi, 100);
dCEPpi = mean(diff(cen))
line(nel,cen, 'Col', 'r', 'LineWidth', 2)
%area(nel,cen)
axis tight
box on

CEP_mean_pi = mymoment(cen, nel, 1)
CEP_rms_mrad = mymoment(cen, nel, 2)*pi*1e3
cornertext(sprintf('\\mu{} = %.1f \\pi{}rad\n\\sigma = %.0f mrad', ...
    CEP_mean_pi, CEP_rms_mrad), gca, 'tr');

set(gca, 'XTickLabel', '')
set(gca, 'YTickLabel', '')

%sp(3) = subplot(3,1,3);
ah(3,1) = axes;
plot(d.time_s, d.log_servo/4095*3.3)
ylabel('servo (V)')
xlabel('time (s)')

ah(3,2) = axes;

set(gca, 'XTickLabel', '')
set(gca, 'YTickLabel', '')
set(ah(3,2), 'Visible', 'off')

linkMultiAxis(ah(:,1), 'XXX')
linkMultiAxis(ah(1,:), 'YY')
linkMultiAxis(ah(2,:), 'YY')


set_axes_grid(ah, [nan,-1,15,-1,15,-1,100],[100,-3,nan,-1,nan],hf)


if 0
    %%
    set(hf, 'PaperPositionMode', 'auto')
    plotsaver(hf, 'fileformat', 'png', 'filename', 'CEPlog_unlockedslowloop_readofac')
end

