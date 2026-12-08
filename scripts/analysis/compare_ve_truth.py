#!/usr/bin/env python3
"""Electron direction Ve against the true electron direction, for several reconstructions of the same runs.

    /usr/bin/python3 scripts/analysis/compare_ve_truth.py --out <dir> --src X Y Z \\
        --input "old (3D points)" "<glob>" --input "new (plane hits)" "<glob>" [--emin 630 --emax 700]

- True electron direction: momentum conservation with the measured energies and the known source,
  e_true = unit(E0 * unit(Pe - source) - Eg * unit(Pg - Pe)). Background events in the E0 window and errors of
  Pe, Pg and the TPC/HA frames are included, so even a perfect Ve would not agree for every event.
- Ve: Reconstruct/single_hit Ve (unit vector; the Ve of TOT_Skewness/tot_skewness is not normalised).
- Cuts and E0 window as ETCC_CutComparison (compare_etcc_cuts.read_events and masks): stages
  "Fiducial + dE/dx" and "... + |delta cos alpha| < 0.5", E0 in [emin, emax], |cos phi| <= 1.
- Per input and stage: sign agreement of Ve_x, Ve_y, Ve_z with e_true; the four (x, y) sign quadrants; angle of
  Ve to e_true; axis (sign ignored) within 30 deg and, among those, the fraction with the right sign;
  PSF (angle of Vi to unit(Pe - source)): within 20 deg, r50, r68; ARM median; |SPD| median.
- Output: <out>/ve_truth_summary.json and <out>/ve_truth.png (azimuth difference and 3D angle to e_true).
- Needs PyROOT, numpy, matplotlib: /usr/bin/python3.
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import ROOT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_etcc_cuts import read_events, masks, scatter_plane_deviation  # noqa: E402

ROOT.gROOT.SetBatch(True)


def unit(v):
    return v / np.linalg.norm(v, axis=1)[:, None]


def read_ve(files):
    """single_hit Ve in the same order as compare_etcc_cuts.read_events (same files, same order)"""
    out = []
    for path in files:
        d = ROOT.RDataFrame('Reconstruct/single_hit', path) \
            .Define('Ve0', 'Ve[0]').Define('Ve1', 'Ve[1]').Define('Ve2', 'Ve[2]').AsNumpy(['evt_id', 'Ve0', 'Ve1', 'Ve2'])
        out.append(d)
    return {k: np.concatenate([d[k] for d in out]) for k in out[0]}


def analyse(d, ve, m, src):
    pe = np.column_stack([d[f'Pe{j}'] for j in range(3)])[m]
    pg = np.column_stack([d[f'Pg{j}'] for j in range(3)])[m]
    vi = unit(np.column_stack([d[f'Vi{j}'] for j in range(3)])[m])
    v = unit(ve[m])
    inc = unit(pe - src); g = unit(pg - pe)
    e = unit(d['E0'][m][:, None] * inc - d['Eg'][m][:, None] * g)
    sx, sy, sz = (np.sign(v[:, j]) == np.sign(e[:, j]) for j in range(3))
    ang = np.degrees(np.arccos(np.clip(np.sum(v * e, 1), -1, 1)))
    axis = np.minimum(ang, 180 - ang)
    dphi = np.degrees(np.angle(np.exp(1j * (np.arctan2(v[:, 1], v[:, 0]) - np.arctan2(e[:, 1], e[:, 0])))))
    psf = np.degrees(np.arccos(np.clip(np.sum(vi * inc, 1), -1, 1)))
    geo = np.degrees(np.arccos(np.clip(np.sum(inc * g, 1), -1, 1)))
    arm = geo - np.degrees(np.arccos(np.clip(d['cos_phi'][m], -1, 1)))
    spd = scatter_plane_deviation(inc, vi, g)
    ok = axis < 30
    res = dict(N=int(m.sum()),
               Ve_z_abs_median=float(np.median(np.abs(v[:, 2]))), e_true_z_abs_median=float(np.median(np.abs(e[:, 2]))),
               sign_agree_x=float(sx.mean()), sign_agree_y=float(sy.mean()), sign_agree_z=float(sz.mean()),
               xy_both_right=float(np.mean(sx & sy)), xy_both_wrong=float(np.mean(~sx & ~sy)),
               xy_only_x_wrong=float(np.mean(~sx & sy)), xy_only_y_wrong=float(np.mean(sx & ~sy)),
               angle_to_true_median_deg=float(np.median(ang)), azimuth_within_45_deg=float(np.mean(np.abs(dphi) < 45)),
               axis_within_30_deg=float(ok.mean()), sign_right_given_axis_within_30=float(np.mean(ang[ok] < 90)) if ok.any() else None,
               psf_within_20_deg=float(np.mean(psf < 20)), psf_r50_deg=float(np.percentile(psf, 50)),
               psf_r68_deg=float(np.percentile(psf, 68)), ARM_median_deg=float(np.median(arm)),
               SPD_abs_median_deg=float(np.nanmedian(np.abs(spd))))
    return res, dphi, ang


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--input', nargs=2, action='append', metavar=('LABEL', 'GLOB'), required=True)
    ap.add_argument('--src', nargs=3, type=float, required=True, help='source position [mm]')
    ap.add_argument('--out', required=True)
    ap.add_argument('--label', default='')
    ap.add_argument('--emin', type=float, default=630.)
    ap.add_argument('--emax', type=float, default=700.)
    ap.add_argument('--alpha', type=float, default=0.5)
    ap.add_argument('--margin', type=float, default=5.)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    src = np.array(args.src)
    summary = {'label': args.label, 'src_mm': args.src, 'E0_window_keV': [args.emin, args.emax], 'inputs': {}}
    hists = {}
    for label, pattern in args.input:
        files = sorted(glob.glob(pattern))
        if not files:
            raise SystemExit(f'no files: {pattern}')
        d, _ = read_events(files)
        v = read_ve(files)
        if not np.array_equal(v['evt_id'], d['evt_id']):
            raise SystemExit(f'{label}: Ve rows do not follow read_events')
        ve = np.column_stack([v['Ve0'], v['Ve1'], v['Ve2']])
        win = (d['E0'] >= args.emin) & (d['E0'] <= args.emax) & (np.abs(d['cos_phi']) <= 1)
        st = masks(d, 1.0, args.margin, args.alpha)
        summary['inputs'][label] = {'files': len(files)}
        for name, m in (st[3], st[4]):
            res, dphi, ang = analyse(d, ve, m & win, src)
            summary['inputs'][label][name] = res
            hists[(label, name)] = (dphi, ang)
            print(f'{label:30s} {name:42s} N={res["N"]:6d} within20 {res["psf_within_20_deg"]*100:5.1f}%  '
                  f'r50 {res["psf_r50_deg"]:5.1f}  ARM {res["ARM_median_deg"]:5.1f}  |SPD| {res["SPD_abs_median_deg"]:5.1f}  '
                  f'sign|axis<30 {res["sign_right_given_axis_within_30"]*100:5.1f}%', flush=True)
    (out / 've_truth_summary.json').write_text(json.dumps(summary, indent=1))
    stages = list(dict.fromkeys(k[1] for k in hists))
    fig, axs = plt.subplots(len(stages), 2, figsize=(13, 4.2 * len(stages)), squeeze=False)
    for i, name in enumerate(stages):
        for label, _ in args.input:
            dphi, ang = hists[(label, name)]
            axs[i, 0].hist(dphi, np.arange(-180, 181, 15), histtype='step', lw=2, density=True, label=f'{label} (N={len(dphi)})')
            axs[i, 1].hist(ang, np.arange(0, 181, 10), histtype='step', lw=2, density=True, label=label)
        axs[i, 0].axhline(1 / 360, color='k', ls=':', label='random')
        axs[i, 1].plot(np.arange(0, 181), np.sin(np.radians(np.arange(0, 181))) * np.pi / 360, 'k:', label='isotropic')
        axs[i, 0].set(xlabel='azimuth of Ve - azimuth of e_true [deg]', ylabel='density', title=name)
        axs[i, 1].set(xlabel='angle between Ve and e_true [deg]', ylabel='density', title=name)
        for a in axs[i]: a.legend(fontsize=8); a.grid(alpha=.3)
    fig.suptitle(f'{args.label}: Ve vs true electron direction (E0 {args.emin:g}-{args.emax:g} keV)')
    fig.tight_layout(); fig.savefig(out / 've_truth.png', dpi=100)
    print(out / 've_truth.png')


if __name__ == '__main__':
    main()
