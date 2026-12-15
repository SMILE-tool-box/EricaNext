#!/usr/bin/env python3
"""Thickness of straight muon tracks in z and across, ToT-corrected points vs uncorrected (one point per hit).

    /usr/bin/python3 scripts/analysis/muon_track_thickness.py --corrected <recon_cloud.root> \\
        --uncorrected "<recon_cloud_notot0*.root>" --out <dir>

- Both inputs: smile3_reconstruct of the same raw rows with TPC_TOT_Skewness.flag_save_cloud=true; the uncorrected one
  with TPC_TOT_Skewness.tot_correction=false and coincidence_window_clock=0.0. Events are matched by evt_id.
- Muons are selected on the corrected points as plot_muon_tracks.find_straight_tracks (extent >= --min-extent mm,
  rms <= --max-rms mm), then: |a_z| <= --max-az (the z residual needs a non-vertical line) and at least
  --min-occupancy of the 5 mm bins along the line have points (drops two clusters joined by a line).
- Line: PCA of each cloud. Residual perpendicular to the line split into the vertical part, converted back to a pure
  z displacement (/ sqrt(1 - a_z^2)), and the horizontal part. Width = half of the 16-84 % range.
- PCA in 10 mm spheres around up to 20 random points of each track: angle to the long-track axis and |v_z| vs |a_z|.
- Model: segment of length L (variance L^2/12 along it) plus the measured thicknesses -> polar angle given by PCA.
- Output: muon_thickness.json, muon_thickness.png, muon_tracks_compare.png (--n-show tracks).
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
import plot_muon_tracks as pm  # noqa: E402

ROOT.gROOT.SetBatch(True)


def clouds(files, evts):
    out = {}
    for path in files:
        f = ROOT.TFile.Open(path)
        for t in f.Get('TOT_Skewness/tot_skewness'):
            e = int(t.evt_id)
            if e in evts and len(t.cloud_x):
                out[e] = np.unique(np.column_stack([np.array(t.cloud_x), np.array(t.cloud_y), np.array(t.cloud_z)]), axis=0)
        f.Close()
    return out


def line(p):
    m = p.mean(0)
    w, v = np.linalg.eigh(np.cov((p - m).T))
    a = v[:, -1]
    return m, a * (np.sign(a[2]) if abs(a[2]) > 1e-9 else 1.)


def split(p, m, a):
    c = p - m
    s = c @ a
    r = c - np.outer(s, a)
    ez = np.array([0, 0, 1.]) - a[2] * a
    ez /= np.linalg.norm(ez)
    eh = np.cross(a, ez)
    return s, (r @ ez) / np.sqrt(1 - a[2] ** 2), r @ eh


def width(x):
    q = np.percentile(x, [16, 84])
    return float((q[1] - q[0]) / 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--corrected', required=True)
    ap.add_argument('--uncorrected', required=True, help='file or quoted glob')
    ap.add_argument('--out', required=True)
    ap.add_argument('--min-extent', type=float, default=200.)
    ap.add_argument('--max-rms', type=float, default=3.)
    ap.add_argument('--max-az', type=float, default=0.8)
    ap.add_argument('--min-occupancy', type=float, default=0.5)
    ap.add_argument('--n-show', type=int, default=4)
    ap.add_argument('--seed', type=int, default=1)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    fc = ROOT.TFile.Open(args.corrected)
    mus = {m['evt']: m for m in pm.find_straight_tracks(fc, min_extent=args.min_extent, max_rms=args.max_rms)}
    unc = clouds(sorted(glob.glob(args.uncorrected)), mus)
    counts = dict(straight_long=len(mus), in_uncorrected=len(unc), steep=0, joined_clusters=0)
    rows, dz_all, dh_all, z_all, sph = [], {'cor': [], 'unc': []}, {'cor': [], 'unc': []}, {'cor': [], 'unc': []}, {'cor': [], 'unc': []}
    for e, m0 in mus.items():
        if e not in unc:
            continue
        pc = np.unique(m0['points'], axis=0); pu = unc[e]
        mc, ac = line(pc); mu, au = line(pu)
        if abs(ac[2]) > args.max_az:
            counts['steep'] += 1; continue
        sc = (pc - mc) @ ac
        lo, hi = np.percentile(sc, [1, 99])
        occ = float(np.mean(np.histogram(sc, np.arange(lo, hi + 5, 5))[0] > 0))
        if occ < args.min_occupancy:
            counts['joined_clusters'] += 1; continue
        row = dict(evt=e, a=ac.tolist(), occupancy=occ, n_cor=len(pc), n_unc=len(pu),
                   axis_diff_deg=float(np.degrees(np.arccos(min(1., abs(ac @ au))))))
        for tag, p, (m, a) in (('cor', pc, (mc, ac)), ('unc', pu, (mu, au))):
            s, dz, dh = split(p, m, a)
            L = np.percentile(s, 99) - np.percentile(s, 1)
            row[tag] = dict(dz_width_mm=width(dz), dh_width_mm=width(dh), points_per_mm=float(len(p) / L))
            dz_all[tag].append(dz); dh_all[tag].append(dh); z_all[tag].append(p[:, 2])
            for k in rng.choice(len(p), size=min(20, len(p)), replace=False):
                q = p[np.linalg.norm(p - p[k], axis=1) < 10.]
                if len(q) < 3:
                    continue
                w, v = np.linalg.eigh(np.cov((q - q.mean(0)).T)); b = v[:, -1]
                sph[tag].append((np.degrees(np.arccos(min(1., abs(b @ ac)))), abs(b[2]), abs(ac[2])))
        rows.append(row)
    if not rows:
        raise SystemExit('no muon track passed')
    summ = {'counts': dict(counts, used=len(rows)), 'selection': vars(args)}
    for tag in ('cor', 'unc'):
        dz = np.concatenate(dz_all[tag]); z = np.concatenate(z_all[tag]); S = np.array(sph[tag])
        summ[tag] = dict(dz_width_median_mm=float(np.median([r[tag]['dz_width_mm'] for r in rows])),
                         dh_width_median_mm=float(np.median([r[tag]['dh_width_mm'] for r in rows])),
                         points_per_mm_median=float(np.median([r[tag]['points_per_mm'] for r in rows])),
                         dz_width_pooled_mm=width(dz),
                         dz_width_by_z_mm={f'{lo}-{lo + 60}': width(dz[(z >= lo) & (z < lo + 60)])
                                           for lo in range(0, 300, 60) if ((z >= lo) & (z < lo + 60)).sum() > 100},
                         sphere_angle_median_deg=float(np.median(S[:, 0])), sphere_more_vertical=float(np.mean(S[:, 1] > S[:, 2])),
                         sphere_dvz_median=float(np.median(S[:, 1] - S[:, 2])), n_spheres=len(S))
    summ['axis_diff_deg_median'] = float(np.median([r['axis_diff_deg'] for r in rows]))
    summ['tracks'] = rows
    (out / 'muon_thickness.json').write_text(json.dumps(summ, indent=1))

    fig, ax = plt.subplots(1, 3, figsize=(18, 5))
    b = np.arange(-8, 8.01, .25)
    for tag, c, lab in (('cor', 'C0', 'ToT corrected'), ('unc', 'C3', 'uncorrected, w = 0')):
        x = np.concatenate(dz_all[tag])
        ax[0].hist(x, b, density=True, histtype='step', color=c, lw=2, label=f'{lab}: z {width(x):.2f} mm, horizontal {width(np.concatenate(dh_all[tag])):.2f} mm')
        S = np.array(sph[tag])
        ax[1].hist(S[:, 1] - S[:, 2], np.linspace(-1, 1, 41), histtype='step', color=c, lw=2,
                   label=f'{lab}: median {np.median(S[:, 1] - S[:, 2]):+.2f}, more vertical {np.mean(S[:, 1] > S[:, 2]) * 100:.0f}%')
    ax[0].set(xlabel='z displacement from the line [mm]', ylabel='density',
              title=f'{len(rows)} muon tracks: z thickness (16-84 % half width)'); ax[0].legend(fontsize=8)
    ax[1].axvline(0, color='k', ls=':')
    ax[1].set(xlabel='|v_z| (PCA in 10 mm sphere) - |a_z| (whole line)', ylabel='spheres', title='PCA of 10 mm pieces'); ax[1].legend(fontsize=8)
    Ls = np.linspace(1, 25, 100)
    for th, ls in ((45, '-'), (60, '--'), (75, ':')):
        for tag, c in (('unc', 'C3'), ('cor', 'C0')):
            sz = np.median([r[tag]['dz_width_mm'] for r in rows]); sh = np.median([r[tag]['dh_width_mm'] for r in rows])
            t = np.radians(th); a = np.array([np.sin(t), 0, np.cos(t)]); y = []
            for L in Ls:
                w, v = np.linalg.eigh(L ** 2 / 12 * np.outer(a, a) + np.diag([sh ** 2, sh ** 2, sz ** 2]))
                y.append(np.degrees(np.arccos(abs(v[2, -1]))))
            ax[2].plot(Ls, y, c, ls=ls, label=f'true {th} deg, ' + ('uncorrected' if tag == 'unc' else 'corrected'))
    ax[2].set(xlabel='track length L [mm]', ylabel='polar angle from z given by PCA [deg]',
              title='Model: segment of length L + measured thickness'); ax[2].legend(fontsize=7, ncol=2); ax[2].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(out / 'muon_thickness.png', dpi=100)

    show = sorted(rows, key=lambda r: abs(r['a'][2]))
    show = [show[i] for i in np.unique(np.linspace(0, len(show) - 1, min(args.n_show, len(show))).astype(int))]
    fig, axs = plt.subplots(2 * len(show), 4, figsize=(20, 4.4 * 2 * len(show)))
    for k, r in enumerate(show):
        e = r['evt']; pc = np.unique(mus[e]['points'], axis=0); pu = unc[e]; m, a = line(pc)
        for j, (p, lab, c) in enumerate(((pc, 'ToT corrected', 'C0'), (pu, 'uncorrected (w = 0)', 'C3'))):
            row = axs[2 * k + j]
            for ax_, (i1, i2, n1, n2) in zip(row[:3], ((0, 1, 'X', 'Y'), (0, 2, 'X', 'Z'), (1, 2, 'Y', 'Z'))):
                ax_.scatter(p[:, i1], p[:, i2], s=4 if j == 0 else .3, c=c, alpha=.6, lw=0)
                t = np.array([-200, 200]); ax_.plot(m[i1] + t * a[i1], m[i2] + t * a[i2], 'k:', lw=.8)
                ax_.set(xlabel=f'{n1} [mm]', ylabel=f'{n2} [mm]', xlim=(p[:, i1].min() - 10, p[:, i1].max() + 10),
                        ylim=(p[:, i2].min() - 10, p[:, i2].max() + 10))
                if i2 == 2: ax_.invert_yaxis()
            row[0].set_title(f'evt {e}  {lab}  N={len(p):,}  |a_z|={abs(a[2]):.2f}', fontsize=10, loc='left')
            s, dz, dh = split(p, *line(pc))
            sel = np.abs(s) < 20
            row[3].scatter(s[sel], dz[sel], s=2 if j == 0 else .5, c=c, alpha=.6, lw=0, label='z displacement')
            row[3].scatter(s[sel], dh[sel] - 8, s=2 if j == 0 else .5, c='gray', alpha=.5, lw=0, label='horizontal displacement - 8 mm')
            row[3].axhline(0, color='k', lw=.5); row[3].axhline(-8, color='k', lw=.5)
            tg = 'cor' if j == 0 else 'unc'
            row[3].set(xlabel='along the line [mm] (middle 40 mm)', ylabel='displacement [mm]', ylim=(-14, 8),
                       title=f"z width {r[tg]['dz_width_mm']:.1f} mm, horizontal {r[tg]['dh_width_mm']:.1f} mm")
            row[3].legend(fontsize=7, markerscale=8, loc='lower right')
    fig.suptitle('Muon tracks: ToT corrected (blue) vs uncorrected w = 0 (red); Z down; dotted = line of the corrected points', fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .985)); fig.savefig(out / 'muon_tracks_compare.png', dpi=75)
    print(json.dumps({k: v for k, v in summ.items() if k != 'tracks'}, indent=1))


if __name__ == '__main__':
    main()
