"""Offline trial of two PCA endpoint candidates; never uses source position to choose a head."""
import argparse
import glob
import json
from pathlib import Path
import numpy as np
import ROOT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import compare_etcc_cuts as cec
import compare_smile2p_smile3 as comp
from plot_pca_track_examples import cloud


def local_direction(points, pe, radius=10., min_points=3):
    used=points[np.sum((points-pe)**2,axis=1)<=radius**2]
    if len(used)<min_points:return None
    center=used.mean(axis=0)
    val,vec=np.linalg.eigh(np.cov(used,rowvar=False,bias=True))
    direction=vec[:,-1]
    dot=np.dot(direction,center-pe)
    if val[-1]<=0 or abs(dot)<1e-12:return None
    if dot<0:direction=-direction
    return direction, len(used), val[::-1], center


def endpoints(points, radius, cap_low=.01, cap_high=.05):
    """Mean of points in the 1-5% and 95-99% projection caps (no source input)."""
    center=points.mean(axis=0)
    val,vec=np.linalg.eigh(np.cov(points,rowvar=False,bias=True))
    if val[-1]<=0:return None
    projection=(points-center)@vec[:,-1]
    cuts=np.quantile(projection,[cap_low,cap_high,1-cap_high,1-cap_low])
    candidates=[]
    for lo,hi in [cuts[:2],cuts[2:]]:
        mask=(projection>=lo)&(projection<=hi)
        if not mask.any():return None
        pe=points[mask].mean(axis=0)
        fit=local_direction(points,pe,radius)
        if fit is None:return None
        v,n,e,c=fit
        candidates.append((pe,v,n,e,c))
    return candidates


def alpha_score(ke,eg,pg,pe,ve):
    g=pg-pe;g=g/np.linalg.norm(g)
    kin=(1-comp.MC2/eg)*np.sqrt(ke/(ke+2*comp.MC2))
    return abs(float(g@ve-kin))


def evaluate(ke,eg,pg,pe,ve,source):
    def unit(v):return v/np.linalg.norm(v,axis=1)[:,None]
    g=unit(pg-pe);inc=unit(pe-source)
    vi=unit(eg[:,None]*g+np.sqrt(ke*(ke+2*comp.MC2))[:,None]*ve)
    cp=1-comp.MC2*ke/((eg+ke)*eg)
    ca=(1-comp.MC2/eg)*np.sqrt(ke/(ke+2*comp.MC2))
    return {'ARM':np.degrees(np.arccos(np.clip(np.sum(g*inc,axis=1),-1,1))-np.arccos(cp)),
            'SPD':cec.scatter_plane_deviation(inc,vi,g),
            'angle':np.degrees(np.arccos(np.clip(np.sum(vi*inc,axis=1),-1,1))),
            'dc':np.sum(g*ve,axis=1)-ca}


def metrics(d,m):
    v=d['angle'][m];spd=d['SPD'][m];arm=d['ARM'][m]
    if not len(v):return {'events':0}
    return {'events':len(v),'HPR_deg':float(np.median(v)),'r68_deg':float(np.percentile(v,68)),
            'ARM_median_deg':float(np.median(arm)),'ARM_IQR_deg':float(np.diff(np.percentile(arm,[25,75]))[0]),
            'SPD_abs_median_deg':float(np.nanmedian(np.abs(spd))),
            'SPD_within30_percent':float(np.mean(np.abs(spd)<30)*100)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--recon',action='append',required=True,help='One reconstruction glob per run')
    ap.add_argument('--raw',action='append',required=True,help='Matching raw ROOT per run, same order')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--endpoint-method',choices=['pca','graph'],default='pca',help='Endpoint geometry method')
    ap.add_argument('--voxel-mm',type=float,default=1.,help='Graph voxel side [mm]')
    ap.add_argument('--graph-cap-mm',type=float,default=2.,help='Graph endpoint cap geodesic radius [mm]')
    ap.add_argument('--radius',type=float,default=10.,help='Local PCA sphere radius [mm]')
    ap.add_argument('--cap-low',type=float,default=.01,help='Projection outer trim fraction [dimensionless]')
    ap.add_argument('--cap-high',type=float,default=.05,help='Projection endpoint cap fraction [dimensionless]')
    ap.add_argument('--velocity',type=float,required=True,help='Drift speed [mm/clock], from processing log')
    ap.add_argument('--offset',type=float,required=True,help='GEM clock offset [clock]')
    ap.add_argument('--gem',type=float,default=5.,help='GEM z [mm]')
    ap.add_argument('--source',nargs=3,type=float,required=True,help='Evaluation source position [mm]; not used for endpoint selection')
    a=ap.parse_args()
    if len(a.recon)!=len(a.raw):ap.error('Pair --recon and --raw per run')
    if not 0<=a.cap_low<a.cap_high<.5 or a.radius<=0 or a.voxel_mm<=0 or a.graph_cap_mm<0:ap.error('Invalid geometry parameters')
    a.out.mkdir(parents=True,exist_ok=True)
    records=[];examples=[];audit=[]
    for run,(pattern,rawpath) in enumerate(zip(a.recon,a.raw)):
        paths=sorted(glob.glob(pattern))
        if not paths:raise FileNotFoundError(pattern)
        rf=ROOT.TFile.Open(rawpath)
        if not rf or rf.IsZombie():raise OSError(rawpath)
        raw=rf.Get('TPC_RawTreeWriter/raw');raw.SetBranchStatus('*',0)
        for b in ['event_id','hit_a_strip','hit_a_clock','hit_c_strip','hit_c_clock']:raw.SetBranchStatus(b,1)
        if raw.BuildIndex('event_id')<0:raise ValueError('Cannot index raw events')
        seen=set()
        for path in paths:
            d,join=cec.read_events([path]);audit.extend(join)
            f=ROOT.TFile.Open(path)
            frame=ROOT.RDataFrame(f.Get('Reconstruct/single_hit'))
            for j in range(3):frame=frame.Define(f'ee{j}',f'Ve[{j}]')
            v=frame.AsNumpy(['ee0','ee1','ee2']);ve=np.column_stack([v[f'ee{j}'] for j in range(3)])
            d['electron']=ve.copy();old=comp.prepare(d,a.source,(5,317))
            base=old['masks'][3]&(old['E0']>=630)&(old['E0']<=700)
            pca=f.Get('ElectronDirectionPCA/pca');pca.BuildIndex('evt_id')
            selected=np.flatnonzero(base)
            for i in selected:
                evt=int(d['evt_id'][i])
                if evt in seen:raise ValueError(f'duplicate run {run} evt {evt}')
                seen.add(evt)
                if raw.GetEntryWithIndex(evt)<=0 or int(raw.event_id)!=evt:raise ValueError('Raw ID mismatch')
                if pca.GetEntryWithIndex(evt)<=0:raise ValueError('PCA ID mismatch')
                pe=np.array([d[f'Pe{j}'][i] for j in range(3)])
                pg=np.array([d[f'Pg{j}'][i] for j in range(3)])
                if a.endpoint_method=='graph':
                    from graph_track_endpoints import raw_cloud
                    points=raw_cloud(raw,a.velocity,a.offset,a.gem)
                else:
                    points=cloud(raw,a.velocity,a.offset,a.gem)
                # Validate the raw cloud and existing 10 mm PCA before trying new endpoints.
                ref=local_direction(points,pe,10.)
                if ref is None or ref[1]!=int(pca.n_used) or not np.allclose(ref[0],ve[i],atol=1e-7,rtol=0):
                    raise ValueError(f'Baseline PCA mismatch: run {run} event {evt}')
                graph_info=None
                if a.endpoint_method=='graph':
                    from graph_track_endpoints import graph_endpoint_positions
                    positions,graph_info=graph_endpoint_positions(points,a.voxel_mm,a.graph_cap_mm)
                    cand=[]
                    if positions is not None:
                        for position in positions:
                            fit=local_direction(points,position,a.radius)
                            if fit is None:
                                graph_info['failure']='local_pca_failed';break
                            vfit,n,e,c=fit;cand.append((position,vfit,n,e,c))
                    if len(cand)!=2:cand=None
                else:
                    cand=endpoints(points,a.radius,a.cap_low,a.cap_high)
                r={'run':run,'evt':evt,'ke':d['Ke'][i],'eg':d['Eg'][i],'pg':pg,'old_pe':pe,'old_ve':ve[i],
                   'old_arm':old['ARM'][i],'old_spd':old['SPD'][i],'old_angle':old['angle'][i],
                   'old_dc':d['delta_cos_alpha'][i],'success':cand is not None,'cloud_n':len(points)}
                if graph_info is not None:
                    r.update(graph_nodes=graph_info['component_nodes'],graph_components=graph_info['components'],
                             graph_point_fraction=graph_info['component_point_fraction'],graph_length=graph_info['path_length_mm'],
                             failure=graph_info['failure'] or '')
                if cand is not None:
                    scores=np.array([alpha_score(r['ke'],r['eg'],pg,c[0],c[1]) for c in cand])
                    nearest=int(np.argmin([np.linalg.norm(c[0]-pe) for c in cand]));chosen=int(np.argmin(scores))
                    r.update(candidate_pe=np.array([c[0] for c in cand]),candidate_ve=np.array([c[1] for c in cand]),
                             scores=scores,nearest=nearest,chosen=chosen,
                             candidate_n=np.array([c[2] for c in cand]))
                    if len(examples)<4:
                        example=dict(r)
                        if graph_info is not None:example['_graph_path']=graph_info['path_xyz']
                        examples.append((example,points.copy(),cand))
                records.append(r)
                if len(records)%250==0:print(f'{len(records)} baseline events processed; current run={run}, event={evt}',flush=True)
            f.Close()
            print(f'Finished {path}: {len(selected)} pre-alpha baseline events',flush=True)
        rf.Close()
    success=np.array([r['success'] for r in records]);valid=[r for r in records if r['success']]
    if not valid:raise ValueError('No valid endpoint fits')
    arrays={key:np.array([r[key] for r in valid]) for key in valid[0]}
    ids=np.arange(len(valid));near=arrays['nearest'];chosen=arrays['chosen']
    variants=[('Existing Pe + local PCA',arrays['old_pe'],arrays['old_ve'],'0.35'),
              ('Endpoint nearest old Pe',arrays['candidate_pe'][ids,near],arrays['candidate_ve'][ids,near],'#2467df'),
              ('Endpoint by alpha consistency',arrays['candidate_pe'][ids,chosen],arrays['candidate_ve'][ids,chosen],'#c4512b')]
    evaluated={name:evaluate(arrays['ke'],arrays['eg'],arrays['pg'],pe,ve,np.array(a.source)) for name,pe,ve,c in variants}
    # Recomputed baseline angles must agree with stored reconstruction evaluation.
    baseline=evaluated[variants[0][0]]
    for key,oldkey in [('ARM','old_arm'),('SPD','old_spd'),('angle','old_angle')]:
        assert np.allclose(baseline[key],arrays[oldkey],rtol=0,atol=1e-6,equal_nan=True)
    common_alpha=np.logical_and.reduce([np.abs(d['dc'])<.5 for d in evaluated.values()])
    report={'arguments':{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},'input_join_audit':audit,
            'baseline_selection':'Existing PCA valid, fiducial+dE/dx, 630<=E0<=700 keV; before alpha',
            'baseline_events':len(records),'valid_two_endpoints':int(success.sum()),'failed_two_endpoints':int((~success).sum()),
            'method':'Global unweighted PCA; cap means at projection quantiles 1-5% / 95-99% by default; local PCA within radius; inward sign; min abs(delta cos alpha) chooses head without source',
            'validation':'Every selected raw cloud reproduces stored baseline n_used and Ve to 1e-7; common-event recomputed ARM/SPD/PSF to 1e-6 deg',
            'endpoint_method':a.endpoint_method,'background':'No subtraction; not truth-level resolution','stages':[],
            'head_changed_fraction':float(np.mean(chosen!=near))}
    if a.endpoint_method=='graph':
        from collections import Counter
        report['method']='26-neighbor occupied-voxel graph; largest component by voxel count; Euclidean centroid edge weights; approximate farthest-point diameter; geodesic endpoint-cap means; same raw-point local PCA and head choices as PCA endpoint trial'
        report['graph_diagnostics']={'failure_reasons':dict(Counter(r['failure'] for r in records if not r['success'])),
            'component_point_fraction_median':float(np.median(arrays['graph_point_fraction'])),
            'path_length_median_mm':float(np.median(arrays['graph_length'])),
            'component_nodes_median':float(np.median(arrays['graph_nodes']))}
    fig,axs=plt.subplots(3,4,figsize=(19,13))
    for row,stage in enumerate(['Fixed events, before alpha','Per-method alpha (different subsets)','Common alpha intersection (fixed events)']):
        st={'selection':stage,'methods':{}}
        for name,pe,ve,color in variants:
            d=evaluated[name]
            m=np.ones(len(valid),bool) if row==0 else (np.abs(d['dc'])<.5 if row==1 else common_alpha)
            stat=metrics(d,m);stat['Pe_shift_median_mm']=float(np.median(np.linalg.norm(pe[m]-arrays['old_pe'][m],axis=1))) if m.any() else None
            st['methods'][name]=stat
            for col,key,edges in [(0,'ARM',np.arange(-90,92,2)),(1,'SPD',np.arange(-180,181,10)),(3,'dc',np.linspace(-2,2,81))]:
                values=d[key][m];values=values[np.isfinite(values)]
                axs[row,col].stairs(np.histogram(values,edges)[0]/max(len(values),1)/np.diff(edges),edges,color=color,label=f'{name}: N={m.sum():,}')
            ordered=np.sort(d['angle'][m])
            axs[row,2].step(ordered,np.arange(1,len(ordered)+1)/max(len(ordered),1),where='post',color=color,
                             label=f'{name}: HPR={stat.get("HPR_deg",float("nan")):.1f} deg')
        for col,title in enumerate(['ARM','SPD','PSF containment','Delta cos alpha']):
            ax=axs[row,col];ax.set_title(f'{stage}\n{title}',fontsize=10);ax.grid(alpha=.3)
            ax.set_xlabel(['ARM [deg]','SPD [deg]','Angular distance [deg]','Delta cos alpha'][col])
            ax.set_ylabel('Cumulative fraction' if col==2 else 'Fraction / unit')
            if col==2:ax.set(xlim=(0,180),ylim=(0,1));ax.axhline(.5,color='0.6',ls=':')
            if col==3:
                for x in [-.5,.5]:ax.axvline(x,color='0.6',ls=':')
            ax.legend(fontsize=6,loc='upper right' if col!=2 else 'lower right')
        report['stages'].append(st)
    fig.suptitle(f'{a.endpoint_method.upper()} endpoint trial: SMILE-3 20261116 run03+06; E0 630-700 keV\n'
                 f'Same fiducial/dE/dx baseline; source used only for evaluation; local radius {a.radius:g} mm',fontsize=12)
    fig.tight_layout(rect=(0,0,1,.94));fig.savefig(a.out/'endpoint_comparison.png',dpi=110);plt.close(fig)
    # Store both candidates, the old and new observables, run and event IDs for review.
    for index,(name,pe,ve,color) in enumerate(variants):
        for key,v in evaluated[name].items():arrays[f'method{index}_{key}']=v
    np.savez_compressed(a.out/'endpoint_events.npz',**arrays)
    np.savez_compressed(a.out/'baseline_audit.npz',run=np.array([r['run'] for r in records]),evt=np.array([r['evt'] for r in records]),success=success)
    (a.out/'endpoint_summary.json').write_text(json.dumps(report,indent=2)+'\n')
    gallery(examples,a.out,a.radius)
    plot_fixed(a.out)
    print(json.dumps({k:v for k,v in report.items() if k!='input_join_audit'},indent=2),flush=True)


def gallery(examples,out,radius):
    fig,axs=plt.subplots(len(examples),3,figsize=(14,4*len(examples)),squeeze=False)
    for row,(r,points,cand) in enumerate(examples):
        for col,(j,k) in enumerate([(0,2),(1,2),(0,1)]):
            ax=axs[row,col];ax.scatter(points[:,j],points[:,k],s=2,color='0.7',alpha=.3,rasterized=True)
            if '_graph_path' in r:
                path=r['_graph_path'];ax.plot(path[:,j],path[:,k],color='#009b79',lw=1,label='Graph shortest path')
            ax.scatter(*r['old_pe'][[j,k]],marker='*',s=100,color='0.2',label='Old Pe')
            ax.annotate('',xy=(r['old_pe']+10*r['old_ve'])[[j,k]],xytext=r['old_pe'][[j,k]],arrowprops={'arrowstyle':'->','color':'0.2'})
            for c,(pe,ve,n,e,center) in enumerate(cand):
                color=['#2467df','#c4512b'][c]
                ax.scatter(*pe[[j,k]],s=45,color=color,label=f'Candidate {c}: |dc|={r["scores"][c]:.2f}')
                ax.annotate('',xy=(pe+10*ve)[[j,k]],xytext=pe[[j,k]],arrowprops={'arrowstyle':'->','color':color,'lw':2})
                if c==r['chosen']:ax.add_patch(Circle(pe[[j,k]],radius,fill=False,color=color,ls=':'))
            ax.set(xlabel='XYZ'[j]+' [mm]',ylabel='XYZ'[k]+' [mm]');ax.set_aspect('equal',adjustable='datalim');ax.grid(alpha=.2)
            if k==2:ax.invert_yaxis()
            if col==0:ax.set_title(f'run index {r["run"]}, evt {r["evt"]}; Ke={r["ke"]:.1f} keV\nalpha choice={r["chosen"]}, nearest old={r["nearest"]}',fontsize=10)
            if row==0 and col==2:ax.legend(fontsize=7)
    fig.suptitle('First four valid two-endpoint events (before alpha cut)\nDots: endpoint candidates; arrows: inward local PCA; green: graph path when applicable')
    fig.tight_layout(rect=(0,0,1,.94));fig.savefig(out/'endpoint_examples.png',dpi=110);plt.close(fig)


def plot_fixed(out):
    """Redraw the same-event comparison directly from the saved event cache."""
    out=Path(out)
    with np.load(out/'endpoint_events.npz') as data:
        fig,axs=plt.subplots(1,3,figsize=(16,5.5))
        methods=[('Existing Pe + local PCA','0.35'),('Endpoint nearest old Pe','#2467df'),
                 ('Endpoint by alpha consistency','#c4512b')]
        for method,(label,color) in enumerate(methods):
            for col,key,edges in [(0,'ARM',np.arange(-90,92,2)),(1,'SPD',np.arange(-180,181,10))]:
                values=data[f'method{method}_{key}'];values=values[np.isfinite(values)]
                axs[col].stairs(np.histogram(values,edges)[0]/len(values)/np.diff(edges),edges,color=color,label=label)
            values=np.sort(data[f'method{method}_angle'])
            axs[2].step(values,np.arange(1,len(values)+1)/len(values),where='post',color=color,
                        label=f'{label}: HPR={np.median(values):.1f} deg')
        for col,ax in enumerate(axs):
            ax.set(title=['ARM','SPD','PSF containment'][col],xlabel=['ARM [deg]','SPD [deg]','Angular distance [deg]'][col],
                   ylabel='Cumulative event fraction' if col==2 else 'Fraction / deg')
            if col<2:
                peak=max(float(p.get_data().values.max()) for p in ax.patches)
                ax.set_ylim(0,1.3*peak)
            else:
                ax.set(xlim=(0,180),ylim=(0,1));ax.axhline(.5,color='0.6',ls=':')
            ax.legend(fontsize=7,loc='upper center',bbox_to_anchor=(.5,-.2));ax.grid(alpha=.3)
        kind=json.loads((out/'endpoint_summary.json').read_text()).get('endpoint_method','pca')
        fig.suptitle(f'{kind.upper()} endpoint trial: same {len(data["ke"]):,} events before alpha selection\n'
                     'Fiducial + dE/dx, E0 630-700 keV; no ToT correction; background included')
        fig.tight_layout(rect=(0,0,1,.88));fig.savefig(out/'endpoint_fixed_comparison.png',dpi=130);plt.close(fig)


if __name__=='__main__':main()
