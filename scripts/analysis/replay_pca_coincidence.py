"""Replay no-ToT PCA reconstruction with a chosen coincidence window into separate outputs."""
import argparse
import json
import os
import sys
from pathlib import Path

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'config'))
sys.path.insert(0,str(REPO/'scripts/calib'))
import ericanext_config as ec
from parallel_chain import run_parallel


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--window',type=float,default=4.,help='Maximum absolute anode/cathode clock difference [clock]')
    ap.add_argument('--data',type=Path,required=True,help='Directory containing etcc_raw_20261116_run03/06.root')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4,help='Concurrent reconstruction processes [count]')
    ap.add_argument('--chunk',type=int,default=50000,help='Raw rows per output part [events]')
    a=ap.parse_args()
    if a.window<0 or a.jobs<1 or a.chunk<1:ap.error('Nonnegative window and positive jobs/chunk required')
    a.out.mkdir(parents=True,exist_ok=True)
    cfg=ec.load('smile3_reconstruct')
    cfg['parameters']['TPC_TOT_Skewness']['tot_correction']=False
    cfg['parameters']['TPC_TOT_Skewness']['coincidence_window_clock']=a.window
    cfg['parameters']['Reconstruct']['electron_direction']='TPC_ElectronDirectionPCA'
    cfg['parameters']['Reconstruct']['source_position']=[-380.,-1090.,-1412.]
    config=a.out/f'config_window{a.window:g}.json'
    if config.exists():
        if json.loads(config.read_text())!=cfg:raise ValueError('Configuration changed; use another output directory')
    else:config.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')
    # The compiled modules use the local ANLNext build; run_chain.py adds local EricaPy.
    os.environ['PYTHONPATH']='/home/onoda/opt/anlnext-g4/lib/python:'+os.environ.get('PYTHONPATH','')
    pairs=[]
    for run in ['03','06']:
        raw=a.data/f'etcc_raw_20261116_run{run}.root'
        if not raw.is_file():raise FileNotFoundError(raw)
        folder=a.out/f'etcc_recon_20261116_run{run}';folder.mkdir(parents=True,exist_ok=True)
        pairs.append((raw,folder/f'etcc_recon_20261116_run{run}.root'))
    parts=run_parallel(pairs,str(config),[],chunk_events=a.chunk,max_jobs=a.jobs,python=sys.executable)
    manifest={'arguments':{k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},
              'config':str(config),'input_files':[str(p[0]) for p in pairs],
              'outputs':[[str(p) for p in group] for group in parts]}
    (a.out/'replay_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Completed runs with output parts:',[len(x) for x in parts],flush=True)

if __name__=='__main__':main()
