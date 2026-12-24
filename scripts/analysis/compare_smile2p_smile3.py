"""Compare measured SMILE-2+ and SMILE-3 with shared energy, dE/dx and alpha cuts."""
import argparse
import glob
import json
from pathlib import Path
import numpy as np
import ROOT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import compare_etcc_cuts as cec

MC2 = 510.9989461

def read_smile2p(path):
    f = ROOT.TFile.Open(str(path))
    if not f or f.IsZombie():
        raise OSError(path)
    t = f.Get('Reconstruct/s2t')
    if not t:
        raise ValueError('Missing Reconstruct/s2t')
    df = ROOT.RDataFrame(t)
    cols = ['Ee', 'Len_TRA', 'err_flag', 'Hit_Flag_Num']
    for out, branch in [('Eg', 'Eg'), ('Pe', 'Pe_TRA'), ('Ve', 'Ve_TRA'), ('Pg', 'Pg'),
                        ('track_min', 'Track_Min'), ('track_max', 'Track_Max')]:
        for j in range(1 if out == 'Eg' else 3):
            name = f'{out}{j}'
            df = df.Define(name, f'{branch}[{j}]')
            cols.append(name)
    d = df.AsNumpy(cols)
    f.Close()
    d['Ke'], d['Eg'], d['Len'] = d.pop('Ee'), d.pop('Eg0'), d.pop('Len_TRA')
    d['has_track'] = (d['err_flag'] == 0) & (d['Hit_Flag_Num'] == 1)
    return d

def prepare(d, source, zrange):
    pe, pg = [np.column_stack([d[f'{v}{j}'] for j in range(3)]) for v in ['Pe', 'Pg']]
    if 'Ve0' in d:
        e = np.column_stack([d[f'Ve{j}'] for j in range(3)])
    else:
        e = d.pop('electron')
    def unit(v):
        return v / np.linalg.norm(v, axis=1)[:, None]
    with np.errstate(invalid='ignore', divide='ignore'):
        g, e, inc = unit(pg-pe), unit(e), unit(pe-np.array(source))
        ke, eg = d['Ke'], d['Eg']
        e0 = ke+eg
        cp = 1-MC2*ke/(e0*eg)
        ca = (1-MC2/eg)*np.sqrt(ke/(ke+2*MC2))
        dc = np.sum(g*e, axis=1)-ca
        vi = unit(eg[:,None]*g+np.sqrt(ke*(ke+2*MC2))[:,None]*e)
        arm = np.degrees(np.arccos(np.clip(np.sum(g*inc, axis=1),-1,1))-np.arccos(np.clip(cp,-1,1)))
        angle = np.degrees(np.arccos(np.clip(np.sum(vi*inc,axis=1),-1,1)))
        spd = cec.scatter_plane_deviation(inc,vi,g)
    base = (d['has_track']==1) & (ke>0) & (eg>0) & (np.abs(cp)<=1)
    for v in [pe,pg,e,vi]:
        base &= np.all(np.isfinite(v) & (np.abs(v)<1e6),axis=1)
    base &= np.isfinite(dc) & np.isfinite(e0)
    fid = np.ones(len(ke),bool)
    for j in range(3):
        lo,hi = (-153.6,153.6) if j<2 else zrange
        fid &= (d[f'track_min{j}']>lo+5) & (d[f'track_max{j}']<hi-5)
    dedx = (d['Len']>913.9*(np.maximum(ke,0)/1000)**2+2.2) & (d['Len']<1975.9*(np.maximum(ke,0)/1000)**1.4+7) & (d['Len']<270)
    masks = [base,base&fid,base&dedx,base&fid&dedx,base&fid&dedx&(np.abs(dc)<.5)]
    return dict(E0=e0, ARM=arm, SPD=spd, angle=angle, masks=masks,
                true_polar=np.arccos(np.clip(np.sum(g*inc, axis=1),-1,1)),
                rec_polar=np.arccos(np.clip(np.sum(g*vi, axis=1),-1,1)),
                kin_polar=np.arccos(np.clip(cp,-1,1)))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--smile2p',type=Path,required=True)
    ap.add_argument('--source2',type=float,nargs=3,default=[0,0,-1626],help='SMILE-2+ source [mm]')
    ap.add_argument('--smile3',nargs='+',required=True,help='Reconstruction ROOT glob patterns')
    ap.add_argument('--source3',type=float,nargs=3,required=True,help='SMILE-3 source [mm]')
    ap.add_argument('--label3',default='SMILE-3')
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    files=sorted({p for pattern in a.smile3 for p in glob.glob(pattern)})
    if not files: ap.error('No SMILE-3 input files')
    a.out.mkdir(parents=True,exist_ok=True)
    d2=read_smile2p(a.smile2p)
    d3,audit=cec.read_events(files)
    # Read electron direction from the same single_hit rows; no cross-file event join.
    parts=[]
    for p in files:
        df=ROOT.RDataFrame('Reconstruct/single_hit',p)
        for j in range(3): df=df.Define(f'ee{j}',f'Ve[{j}]')
        x=df.AsNumpy(['ee0','ee1','ee2'])
        parts.append(np.column_stack([x[f'ee{j}'] for j in range(3)]))
    d3['electron']=np.concatenate(parts)
    data=[('SMILE-2+ Per02',prepare(d2,a.source2,(27,332)),'#2467df'),
          (a.label3,prepare(d3,a.source3,(5,317)),'#c4512b')]
    names=['Track','Fiducial','dE/dx','Fiducial + dE/dx','Fiducial + dE/dx + alpha']
    fig,axs=plt.subplots(5,4,figsize=(20,20))
    result={'arguments':{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},'smile3_files':files,
            'smile3_join_audit':audit,'cuts':{'energy_keV':[630,700],'fiducial_margin_mm':5,
            'smile2p_z_mm':[27,332],'smile3_z_mm':[5,317],'xy_mm':[-153.6,153.6],
            'dedx':'913.9*(Ke/1000)^2+2.2 < Len < 1975.9*(Ke/1000)^1.4+7; Len <270 mm',
            'alpha':'abs(cos_alpha_geo-cos_alpha_kin)<0.5','Ke':'positive only','Eg':'positive only',
            'background':'No subtraction; observed distributions',
            'baseline2':'err_flag==0 and Hit_Flag_Num==1, finite valid TRA vectors',
            'baseline3':'has_track==1, finite valid vectors'},'stages':[]}
    for row,name in enumerate(names):
        st={'cut':name}
        for label,d,color in data:
            m=d['masks'][row]
            win=m&(d['E0']>=630)&(d['E0']<=700)
            ang=d['angle'][win]
            st[label]={'events_before_energy_window':int(m.sum()),'events':int(win.sum()),
                       'HPR_deg':float(np.median(ang)) if len(ang) else None,
                       'r68_deg':float(np.percentile(ang,68)) if len(ang) else None,
                       'ARM_median_deg':float(np.median(d['ARM'][win])) if len(ang) else None,
                       'SPD_abs_median_deg':float(np.nanmedian(np.abs(d['SPD'][win]))) if len(ang) else None}
            axs[row,0].hist(d['E0'][m],bins=np.arange(0,1505,5),histtype='step',density=False,color=color,label=f'{label}: N={m.sum():,}')
            for col,key,edges in [(1,'SPD',np.arange(-180,181,10)),(2,'ARM',np.arange(-90,91,2))]:
                vals=d[key][win];vals=vals[np.isfinite(vals)]
                axs[row,col].stairs(np.histogram(vals,edges)[0]/max(len(vals),1)/np.diff(edges),edges,color=color,label=f'{label}: N={len(vals):,}')
            order=np.sort(ang)
            axs[row,3].step(order,np.arange(1,len(order)+1)/max(len(order),1),where='post',color=color,label=f'{label}: HPR={np.median(ang):.1f} deg')
        for col,(title,xlabel) in enumerate([('Energy spectrum','E0 [keV]'),('SPD','SPD [deg]'),('ARM','ARM [deg]'),('PSF containment','Angular distance [deg]')]):
            ax=axs[row,col];ax.set_title(f'{name}: {title}');ax.set_xlabel(xlabel);ax.grid(alpha=.3);ax.legend(fontsize=7)
            if col==0:
                ax.set_yscale('log');ax.axvspan(630,700,color='0.5',alpha=.15);ax.set_ylabel('Events / 5 keV')
            elif col==3:
                ax.set(xlim=(0,180),ylim=(0,1),ylabel='Cumulative fraction');ax.axhline(.5,color='0.5',ls=':')
            else: ax.set_ylabel('Fraction / deg')
        result['stages'].append(st)
    fig.suptitle('Measured SMILE-2+ vs SMILE-3; shared dE/dx, alpha and E0 window (630-700 keV)\n'
                 'Fiducial: 5 mm inside each detector; spectra have no E0 window; no background subtraction',fontsize=13)
    fig.tight_layout(rect=(0,0,1,.96));fig.savefig(a.out/'comparison.png',dpi=100);plt.close(fig)
    (a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    for st in result['stages']:print(st,flush=True)

if __name__=='__main__': main()
