#!/usr/bin/env python3
"""Measured (kinematic) vs expected (geometric) Compton scattering angle, per cut stage of ETCC_CutComparison.

    /usr/bin/python3 scripts/analysis/arm_angle_map.py "<glob>" [...] --src X Y Z --out <dir> [--emin 630 --emax 700]

- phi_geo: angle between unit(Pe - source) and unit(Pg - Pe), i.e. the scattering angle if the photon came from the
  source. phi_kin: arccos(cos_phi) of Reconstruct (from Eg and Ke). ARM = phi_geo - phi_kin (as compare_etcc_cuts).
- Events of the source scatter along the diagonal phi_kin = phi_geo; the 1D ARM histogram is this map projected
  across the diagonal.
- Row 1: phi_kin vs phi_geo. Row 2: ARM vs phi_kin with the median and quartiles per 10 deg of phi_kin (slicing in
  the measured angle; slicing in phi_geo selects events by ARM itself).
- Cuts and E0 window as ETCC_CutComparison (compare_etcc_cuts.read_events, masks), |cos phi| <= 1.
- Output: arm_angle_map.png, arm_angle_map.json.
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
from matplotlib.colors import LogNorm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_etcc_cuts import read_events, masks  # noqa: E402

ROOT.gROOT.SetBatch(True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+')
    ap.add_argument('--src', nargs=3, type=float, required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--label', default='')
    ap.add_argument('--emin', type=float, default=630.)
    ap.add_argument('--emax', type=float, default=700.)
    ap.add_argument('--alpha', type=float, default=0.5)
    ap.add_argument('--margin', type=float, default=5.)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    files = sorted(sum((glob.glob(p) for p in args.files), []))
    d, _ = read_events(files)
    pe = np.column_stack([d[f'Pe{j}'] for j in range(3)]); pg = np.column_stack([d[f'Pg{j}'] for j in range(3)])
    inc = pe - np.array(args.src); inc /= np.linalg.norm(inc, axis=1)[:, None]
    g = pg - pe; g /= np.linalg.norm(g, axis=1)[:, None]
    geo = np.degrees(np.arccos(np.clip(np.sum(inc * g, 1), -1, 1)))
    kin = np.degrees(np.arccos(np.clip(d['cos_phi'], -1, 1)))
    arm = geo - kin
    win = (d['E0'] >= args.emin) & (d['E0'] <= args.emax) & (np.abs(d['cos_phi']) <= 1)
    stages = [(n, m & win) for n, m in masks(d, 1.0, args.margin, args.alpha)]
    b = np.arange(0, 182, 3); ab = np.arange(-90, 92, 3)
    fig, axs = plt.subplots(2, len(stages), figsize=(6 * len(stages), 12))
    res = {'label': args.label, 'E0_window_keV': [args.emin, args.emax], 'stages': []}
    for j, (lab, m) in enumerate(stages):
        ax = axs[0, j]
        H, _, _ = np.histogram2d(geo[m], kin[m], bins=[b, b])
        im = ax.pcolormesh(b, b, np.where(H > 0, H, np.nan).T, cmap='turbo', norm=LogNorm(vmin=1, vmax=np.percentile(H[H > 0], 99.5)))
        plt.colorbar(im, ax=ax, label='events / (3 deg)$^2$')
        ax.plot([0, 180], [0, 180], 'w--', lw=1.2, label='phi_kin = phi_geo (ARM = 0)')
        for s in (-20, 20): ax.plot([0, 180], [-s, 180 - s], 'w:', lw=.8)
        ax.set(xlabel='phi_geo [deg] (source, Pe, Pg)', ylabel='phi_kin [deg] (Eg, Ke)', xlim=(0, 180), ylim=(0, 180),
               title=f'{lab}\nN={m.sum():,} (dotted: ARM = +-20 deg)')
        ax.set_facecolor('#202020'); ax.set_aspect('equal'); ax.legend(fontsize=8, loc='upper left')
        ax = axs[1, j]
        H, _, _ = np.histogram2d(kin[m], arm[m], bins=[b, ab])
        im = ax.pcolormesh(b, ab, np.where(H > 0, H, np.nan).T, cmap='turbo', norm=LogNorm(vmin=1, vmax=np.percentile(H[H > 0], 99.5)))
        plt.colorbar(im, ax=ax, label='events / (3 deg)$^2$')
        prof = []
        for lo in range(0, 180, 10):
            w = m & (kin >= lo) & (kin < lo + 10)
            if w.sum() >= 50:
                q = np.percentile(arm[w], [25, 50, 75]); prof.append(dict(phi_kin_lo=lo, N=int(w.sum()), q25=q[0], median=q[1], q75=q[2],
                                                                         within_10=float(np.mean(np.abs(arm[w]) < 10))))
        c = [p['phi_kin_lo'] + 5 for p in prof]
        ax.plot(c, [p['median'] for p in prof], 'w-o', ms=4, lw=1.5, label='median per 10 deg of phi_kin')
        ax.plot(c, [p['q25'] for p in prof], 'w:', lw=1); ax.plot(c, [p['q75'] for p in prof], 'w:', lw=1, label='quartiles')
        ax.axhline(0, color='w', ls='--', lw=1)
        ax.set(xlabel='phi_kin [deg]', ylabel='ARM = phi_geo - phi_kin [deg]', xlim=(0, 120), ylim=(-90, 90),
               title=f'ARM vs phi_kin; median ARM {np.median(arm[m]):.1f} deg')
        ax.set_facecolor('#202020'); ax.legend(fontsize=8, loc='lower right')
        res['stages'].append(dict(cut=lab, N=int(m.sum()), ARM_median=float(np.median(arm[m])), phi_geo_median=float(np.median(geo[m])),
                                  phi_kin_median=float(np.median(kin[m])), within_10=float(np.mean(np.abs(arm[m]) < 10)), per_phi_kin=prof))
        print(f'{lab:45s} N={m.sum():6d} ARM median {np.median(arm[m]):5.1f}  phi_geo {np.median(geo[m]):5.1f}  phi_kin {np.median(kin[m]):5.1f}')
    fig.suptitle(f'{args.label}: measured (kinematic) vs expected (geometric) scattering angle, E0 {args.emin:g}-{args.emax:g} keV', fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, .96)); fig.savefig(out / 'arm_angle_map.png', dpi=75)
    (out / 'arm_angle_map.json').write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
