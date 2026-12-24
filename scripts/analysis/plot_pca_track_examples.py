"""Display and validate local PCA fits reconstructed from raw strip-clock hits."""
import argparse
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


def cloud(t, velocity, offset, gem):
    groups={}
    for strip,clock in zip(t.hit_a_strip,t.hit_a_clock):
        if 0<=strip<1536 and 0<=clock<1024:
            groups.setdefault((int(strip)//384,int(clock)),[]).append(int(strip))
    points=[]
    for cs,clock in zip(t.hit_c_strip,t.hit_c_clock):
        if not (0<=cs<1536 and 0<=clock<1024):continue
        panel=int(cs)//384;c=int(cs)%384
        for aa in groups.get((panel,int(clock)),[]):
            a=aa%384
            xy=[(.4*(a+.5),.4*(c-383.5)),(.4*(-c+383.5),.4*(a+.5)),
                (.4*(-a-.5),.4*(-c+383.5)),(.4*(c-383.5),.4*(-a-.5))][panel]
            points.append([*xy,velocity*(clock-offset)+gem])
    return np.array(points,dtype=float).reshape(-1,3)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--recon',required=True)
    ap.add_argument('--raw',required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--velocity',type=float,required=True,help='mm/clock')
    ap.add_argument('--offset',type=float,required=True,help='clock')
    ap.add_argument('--gem',type=float,default=5,help='mm')
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    d,_=cec.read_events([a.recon])
    f=ROOT.TFile.Open(a.recon);sh=f.Get('Reconstruct/single_hit')
    df=ROOT.RDataFrame(sh)
    for j in range(3):df=df.Define(f'ee{j}',f'Ve[{j}]')
    x=df.AsNumpy(['ee0','ee1','ee2']);d['electron']=np.column_stack([x[f'ee{j}'] for j in range(3)])
    derived=comp.prepare(d,[-380,-1090,-1412],(5,317))
    m=derived['masks'][-1]&(derived['E0']>=630)&(derived['E0']<=700)
    chosen=np.flatnonzero(m)[:4]
    assert len(chosen)==4
    pca=f.Get('ElectronDirectionPCA/pca');pca.BuildIndex('evt_id')
    rf=ROOT.TFile.Open(a.raw);raw=rf.Get('TPC_RawTreeWriter/raw');raw.SetBranchStatus('*',0)
    for b in ['event_id','hit_a_strip','hit_a_clock','hit_c_strip','hit_c_clock']:raw.SetBranchStatus(b,1)
    raw.BuildIndex('event_id')
    fig,axs=plt.subplots(4,3,figsize=(14,17));records=[]
    for row,i in enumerate(chosen):
        evt=int(d['evt_id'][i]);assert raw.GetEntryWithIndex(evt)>0;assert pca.GetEntryWithIndex(evt)>0
        pe=np.array(list(pca.Pe));v=np.array(list(pca.Ve));points=cloud(raw,a.velocity,a.offset,a.gem)
        used=points[np.sum((points-pe)**2,axis=1)<=100]
        center=used.mean(axis=0);_,vec=np.linalg.eigh(np.cov(used,rowvar=False,bias=True));axis=vec[:,-1]
        if np.dot(axis,center-pe)<0:axis=-axis
        assert len(used)==pca.n_used,(evt,len(used),pca.n_used)
        assert np.allclose(axis,v,atol=1e-7,rtol=0),(evt,axis,v)
        assert np.allclose(v,np.array([x[f'ee{j}'][i] for j in range(3)]),atol=1e-7,rtol=0)
        records.append({'evt_id':evt,'cloud_points':len(points),'n_used':len(used),'Pe':pe.tolist(),'Ve':v.tolist(),'SPD_deg':float(derived['SPD'][i]),'linearity':float(pca.linearity)})
        for col,(j,k) in enumerate([(0,2),(1,2),(0,1)]):
            ax=axs[row,col]
            # All points are shown; marker transparency handles dense coincidence clouds.
            ax.scatter(points[:,j],points[:,k],s=2,color='0.65',alpha=.25,label='Full cloud',rasterized=True)
            ax.scatter(used[:,j],used[:,k],s=5,color='#ff8c00',alpha=.7,label='Used: radius <=10 mm',rasterized=True)
            ax.add_patch(Circle(pe[[j,k]],10,fill=False,ls=':',color='orange',label='10 mm sphere projection'))
            ends=center[None,:]+np.array([-12,12])[:,None]*axis
            ax.plot(ends[:,j],ends[:,k],color='#2467df',lw=1,label='PCA axis through centroid')
            ax.annotate('',xy=(pe+10*v)[[j,k]],xytext=pe[[j,k]],arrowprops={'arrowstyle':'->','color':'#2467df','lw':2})
            ax.scatter(*pe[[j,k]],marker='*',s=110,color='red',label='Pe')
            ax.scatter(*center[[j,k]],marker='x',s=45,color='black',label='Used-point centroid')
            ax.set(xlabel='XYZ'[j]+' [mm]',ylabel='XYZ'[k]+' [mm]');ax.set_aspect('equal',adjustable='datalim');ax.grid(alpha=.2)
            if k==2:ax.invert_yaxis()
            if col==0:ax.set_title(f'evt {evt}; Ke={d["Ke"][i]:.1f}, Eg={d["Eg"][i]:.1f} keV\nSPD={derived["SPD"][i]:.1f} deg; used {len(used)}/{len(points)}',fontsize=10)
            if row==0 and col==2:ax.legend(fontsize=7,loc='best')
    fig.suptitle('SMILE-3 20261116 run03: no ToT correction + local 3D PCA\nFirst 4 events passing fiducial + dE/dx + alpha, E0 630-700 keV; stored PCA directions reproduced',fontsize=13)
    fig.tight_layout(rect=(0,0,1,.95));fig.savefig(a.out/'pca_track_examples.png',dpi=110);plt.close(fig)
    (a.out/'pca_track_examples.json').write_text(json.dumps({'arguments':{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},'examples':records},indent=2)+'\n')
    print(json.dumps(records,indent=2))

if __name__=='__main__':main()
