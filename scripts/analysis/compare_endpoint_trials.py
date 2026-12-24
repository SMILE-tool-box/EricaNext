"""Compare cached endpoint trials on identical (run, event) pairs."""
import argparse
import json
from pathlib import Path
import numpy as np


def common_trial_metrics(first,second):
    with np.load(Path(first)/'endpoint_events.npz') as f, np.load(Path(second)/'endpoint_events.npz') as g:
        maps=[]
        for a in [f,g]:
            keys=list(zip(a['run'].tolist(),a['evt'].tolist()))
            if len(set(keys))!=len(keys):raise ValueError('Duplicate run/event key in cache')
            maps.append({key:i for i,key in enumerate(keys)})
        shared=sorted(set(maps[0])&set(maps[1]))
        if not shared:raise ValueError('No common events')
        ia=np.array([maps[0][k] for k in shared]);ib=np.array([maps[1][k] for k in shared])
        for key in ['ke','eg','old_angle','old_spd','old_arm']:
            if not np.allclose(f[key][ia],g[key][ib],rtol=0,atol=1e-6,equal_nan=True):raise ValueError('Baseline differs: '+key)
        methods={}
        for label,a,index,method in [('Existing Pe + PCA',g,ib,0),('PCA cap, nearest old Pe',f,ia,1),
                                    ('PCA cap, alpha choice',f,ia,2),('Graph, nearest old Pe',g,ib,1),
                                    ('Graph, alpha choice',g,ib,2)]:
            methods[label]={k:a[f'method{method}_{k}'][index] for k in ['ARM','SPD','angle','dc']}
        common_alpha=np.logical_and.reduce([np.abs(v['dc'])<.5 for v in methods.values()])
        report={'selection':'Intersection of valid PCA-projection and graph endpoint pairs, matched by run and event ID',
                'common_events':len(shared),'stages':[]}
        for name,mask in [('Before alpha, fixed events',np.ones(len(shared),bool)),('Common alpha across all five methods',common_alpha)]:
            stage={'selection':name,'methods':{}}
            for label,v in methods.items():
                angles=v['angle'][mask]
                stage['methods'][label]={'events':len(angles),'HPR_deg':float(np.median(angles)) if len(angles) else None,
                    'r68_deg':float(np.percentile(angles,68)) if len(angles) else None,
                    'ARM_median_deg':float(np.median(v['ARM'][mask])) if len(angles) else None,
                    'SPD_abs_median_deg':float(np.nanmedian(np.abs(v['SPD'][mask]))) if len(angles) else None}
            report['stages'].append(stage)
        return report


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pca_trial',type=Path)
    ap.add_argument('graph_trial',type=Path)
    a=ap.parse_args()
    report=common_trial_metrics(a.pca_trial,a.graph_trial)
    (a.graph_trial/'paired_trial_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
