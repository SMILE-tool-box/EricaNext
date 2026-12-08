"""Fit the central ARM peaks of an existing SMILE-2+/SMILE-3 comparison."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import compare_smile2p_smile3 as comparison


def fit_peak(values, kind):
    edges = np.arange(-30., 32., 2.)
    y = np.histogram(values, edges)[0]
    x = (edges[:-1] + edges[1:]) / 2
    def model(p):
        # Integrate the peak over each histogram bin; background is counts/degree.
        amp, center, width, bg = p
        lo, hi = edges[:-1], edges[1:]
        if kind == 'lorentzian':
            peak = width / 2 * (np.arctan(2*(hi-center)/width)-np.arctan(2*(lo-center)/width))
        else:
            from scipy.special import erf
            sigma = width / (2*np.sqrt(2*np.log(2)))
            peak = sigma*np.sqrt(np.pi/2)*(erf((hi-center)/(np.sqrt(2)*sigma))-erf((lo-center)/(np.sqrt(2)*sigma)))
        return amp*peak+bg*(hi-lo)
    def residual(p):
        mu = np.maximum(model(p), 1e-12)
        term = mu-y
        nz = y>0
        term[nz] += y[nz]*np.log(y[nz]/mu[nz])
        return np.sign(mu-y)*np.sqrt(2*np.maximum(term,0))
    initial=[max(y.max()-np.median(y),1)/2,x[np.argmax(y)],8,max(np.percentile(y,20),.1)/2]
    res=least_squares(residual,initial,bounds=([0,-20,.1,0],[np.inf,20,80,np.inf]),max_nfev=4000)
    cov=np.linalg.inv(res.jac.T@res.jac)
    se=np.sqrt(np.diag(cov))
    p=res.x
    assert res.success and np.all(np.isfinite(se)) and .1<p[2]<80
    return {'model':kind+' + constant','fit_range_deg':[-30,30],'bin_width_deg':2,
            'FWHM_deg':float(p[2]),'FWHM_stat_error_deg':float(se[2]),
            'center_deg':float(p[1]),'center_stat_error_deg':float(se[1]),
            'poisson_deviance':float(np.sum(res.fun**2)),'ndof':len(y)-len(p),
            'parameters':p.tolist(),'covariance':cov.tolist()}, edges, model(p)


def observed_fwhm(values, bin_width, low=-90.):
    """Half-maximum crossings of the observed histogram, without a fitted baseline."""
    edges = np.arange(low, 180. + bin_width, bin_width)
    h = np.histogram(values, edges)[0]
    x = (edges[:-1] + edges[1:]) / 2
    candidates = np.flatnonzero((x >= -20) & (x <= 20))
    peak = candidates[np.argmax(h[candidates])]
    half = h[peak] / 2
    left, right = peak, peak
    while left > 0 and h[left] > half:
        left -= 1
    while right < len(h)-1 and h[right] > half:
        right += 1
    if left == peak or right == peak or h[left] > half or h[right] > half:
        raise ValueError('No half-maximum crossing')
    lo = x[left] + (half-h[left])/(h[left+1]-h[left])*(x[left+1]-x[left])
    hi = x[right-1] + (half-h[right-1])/(h[right]-h[right-1])*(x[right]-x[right-1])
    return {'bin_width_deg':bin_width, 'FWHM_deg':float(hi-lo),
            'left_deg':float(lo), 'right_deg':float(hi),
            'peak_deg':float(x[peak]), 'half_peak_counts':float(half)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('summary',type=Path)
    ap.add_argument('--quantity', choices=['ARM', 'SPD'], default='ARM')
    args=ap.parse_args()
    saved=json.loads(args.summary.read_text());a=saved['arguments'];out=Path(a['out'])
    captured=[]
    original=comparison.prepare
    def capture(*args,**kwargs):
        d=original(*args,**kwargs);captured.append(d);return d
    comparison.prepare=capture
    cmd=['comparison','--smile2p',a['smile2p'],'--source2',*map(str,a['source2']),
         '--smile3',*a['smile3'],'--source3',*map(str,a['source3']),'--label3',a['label3'],'--out',str(out)]
    sys.argv=cmd
    comparison.main()
    quantity=args.quantity
    bwidth=10 if quantity=='SPD' else 2
    low=-180 if quantity=='SPD' else -90
    fig,axs=plt.subplots(1,2,figsize=(12,5.5))
    result={'selection':'Fiducial + dE/dx + alpha; E0 630-700 keV','quantity':quantity,'background':'Observed width without source-off or baseline subtraction','datasets':{}}
    for ax,label,d,color in zip(axs,['SMILE-2+ Per02',a['label3']],captured,['#2467df','#c4512b']):
        m=d['masks'][-1]&(d['E0']>=630)&(d['E0']<=700)
        v=d[quantity][m];v=v[np.isfinite(v)]
        h,edges=np.histogram(v,np.arange(low,180+bwidth,bwidth))
        ax.stairs(h,edges,color=color,label=f'Data (N={len(v):,})')
        results={}
        for kind,ls in ([('lorentzian','-'),('gaussian','--')] if quantity=='ARM' else []):
            fit,bins,counts=fit_peak(v,kind);results[kind]=fit
            ax.stairs(counts,bins,color='black' if kind=='lorentzian' else '0.5',ls=ls,
                      label=f'{kind}: FWHM={fit["FWHM_deg"]:.2f} +/- {fit["FWHM_stat_error_deg"]:.2f} deg')
        widths=[observed_fwhm(v,bw,low) for bw in ([5,10,20] if quantity=='SPD' else [1,2,4])]
        result['datasets'][label]={'events':len(v),'fits':results,'observed_histogram_widths':widths}
        # Replace the inadequate fitted curves with a direct observed half-maximum marker.
        ax.clear()
        ax.stairs(h,edges,color=color,label=f'Data (N={len(v):,})')
        obs=widths[1]
        ax.hlines(obs['half_peak_counts'],obs['left_deg'],obs['right_deg'],color='black',lw=2,
                  label=f'Observed FWHM={obs["FWHM_deg"]:.1f} deg (no baseline subtraction)')
        ax.vlines([obs['left_deg'],obs['right_deg']],0,obs['half_peak_counts'],color='black',ls=':')

        ax.set(xlim=((-180,180) if quantity=='SPD' else (-60,90)),ylim=(0,None),xlabel=f'{quantity} [deg]',ylabel=f'Events / {bwidth} deg',title=label)
        ax.grid(alpha=.3);ax.legend(fontsize=8, loc='upper center', bbox_to_anchor=(.5,-.19))
    fig.suptitle(f'Observed {quantity} half-maximum width ({bwidth} deg bins; no fitted peak model)\nFiducial + dE/dx + alpha; E0 630-700 keV; background included')
    fig.tight_layout(rect=(0,0,1,.88));fig.savefig(out/f'{quantity.lower()}_width.png',dpi=150);plt.close(fig)
    (out/f'{quantity.lower()}_width.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
