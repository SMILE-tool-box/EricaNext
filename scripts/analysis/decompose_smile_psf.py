"""Counterfactual angular-error decomposition on fixed selected ETCC events."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import compare_smile2p_smile3 as comparison


def distance(t, r, az):
    return np.degrees(np.arccos(np.clip(np.cos(t)*np.cos(r)+np.sin(t)*np.sin(r)*np.cos(az),-1,1)))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('summary',type=Path)
    a=vars(ap.parse_args());saved=json.loads(a['summary'].read_text());args=saved['arguments'];out=Path(args['out'])
    datasets=[];original=comparison.prepare
    def capture(*args,**kwargs):
        d=original(*args,**kwargs);datasets.append(d);return d
    comparison.prepare=capture
    sys.argv=['comparison','--smile2p',args['smile2p'],'--source2',*map(str,args['source2']),
              '--smile3',*args['smile3'],'--source3',*map(str,args['source3']),
              '--label3',args['label3'],'--out',str(out)]
    comparison.main()
    fig,axs=plt.subplots(2,2,figsize=(13,9),sharex=True,sharey=True)
    report={'selection':'Same fiducial+dE/dx+alpha events; 630<=E0<=700 keV; no re-selection after correction',
            'interpretation':'Truth-assisted diagnostic only, not achievable resolution or source/background separation',
            'direct_definition':'True polar t=angle(inc,g), rec polar r=angle(Vi,g); polar correction r=t (not conventional energy ARM)',
            'cone_definition':'Set r=phi_kin, retain measured scattering plane; conventional ARM=t-phi_kin',
            'datasets':{}}
    for row,(label,d) in enumerate(zip(['SMILE-2+ Per02',args['label3']],datasets)):
        m=d['masks'][-1]&(d['E0']>=630)&(d['E0']<=700)
        m &= np.isfinite(d['SPD'])
        t,r,k,az=[d[key][m] for key in ['true_polar','rec_polar','kin_polar','SPD']];az=np.radians(az)
        observed=d['angle'][m]
        closed=distance(t,r,az)
        assert np.allclose(observed,closed,rtol=0,atol=1e-5),'Spherical geometry does not close'
        records={}
        for col,(definition,polar) in enumerate([('Momentum-sum Vi',r),('Kinematic cone (diagnostic)',k)]):
            curves=[('Baseline',distance(t,polar,az),'0.3'),
                    ('Polar error removed' if col==0 else 'ARM removed',distance(t,t,az),'#2467df'),
                    ('SPD removed',np.degrees(np.abs(t-polar)),'#c4512b')]
            ax=axs[row,col];res={}
            for name,v,color in curves:
                ordered=np.sort(v)
                ax.step(ordered,np.arange(1,len(v)+1)/len(v),where='post',color=color,
                        label=f'{name}: HPR={np.median(v):.1f}, r68={np.percentile(v,68):.1f} deg')
                res[name]={'HPR_deg':float(np.median(v)),'r68_deg':float(np.percentile(v,68))}
            ax.axhline(.5,color='0.6',ls=':');ax.set(xlim=(0,180),ylim=(0,1),title=f'{label}\n{definition}; N={m.sum():,}',xlabel='Angular distance [deg]',ylabel='Cumulative event fraction')
            ax.grid(alpha=.3);ax.legend(fontsize=8,loc='lower right');records[definition]=res
        report['datasets'][label]={'events':int(m.sum()),'excluded_undefined_SPD':int((d['masks'][-1]&(d['E0']>=630)&(d['E0']<=700)).sum()-m.sum()),'results':records}
    fig.suptitle('PSF error decomposition on fixed events (background included)\nLeft: actual Vi polar error; right: energy-defined ARM on Compton cone',fontsize=13)
    fig.tight_layout(rect=(0,0,1,.92));fig.savefig(out/'psf_decomposition.png',dpi=130);plt.close(fig)
    (out/'psf_decomposition.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
