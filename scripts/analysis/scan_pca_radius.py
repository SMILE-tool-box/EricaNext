"""Fixed-Pe, no-ToT, window-zero PCA radius and distance-weight study."""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
import ROOT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from weighted_local_pca import fit_local
from graph_track_endpoints import raw_cloud
from try_pca_coincidence import read_result
from try_pca_endpoints import evaluate,metrics


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cohort',type=Path,required=True,help='Directory with selected_raw_run03/06.root and run03/06_window0.root')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--radii',nargs='+',type=float,default=[2.,4.,6.,10.],help='Inclusive local PCA sphere radii [mm]')
    ap.add_argument('--decay-fraction',type=float,default=.5,help='Exponential decay length / sphere radius [dimensionless]')
    ap.add_argument('--velocity',type=float,default=.39358,help='Recorded drift velocity [mm/clock]')
    ap.add_argument('--offset',type=float,default=133.69,help='Recorded GEM clock [clock]')
    ap.add_argument('--gem',type=float,default=5.,help='GEM z [mm]')
    ap.add_argument('--source',nargs=3,type=float,default=[-380.,-1090.,-1412.],help='Source used for evaluation only [mm]')
    a=ap.parse_args()
    if min(a.radii)<=0 or a.decay_fraction<=0:ap.error('Positive radii and decay fraction required')
    if len(set(a.radii))!=len(a.radii):ap.error('Duplicate radius')
    a.out.mkdir(parents=True,exist_ok=True)
    variants=[(r,weighted) for r in a.radii for weighted in [False,True]]
    rows=[];examples=[];failures=[Counter() for _ in variants]
    for run in ['03','06']:
        old=read_result(a.cohort/f'run{run}_window0.root')
        rf=ROOT.TFile.Open(str(a.cohort/f'selected_raw_run{run}.root'))
        t=rf.Get('TPC_RawTreeWriter/raw');t.SetBranchStatus('*',0)
        for b in ['event_id','hit_a_strip','hit_a_clock','hit_c_strip','hit_c_clock']:t.SetBranchStatus(b,1)
        assert t.GetEntries()==len(old['evt_id'])
        for i,evt in enumerate(old['evt_id']):
            assert t.GetEntry(i)>0 and int(t.event_id)==int(evt)
            points=raw_cloud(t,a.velocity,a.offset,a.gem);pe=old['Pe'][i]
            reference=fit_local(points,pe,10.)
            assert reference['valid'] and reference['n_used']==old['n_used'][i]
            assert np.allclose(reference['Ve'],old['Ve'][i],rtol=0,atol=1e-7)
            # All trial spheres are subsets of this ball; keep every point in the largest ball.
            local=points[np.sum((points-pe)**2,axis=1)<=max(a.radii)**2]
            fits=[]
            for j,(r,weighted) in enumerate(variants):
                f=fit_local(local,pe,r,r*a.decay_fraction if weighted else None)
                fits.append(f)
                if not f['valid']:failures[j][f['reason']]+=1
            row={'run':int(run),'evt':int(evt),'Pe':pe,'Pg':old['Pg'][i],'Ke':old['Ke'][i],
                 'Eg':old['Eg'][i],'baseline_Ve':old['Ve'][i],
                 'valid':np.array([f['valid'] for f in fits]),
                 'Ve':np.array([f['Ve'] if f['valid'] else [np.nan]*3 for f in fits]),
                 'n_used':np.array([f['n_used'] for f in fits]),
                 'linearity':np.array([f.get('linearity',np.nan) for f in fits])}
            rows.append(row)
            if len(examples)<4:examples.append((row,points.copy()))
            if len(rows)%500==0:print(f'Validated and fitted {len(rows)} events',flush=True)
        rf.Close()
    d={key:np.array([r[key] for r in rows]) for key in rows[0]}
    assert len(rows)==4957,'Unexpected input cohort'
    evaluated=[]
    for j in range(len(variants)):
        result={k:np.full(len(rows),np.nan) for k in ['ARM','SPD','angle','dc']}
        valid=d['valid'][:,j]
        computed=evaluate(d['Ke'][valid],d['Eg'][valid],d['Pg'][valid],d['Pe'][valid],d['Ve'][valid,j],np.array(a.source))
        for key,val in computed.items():result[key][valid]=val
        evaluated.append(result)
    baseline=evaluate(d['Ke'],d['Eg'],d['Pg'],d['Pe'],d['baseline_Ve'],np.array(a.source))
    for j,result in enumerate(evaluated):
        v=d['valid'][:,j]
        assert np.allclose(result['ARM'][v],baseline['ARM'][v],rtol=0,atol=1e-10),'ARM changed with fixed Pe'
    common=np.all(d['valid'],axis=1)
    common_alpha=common&np.all(np.column_stack([np.abs(x['dc'])<.5 for x in evaluated]),axis=1)
    report={'arguments':{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},
            'selection':'Fixed window0 valid-PCA cohort, fiducial+dE/dx and E0 630-700 keV BEFORE alpha',
            'input_events':len(rows),'window_clock':0.,'tot_correction':False,
            'weight':'exp(-distance / (decay_fraction * radius)), weighted centroid and covariance; equal weights as control',
            'fixed_quantities':'Pe, Pg, Eg, Ke, raw cloud and source; only PCA radius/weights change',
            'background':'No subtraction; not an acceptance or truth-position resolution measurement',
            'variants':[],'stages':[]}
    labels=[]
    for j,(r,weighted) in enumerate(variants):
        label=f'R={r:g} mm '+('weighted' if weighted else 'uniform');labels.append(label)
        v=d['valid'][:,j]
        report['variants'].append({'label':label,'radius_mm':r,'decay_mm':r*a.decay_fraction if weighted else None,
            'valid_events':int(v.sum()),'valid_percent':float(v.mean()*100),'failures':dict(failures[j]),
            'n_used_median':float(np.median(d['n_used'][v,j])) if v.any() else None,
            'own_valid_before_alpha':metrics(evaluated[j],v)})
    masks=[]
    for name in ['Common valid, before alpha','Own valid + own alpha (different subsets)','Common alpha across all variants']:
        stage={'selection':name,'methods':{}}
        for j,label in enumerate(labels):
            m=common if name.startswith('Common valid') else (common_alpha if name.startswith('Common alpha') else d['valid'][:,j]&(np.abs(evaluated[j]['dc'])<.5))
            stage['methods'][label]=metrics(evaluated[j],m)
        report['stages'].append(stage)
    # Compare weighting within each radius on that pair's shared valid events.
    report['paired_radii']=[]
    for k,r in enumerate(a.radii):
        j=2*k;pair=d['valid'][:,j]&d['valid'][:,j+1]
        direction_dot=np.sum(d['Ve'][pair,j]*d['Ve'][pair,j+1],axis=1)
        report['paired_radii'].append({'radius_mm':r,'events':int(pair.sum()),
            'uniform':metrics(evaluated[j],pair),'weighted':metrics(evaluated[j+1],pair),
            'opposite_hemisphere_percent':float(np.mean(direction_dot<0)*100) if pair.any() else None})
    # Two simple summary plots: retention and same-event HPR versus radius.
    fig,axs=plt.subplots(1,2,figsize=(12,4.8))
    for weighted,color in [(False,'#2467df'),(True,'#c4512b')]:
        jj=[j for j,(_,w) in enumerate(variants) if w==weighted]
        label='Distance weighted' if weighted else 'Uniform'
        axs[0].plot(a.radii,[report['variants'][j]['valid_percent'] for j in jj],'o-',color=color,label=label)
        axs[1].plot(a.radii,[report['stages'][0]['methods'][labels[j]].get('HPR_deg',np.nan) for j in jj],'o-',color=color,label=label)
    axs[0].set(ylabel='Direction available [%]',ylim=(0,102),title=f'Retention out of {len(rows):,} events')
    axs[1].set(ylabel='HPR [deg]',title=f'Same {common.sum():,} events, before alpha')
    for ax in axs:ax.set_xlabel('Local PCA radius [mm]');ax.set_xticks(a.radii);ax.grid(alpha=.3);ax.legend()
    fig.suptitle('Fixed Pe; no ToT correction; window 0 clock; weighted decay length = radius / 2')
    fig.tight_layout(rect=(0,0,1,.9));fig.savefig(a.out/'radius_summary.png',dpi=140);plt.close(fig)
    fig,axs=plt.subplots(2,2,figsize=(14,10))
    colors=plt.cm.viridis(np.linspace(.1,.85,len(a.radii)))
    for row,(name,m) in enumerate([('Same events, before alpha',common),('Common alpha intersection',common_alpha)]):
        for j,(r,weighted) in enumerate(variants):
            color=colors[j//2];style='--' if weighted else '-';label=labels[j]
            spd=evaluated[j]['SPD'][m];spd=spd[np.isfinite(spd)];edges=np.arange(-180,181,10)
            axs[row,0].stairs(np.histogram(spd,edges)[0]/max(len(spd),1)/10,edges,color=color,ls=style,label=label)
            angle=np.sort(evaluated[j]['angle'][m]);stat=metrics(evaluated[j],m)
            axs[row,1].step(angle,np.arange(1,len(angle)+1)/max(len(angle),1),where='post',color=color,ls=style,label=f'{label}: HPR={stat.get("HPR_deg",float("nan")):.1f}')
        axs[row,0].set(xlim=(-180,180),xlabel='SPD [deg]',ylabel='Fraction / deg',title=f'{name}, N={m.sum():,}: SPD')
        axs[row,0].set_ylim(0,1.35*max(float(p.get_data().values.max()) for p in axs[row,0].patches))
        axs[row,1].set(xlim=(0,180),ylim=(0,1),xlabel='Angular distance [deg]',ylabel='Cumulative fraction',title=f'{name}, N={m.sum():,}: PSF')
        axs[row,1].axhline(.5,color='0.6',ls=':')
        for ax in axs[row]:ax.grid(alpha=.3);ax.legend(fontsize=7,loc='upper right' if ax==axs[row,0] else 'lower right')
    fig.suptitle('Local PCA radius / distance-weight comparison (solid: uniform; dashed: weighted)\nPe and energy fixed; background included; ARM is identical on identical events')
    fig.tight_layout(rect=(0,0,1,.93));fig.savefig(a.out/'radius_comparison.png',dpi=120);plt.close(fig)
    gallery(examples,variants,a.out)
    for j,result in enumerate(evaluated):
        for key,value in result.items():d[f'method{j}_{key}']=value
    d['common_valid']=common;d['common_alpha']=common_alpha
    np.savez_compressed(a.out/'radius_events.npz',**d)
    (a.out/'radius_summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)


def gallery(examples,variants,out):
    fig,axs=plt.subplots(len(examples),3,figsize=(14,4*len(examples)),squeeze=False)
    chosen=[(10.,False,'0.2'),(4.,False,'#2467df'),(4.,True,'#c4512b')]
    for row,(d,points) in enumerate(examples):
        pe=d['Pe']
        for col,(j,k) in enumerate([(0,2),(1,2),(0,1)]):
            ax=axs[row,col];ax.scatter(points[:,j],points[:,k],s=2,color='0.65',alpha=.3,rasterized=True)
            ax.scatter(*pe[[j,k]],marker='*',s=100,color='red',label='Fixed Pe')
            for radius,weighted,color in chosen:
                if (radius,weighted) not in variants:continue
                index=variants.index((radius,weighted))
                if not d['valid'][index]:continue
                v=d['Ve'][index]
                ax.annotate('',xy=(pe+10*v)[[j,k]],xytext=pe[[j,k]],arrowprops={'arrowstyle':'->','color':color,'lw':2})
                ax.plot([],[],color=color,label=f'R={radius:g} '+('weighted' if weighted else 'uniform'))
            for radius in [4,10]:ax.add_patch(Circle(pe[[j,k]],radius,fill=False,color='0.5',ls=':',lw=.7))
            ax.set(xlabel='XYZ'[j]+' [mm]',ylabel='XYZ'[k]+' [mm]');ax.set_aspect('equal',adjustable='datalim');ax.grid(alpha=.2)
            if k==2:ax.invert_yaxis()
            if col==0:ax.set_title(f'run{d["run"]:02d}, evt {d["evt"]}; Ke={d["Ke"]:.1f} keV',fontsize=10)
            if row==0 and col==2:ax.legend(fontsize=7)
    fig.suptitle('First four pre-alpha cohort events; fixed Pe, radius/weight changes only\nArrow length is a fixed 10 mm, not electron range; dotted circles: 4 and 10 mm spheres projected')
    fig.tight_layout(rect=(0,0,1,.94));fig.savefig(out/'radius_examples.png',dpi=110);plt.close(fig)


if __name__=='__main__':main()
