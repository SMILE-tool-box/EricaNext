"""Controlled window-0/window-4 replay on an explicitly selected raw-event cohort."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import glob
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
import ROOT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from try_pca_endpoints import evaluate,metrics
REPO=Path(__file__).resolve().parents[2]


def compact_raw(source,destination,ids):
    ids=sorted(map(int,ids))
    if destination.exists():
        f=ROOT.TFile.Open(str(destination));t=f.Get('TPC_RawTreeWriter/raw')
        existing=ROOT.RDataFrame(t).AsNumpy(['event_id'])['event_id']
        assert np.array_equal(existing,ids);f.Close();return
    original=ROOT.TFile.Open(str(source))
    tpc=original.Get('TPC_RawTreeWriter/raw');psa=original.Get('PSA_RawTreeWriter/raw')
    tpc.BuildIndex('event_id')
    output=ROOT.TFile.Open(str(destination)+'.part','RECREATE')
    targets=[]
    for name,t in [('TPC_RawTreeWriter',tpc),('PSA_RawTreeWriter',psa)]:
        folder=output.mkdir(name);folder.cd();targets.append(t.CloneTree(0))
        original.Get(name+'/run_info').CloneTree(-1,'fast').Write()
    for evt in ids:
        if tpc.GetEntryWithIndex(evt)<=0:raise ValueError('TPC event missing')
        row=tpc.GetReadEntry()
        if psa.GetEntry(row)<=0 or int(psa.event_id)!=evt or int(psa.sevt_id)!=int(tpc.sevt_id):raise ValueError('TPC/PSA row mismatch')
        for t in targets:t.Fill()
    output.cd();ROOT.TObjString(json.dumps({'original':str(source),'selection':'Existing valid PCA, fiducial+dE/dx, E0 630-700 keV BEFORE alpha','events':len(ids)})).Write('selection_metadata_json')
    output.Write();output.Close();original.Close();Path(str(destination)+'.part').replace(destination)
    print('Selected raw saved:',destination,len(ids),'events',flush=True)


def read_result(path):
    f=ROOT.TFile.Open(str(path));t=f.Get('Reconstruct/single_hit');frame=ROOT.RDataFrame(t)
    names=['evt_id','Eg','Ke','E0','has_track']
    for v in ['Pe','Pg','Ve','Vi']:
        for j in range(3):
            name=f'{v}{j}';frame=frame.Define(name,f'{v}[{j}]');names.append(name)
    d=frame.AsNumpy(names)
    for v in ['Pe','Pg','Ve','Vi']:d[v]=np.column_stack([d.pop(f'{v}{j}') for j in range(3)])
    for tree,key in [('TOT_Skewness/tot_skewness','can'),('TOT_Skewness/tot_skewness','Len'),('ElectronDirectionPCA/pca','n_used')]:
        z=ROOT.RDataFrame(f.Get(tree)).AsNumpy(['evt_id',key]);idx={int(e):i for i,e in enumerate(z['evt_id'])}
        if len(idx)!=len(z['evt_id']):raise ValueError('Duplicate track IDs')
        d[key]=z[key][[idx[int(e)] for e in d['evt_id']]]
    order=np.argsort(d['evt_id']);f.Close()
    return {k:v[order] for k,v in d.items()}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--audit',type=Path,required=True,help='baseline_audit.npz of try_pca_endpoints.py: run and evt of every pre-alpha event (4957 with the 2026-11-22 reconstruction)')
    ap.add_argument('--data',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--config0',type=Path,required=True)
    ap.add_argument('--config4',type=Path,required=True)
    ap.add_argument('--original',default='/home/onoda/ericanext_out/20261116_notot0_pca',help='directory of the full window-0 reconstruction the audit came from (etcc_recon_20261116_run{03,06}/part*.root)')
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    c0=json.loads(a.config0.read_text());c4=json.loads(a.config4.read_text())
    assert c0['parameters']['TPC_TOT_Skewness']['coincidence_window_clock']==0.0
    assert c4['parameters']['TPC_TOT_Skewness']['coincidence_window_clock']==4.0
    c0['parameters']['TPC_TOT_Skewness']['coincidence_window_clock']=4.0
    assert c0==c4, 'Only the coincidence window may differ'
    assert not c4['parameters']['TPC_TOT_Skewness']['tot_correction']
    assert c4['parameters']['Reconstruct']['electron_direction']=='TPC_ElectronDirectionPCA'
    source=np.array([-380.,-1090.,-1412.]);jobs=[]
    with np.load(a.audit) as selected:
        assert len(selected['evt'])>0 and len(selected['evt'])==len(selected['run']), 'empty or inconsistent audit'
        print('Selected events:',len(selected['evt']),flush=True)
        for index,run in enumerate(['03','06']):
            ids=selected['evt'][selected['run']==index]
            raw=a.out/f'selected_raw_run{run}.root'
            compact_raw(a.data/f'etcc_raw_20261116_run{run}.root',raw,ids)
            for window,config in [(0,a.config0),(4,a.config4)]:
                output=a.out/f'run{run}_window{window}.root'
                cmd=[sys.executable,str(REPO/'run_script/run_chain.py'),str(config),'--root-input',str(raw),'-o',str(output)]
                jobs.append((cmd,output))
    env=os.environ.copy();env['PYTHONPATH']='/home/onoda/opt/anlnext-g4/lib/python:'+env.get('PYTHONPATH','')
    def replay(job):
        cmd,output=job
        if output.exists():return
        with output.with_suffix('.log').open('w') as log:subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        print('Reconstruction finished:',output.name,flush=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(replay,jobs))
    all_data={0:[],4:[]};checks=[]
    for run in ['03','06']:
        d0=read_result(a.out/f'run{run}_window0.root');d4=read_result(a.out/f'run{run}_window4.root')
        assert np.array_equal(d0['evt_id'],d4['evt_id'])
        for k in ['Ke','Eg','E0','Pg']:assert np.allclose(d0[k],d4[k],rtol=0,atol=1e-8),k
        # Validate the complete window-0 cohort against the earlier unfiltered reconstruction.
        original=[]
        for p in sorted(glob.glob(f'{a.original}/etcc_recon_20261116_run{run}/part*.root')):
            f=ROOT.TFile.Open(p);frame=ROOT.RDataFrame(f.Get('Reconstruct/single_hit'))
            for v in ['Pe','Ve']:
                for j in range(3):frame=frame.Define(f'{v}{j}',f'{v}[{j}]')
            original.append(frame.AsNumpy(['evt_id','Eg','Ke']+[f'{v}{j}' for v in ['Pe','Ve'] for j in range(3)]));f.Close()
        old={k:np.concatenate([p[k] for p in original]) for k in original[0]};index={int(e):i for i,e in enumerate(old['evt_id'])}
        ix=[index[int(e)] for e in d0['evt_id']]
        for k in ['Eg','Ke']:assert np.allclose(old[k][ix],d0[k],rtol=0,atol=1e-8)
        for v in ['Pe','Ve']:
            assert np.allclose(np.column_stack([old[f'{v}{j}'][ix] for j in range(3)]),d0[v],rtol=0,atol=1e-7)
        checks.append({'run':run,'window0_rows':len(ix),'window0_matches_original':True,'energy_and_Pg_unchanged':True})
        d0['run']=np.full(len(d0['evt_id']),int(run),dtype=np.int32)
        d4['run']=np.full(len(d4['evt_id']),int(run),dtype=np.int32)
        all_data[0].append(d0);all_data[4].append(d4)
    data={w:{k:np.concatenate([p[k] for p in pieces]) for k in pieces[0]} for w,pieces in all_data.items()}
    valid=(data[0]['has_track']==1)&(data[4]['has_track']==1)
    for w in [0,4]:
        for k in ['Pe','Pg','Ve']:
            valid &= np.all(np.isfinite(data[w][k])&(np.abs(data[w][k])<1e6),axis=1)
    d={w:evaluate(data[w]['Ke'][valid],data[w]['Eg'][valid],data[w]['Pg'][valid],data[w]['Pe'][valid],data[w]['Ve'][valid],source) for w in [0,4]}
    shared_alpha=(np.abs(d[0]['dc'])<.5)&(np.abs(d[4]['dc'])<.5)
    report={'selection':'Fixed cohort selected with window0: valid PCA + fiducial + dE/dx, E0 630-700 keV, BEFORE alpha',
            'scope':'Not an all-event window4 acceptance study; fiducial and dE/dx are not reapplied to the window4 cohort',
            'input_events':len(valid),'common_valid':int(valid.sum()),'checks':checks,'stages':[],
            'diagnostics':{str(w):{'cloud_points_median':float(np.median(data[w]['can'][valid])),
                                   'pca_used_points_median':float(np.median(data[w]['n_used'][valid])),
                                   'Len_median_mm':float(np.median(data[w]['Len'][valid]))} for w in [0,4]},
            'Pe_shift_median_mm':float(np.median(np.linalg.norm(data[4]['Pe'][valid]-data[0]['Pe'][valid],axis=1)))}
    fig,axs=plt.subplots(3,3,figsize=(16,13))
    for row,stage in enumerate(['Fixed cohort, before alpha','Per-window alpha (different subsets)','Common alpha intersection']):
        st={'selection':stage,'windows':{}}
        for w,color in [(0,'#2467df'),(4,'#c4512b')]:
            m=np.ones(int(valid.sum()),bool) if row==0 else (np.abs(d[w]['dc'])<.5 if row==1 else shared_alpha)
            stat=metrics(d[w],m);st['windows'][str(w)]=stat
            for col,key,edges in [(0,'ARM',np.arange(-90,92,2)),(1,'SPD',np.arange(-180,181,10))]:
                values=d[w][key][m];values=values[np.isfinite(values)]
                axs[row,col].stairs(np.histogram(values,edges)[0]/max(len(values),1)/np.diff(edges),edges,color=color,label=f'Window {w} clock: N={m.sum():,}')
            values=np.sort(d[w]['angle'][m]);axs[row,2].step(values,np.arange(1,len(values)+1)/max(len(values),1),where='post',color=color,label=f'Window {w}: HPR={stat.get("HPR_deg",float("nan")):.1f} deg')
        report['stages'].append(st)
        for col,ax in enumerate(axs[row]):
            ax.set(title=f'{stage}\n'+['ARM','SPD','PSF containment'][col],xlabel=['ARM [deg]','SPD [deg]','Angular distance [deg]'][col],ylabel='Cumulative fraction' if col==2 else 'Fraction / deg')
            if col<2:ax.set_ylim(0,1.3*max(float(p.get_data().values.max()) for p in ax.patches))
            else:ax.set(xlim=(0,180),ylim=(0,1));ax.axhline(.5,color='0.6',ls=':')
            ax.legend(fontsize=8);ax.grid(alpha=.3)
    fig.suptitle('No ToT correction + PCA: coincidence window 0 vs 4 clock\nFixed window-0 selected cohort; background included; not an acceptance comparison')
    fig.tight_layout(rect=(0,0,1,.94));fig.savefig(a.out/'window_comparison.png',dpi=120);plt.close(fig)
    np.savez_compressed(a.out/'window_events.npz',**{f'w{w}_{k}':v for w in [0,4] for k,v in data[w].items()})
    (a.out/'window_summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':main()
