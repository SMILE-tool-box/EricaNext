#!/usr/bin/env python3
"""Source-centred Lambert equal-area maps of the reconstructed direction (2D PSF).

    /usr/bin/python3 scripts/analysis/source_centred_map.py --out <dir> \\
        --input "<label>" X Y Z "<glob>" [--input ...] [--emin 630 --emax 700]

- For each event: t = unit(source - Pe) (true direction of the source seen from the scattering point) and
  s = -Vi (reconstructed direction of the source). The map rotates every event so that t is at the centre:
  radius r = 2 sin(delta/2) [deg-equivalent, x 180/pi], delta = angle(s, t) = the PSF angle; azimuth around t.
  Perfect reconstruction puts every event at the centre; the radial distribution is the 1D PSF.
  Equal area: counts per bin are proportional to counts per solid angle. Whole sphere (r <= 114.6) is kept;
  the plot shows delta <= --rmax-deg.
- Two references for the azimuth:
  * scattering plane: +x = in the true scattering plane (plane of -t and g = unit(Pg - Pe)), towards g, i.e. the
    direction in which the reconstructed scattering angle is larger than the true one (the ARM direction);
    y = perpendicular to the scattering plane (the SPD direction).
  * zenith: +y = towards the zenith (-Z), x = horizontal (x = y cross t ... right-handed with t towards the viewer).
    Undefined when t is within 2.5 deg of the vertical; those events are dropped in this panel.
- Control: the same events with Vi rotated about g by a random angle (scattering angle kept, scattering plane lost).
  -Vi always lies on the Compton cone around -g, which passes through the true direction; with a random azimuth
  on the cone the events spread along this circle (in the scattering-plane map: a band towards -x from the centre;
  in the zenith map: towards the zenith, because g mostly points down to the bottom HA). The difference between
  the data and the control is the information from the electron direction.
- Cuts and E0 window as ETCC_CutComparison (compare_etcc_cuts.read_events, masks), |cos phi| <= 1.
- Output: source_centred_map.png (both stages), source_centred_map_control.png (last stage, data vs control),
  source_centred_map.json (fractions within 10/20/30 deg, medians of the x and y
  components of events within 40 deg).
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
from matplotlib.patches import Circle

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_etcc_cuts import read_events, masks  # noqa: E402

ROOT.gROOT.SetBatch(True)
DEG = 180 / np.pi


def unit(v):
    return v / np.linalg.norm(v, axis=1)[:, None]


def lam(delta_deg):
    return 2 * np.sin(np.radians(delta_deg) / 2) * DEG


def coords(s, t, e1):
    """Lambert (x, y) of s around t with azimuth reference e1 (unit, perpendicular to t)"""
    e2 = np.cross(t, e1)
    delta = np.degrees(np.arccos(np.clip(np.sum(s * t, 1), -1, 1)))
    psi = np.arctan2(np.sum(s * e2, 1), np.sum(s * e1, 1))
    r = lam(delta)
    return r * np.cos(psi), r * np.sin(psi), delta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--input', nargs=5, action='append', metavar=('LABEL', 'X', 'Y', 'Z', 'GLOB'), required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--emin', type=float, default=630.)
    ap.add_argument('--emax', type=float, default=700.)
    ap.add_argument('--alpha', type=float, default=0.5)
    ap.add_argument('--margin', type=float, default=5.)
    ap.add_argument('--rmax-deg', type=float, default=90., help='largest PSF angle drawn [deg]')
    ap.add_argument('--bins', type=int, default=40, help='bins per axis over +-lambert(rmax)')
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    half = lam(args.rmax_deg)
    edges = np.linspace(-half, half, args.bins + 1)
    rows, summary = [], {'E0_window_keV': [args.emin, args.emax], 'inputs': []}
    for label, x, y, z, pattern in args.input:
        src = np.array([float(x), float(y), float(z)])
        files = sorted(glob.glob(pattern))
        if not files:
            raise SystemExit(f'no files: {pattern}')
        d, _ = read_events(files)
        win = (d['E0'] >= args.emin) & (d['E0'] <= args.emax) & (np.abs(d['cos_phi']) <= 1)
        st = masks(d, 1.0, args.margin, args.alpha)
        pe = np.column_stack([d[f'Pe{j}'] for j in range(3)]); pg = np.column_stack([d[f'Pg{j}'] for j in range(3)])
        vi = np.column_stack([d[f'Vi{j}'] for j in range(3)])
        for name, m in (st[3], st[4]):
            m = m & win
            t = unit(src - pe[m]); s = unit(-vi[m]); g = unit(pg[m] - pe[m])
            # scattering plane reference: component of g perpendicular to t
            gp = g - np.sum(g * t, 1)[:, None] * t
            okp = np.linalg.norm(gp, axis=1) > 1e-6
            xp, yp, dp = coords(s[okp], t[okp], unit(gp[okp]))
            # zenith reference: +y towards -Z; e1 (x axis) = y cross t
            up = np.array([0, 0, -1.])
            upp = up - np.sum(t * up, 1)[:, None] * t
            okz = np.linalg.norm(upp, axis=1) > np.sin(np.radians(2.5))
            ey = unit(upp[okz]); ex = np.cross(ey, t[okz])
            xz, yz, dz = coords(s[okz], t[okz], ex)
            rng = np.random.default_rng(1)
            th = rng.uniform(0, 2 * np.pi, len(g))
            vr = vi[m] / np.linalg.norm(vi[m], axis=1)[:, None]
            vr = vr * np.cos(th)[:, None] + np.cross(g, vr) * np.sin(th)[:, None] + g * np.sum(g * vr, 1)[:, None] * (1 - np.cos(th))[:, None]
            sc = -vr
            xpc, ypc, dpc = coords(sc[okp], t[okp], unit(gp[okp]))
            xzc, yzc, dzc = coords(sc[okz], t[okz], ex)
            info = dict(input=label, cut=name, N=int(m.sum()), source_mm=src.tolist(),
                        within_10=float(np.mean(dp < 10)), within_20=float(np.mean(dp < 20)), within_30=float(np.mean(dp < 30)),
                        r50_deg=float(np.percentile(dp, 50)), r68_deg=float(np.percentile(dp, 68)),
                        control_within_20=float(np.mean(dpc < 20)), control_r50_deg=float(np.percentile(dpc, 50)))
            for tag, xx, yy, dd in (('plane', xp, yp, dp), ('zenith', xz, yz, dz), ('plane_control', xpc, ypc, dpc), ('zenith_control', xzc, yzc, dzc)):
                c = dd < 40
                info[f'{tag}_N'] = int(len(dd))
                info[f'{tag}_median_x_within40'] = float(np.median(xx[c])) if c.any() else None
                info[f'{tag}_median_y_within40'] = float(np.median(yy[c])) if c.any() else None
                info[f'{tag}_frac_x_pos_within40'] = float(np.mean(xx[c] > 0)) if c.any() else None
                info[f'{tag}_frac_y_pos_within40'] = float(np.mean(yy[c] > 0)) if c.any() else None
            summary['inputs'].append(info)
            rows.append((label, name, info, (xp, yp), (xz, yz), (xpc, ypc), (xzc, yzc)))
            print(f"{label:40s} {name:44s} N={info['N']:6d} <20 {info['within_20']*100:5.1f}%  r50 {info['r50_deg']:5.1f}  "
                  f"plane: x>0 {info['plane_frac_x_pos_within40']*100:4.1f}% y>0 {info['plane_frac_y_pos_within40']*100:4.1f}%  "
                  f"zenith: x>0 {info['zenith_frac_x_pos_within40']*100:4.1f}% y>0 {info['zenith_frac_y_pos_within40']*100:4.1f}%  "
                  f"control <20 {info['control_within_20']*100:5.1f}% r50 {info['control_r50_deg']:5.1f}  "
                  f"control plane x>0 {info['plane_control_frac_x_pos_within40']*100:4.1f}% zenith y>0 {info['zenith_control_frac_y_pos_within40']*100:4.1f}%", flush=True)
    (out / 'source_centred_map.json').write_text(json.dumps(summary, indent=1))
    def panel(ax, xx, yy, ref, title):
        H, _, _ = np.histogram2d(xx, yy, bins=[edges, edges])
        im = ax.imshow(H.T, origin='lower', extent=(-half, half, -half, half), cmap='turbo', vmin=0)
        plt.colorbar(im, ax=ax, shrink=.8, label='events / bin (equal solid angle)')
        for dd in (10, 20, 30, 60, 90):
            if dd <= args.rmax_deg:
                ax.add_patch(Circle((0, 0), lam(dd), fill=False, color='w', lw=.6, ls=':'))
                ax.text(lam(dd) * .71, lam(dd) * .71, f'{dd}', color='w', fontsize=7)
        ax.axhline(0, color='w', lw=.4); ax.axvline(0, color='w', lw=.4)
        if ref == 'scattering plane':
            ax.set(xlabel='in the scattering plane, + = towards g [deg-eq.]', ylabel='perpendicular to the scattering plane [deg-eq.]')
        else:
            ax.set(xlabel='horizontal [deg-eq.]', ylabel='+ = towards the zenith [deg-eq.]')
        ax.set_title(title, fontsize=9)

    labels = list(dict.fromkeys(r[0] for r in rows)); stages = list(dict.fromkeys(r[1] for r in rows))
    fig, axs = plt.subplots(len(labels), 2 * len(stages), figsize=(6.2 * 2 * len(stages), 5.6 * len(labels)), squeeze=False)
    for (label, name, info, P, Z, Pc, Zc) in rows:
        i = labels.index(label); j0 = 2 * stages.index(name)
        for k, ((xx, yy), ref) in enumerate(((P, 'scattering plane'), (Z, 'zenith'))):
            panel(axs[i, j0 + k], xx, yy, ref, f"{label}\n{name}; reference: {ref}\nN={len(xx):,}, within 20 deg {info['within_20']*100:.1f}%, r50 {info['r50_deg']:.1f} deg")
    fig.suptitle(f'Source-centred Lambert equal-area maps of -Vi (centre = true source direction seen from Pe); E0 {args.emin:g}-{args.emax:g} keV; '
                 f'circles: angle to the source [deg]', fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .97)); fig.savefig(out / 'source_centred_map.png', dpi=80)
    last = stages[-1]
    fig, axs = plt.subplots(len(labels), 4, figsize=(25, 5.6 * len(labels)), squeeze=False)
    for (label, name, info, P, Z, Pc, Zc) in rows:
        if name != last:
            continue
        i = labels.index(label)
        panel(axs[i, 0], *P, 'scattering plane', f"{label}\ndata; reference: scattering plane\nwithin 20 deg {info['within_20']*100:.1f}%, r50 {info['r50_deg']:.1f} deg")
        panel(axs[i, 1], *Pc, 'scattering plane', f"{label}\ncontrol (Vi rotated about g at random); scattering plane\nwithin 20 deg {info['control_within_20']*100:.1f}%, r50 {info['control_r50_deg']:.1f} deg")
        panel(axs[i, 2], *Z, 'zenith', f"{label}\ndata; reference: zenith")
        panel(axs[i, 3], *Zc, 'zenith', f"{label}\ncontrol (Vi rotated about g at random); zenith")
    fig.suptitle(f'{last}: data vs control (same events, scattering angle kept, scattering plane random); E0 {args.emin:g}-{args.emax:g} keV', fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .97)); fig.savefig(out / 'source_centred_map_control.png', dpi=80)
    print(out / 'source_centred_map.png', out / 'source_centred_map_control.png')


if __name__ == '__main__':
    main()
