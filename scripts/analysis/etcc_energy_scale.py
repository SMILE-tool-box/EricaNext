#!/usr/bin/env python3
"""Energy scale of ETCC events with a line source: HA temperature, Eg vs Ke, E0 peak per Ke slice and per HA board.

    /usr/bin/python3 scripts/analysis/etcc_energy_scale.py --out <dir> --line 661.7 \\
        --etcc run03 "<glob of the reconstructed ROOT of run03>" --etcc run06 "<glob>" \\
        --cal "<glob of the PSA trees the energy calibration was made from>" [--cal-cache <json>]

- Temperature: PSA_TreeWriter/psa temp_mean of ch 0 hits (30-60 degC), per board; median for the calibration runs
  (--cal, all files together) and for each ETCC run; time series of each ETCC run (time [s] of the run, parts
  concatenated). The calibration medians are slow to read (10^8 hits): --cal-cache stores / reuses them.
- Events: Reconstruct/single_hit with the cuts of ETCC_CutComparison (compare_etcc_cuts.read_events, masks).
  No Eg cut and no E0 window here.
- E0 peak: Gaussian + exponential fitted in 480-780 keV (likelihood). Per Ke slice of 20 keV (all cuts) and per
  HA board (fiducial + dE/dx, Ke < 100 keV, where E0 is dominated by Eg). Board of an event = board of the PSA hit
  with trig == evt_id, pixel >= 0 and energy closest to Eg (within the same file).
- Output: temperature.png, eg_vs_ke.png (log counts, and each Ke column normalised), e0_slices.png,
  board_peak_vs_dT.png, energy_scale.json.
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
from matplotlib.colors import LogNorm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_etcc_cuts import read_events, masks  # noqa: E402

ROOT.gROOT.SetBatch(True)
ROOT.TH1.AddDirectory(False)


def board_temp_median(files):
    d = ROOT.RDataFrame('PSA_TreeWriter/psa', files).Define('b', '(int)board').Filter('ch==0 && temp_mean>30 && temp_mean<60')
    h = d.Histo2D(('h', '', 20, -0.5, 19.5, 3000, 30, 60), 'b', 'temp_mean').GetValue()
    out = {}
    for b in range(20):
        p = h.ProjectionY(f'p{b}', b + 1, b + 1)
        if p.GetEntries() > 100:
            x = np.zeros(1); p.GetQuantiles(1, x, np.array([0.5])); out[b] = float(x[0])
    return out


def temp_series(files, every=5):
    ts, bs, Ts, off = [], [], [], 0.
    for f in files:
        a = ROOT.RDataFrame('PSA_TreeWriter/psa', f).Define('b', '(int)board') \
            .Filter(f'ch==0 && temp_mean>30 && temp_mean<60 && rdfentry_ % {every} == 0').AsNumpy(['time', 'b', 'temp_mean'])
        t = a['time']
        if len(t) and t.min() < off - 1:      # the part restarted its time
            t = t + off
        ts.append(t); bs.append(a['b']); Ts.append(a['temp_mean'])
        if len(t): off = t.max()
    return np.concatenate(ts) / 3600., np.concatenate(bs), np.concatenate(Ts)


def peak(x, lo=480., hi=780., bw=5.):
    """(mean, error, sigma, curve) of Gaussian + exponential fitted in [lo, hi]"""
    h = ROOT.TH1D('hpk', '', int((hi - lo) / bw), lo, hi)
    for v in x[(x > lo) & (x < hi)]: h.Fill(v)
    if h.GetEntries() < 100: return np.nan, np.nan, np.nan, None
    f = ROOT.TF1('fpk', '[0]*exp(-0.5*((x-[1])/[2])^2) + exp([3]+[4]*x)', lo, hi)
    f.SetParameters(h.GetMaximum() * .5, 610, 35, np.log(max(h.GetBinContent(1), 1)) + 0.005 * lo, -0.005)
    f.SetParLimits(1, 520, 720); f.SetParLimits(2, 12, 90); f.SetParLimits(0, 0, 1e7)
    h.Fit(f, 'QNRL')
    p = [f.GetParameter(i) for i in range(5)]
    xx = np.linspace(lo, hi, 300)
    curve = (xx, p[0] * np.exp(-0.5 * ((xx - p[1]) / p[2]) ** 2) + np.exp(p[3] + p[4] * xx), np.exp(p[3] + p[4] * xx))
    return p[1], f.GetParError(1), p[2], curve


def event_boards(files, evt, eg):
    """board of the single-hit PSA hit, file by file (trig is unique within a run)"""
    out = np.full(len(evt), -1); i0 = 0
    for path in files:
        n = ROOT.RDataFrame('Reconstruct/single_hit', path).Count().GetValue()
        e = evt[i0:i0 + n]; g = eg[i0:i0 + n]
        a = ROOT.RDataFrame('PSA_TreeWriter/psa', path).Define('b', '(int)board').Filter('pixel>=0').AsNumpy(['trig', 'b', 'energy'])
        o = np.argsort(a['trig'], kind='stable'); tr, bb, en = a['trig'][o], a['b'][o], a['energy'][o]
        lo = np.searchsorted(tr, e); hi = np.searchsorted(tr, e, side='right')
        for i in range(n):
            if hi[i] > lo[i]:
                out[i0 + i] = bb[lo[i] + np.argmin(np.abs(en[lo[i]:hi[i]] - g[i]))]
        i0 += n
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--etcc', nargs=2, action='append', metavar=('RUN', 'GLOB'), required=True)
    ap.add_argument('--cal', action='append', required=True, help='glob(s) of the PSA trees of the calibration runs')
    ap.add_argument('--cal-cache', help='json with the calibration median temperatures (written if missing)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--label', default='')
    ap.add_argument('--line', type=float, default=661.7, help='line energy [keV]')
    ap.add_argument('--alpha', type=float, default=0.5)
    ap.add_argument('--margin', type=float, default=5.)
    args = ap.parse_args()
    ROOT.EnableImplicitMT(8)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    E = args.line
    runs = [(r, sorted(glob.glob(g))) for r, g in args.etcc]
    cal_files = sorted(sum((glob.glob(g) for g in args.cal), []))

    # ---- temperatures
    if args.cal_cache and Path(args.cal_cache).exists():
        cal = {int(k): v for k, v in json.loads(Path(args.cal_cache).read_text()).items()}
    else:
        cal = board_temp_median(cal_files)
        if args.cal_cache: Path(args.cal_cache).write_text(json.dumps(cal, indent=1))
    temp = {'calibration': cal}
    series = {}
    for r, files in runs:
        temp[r] = board_temp_median(files); series[r] = temp_series(files)
    boards = sorted(cal)
    cmap = plt.get_cmap('tab20')
    fig, axs = plt.subplots(1, len(runs) + 1, figsize=(7 * len(runs) + 5, 5.5),
                            gridspec_kw=dict(width_ratios=[2] * len(runs) + [1.3]))
    for ax, (r, _) in zip(axs[:-1], runs):
        t, b, T = series[r]
        for i, bb in enumerate(boards):
            ax.scatter(t[b == bb], T[b == bb], s=1, color=cmap(i), label=f'ha{bb:02d}')
        ax.set(xlabel='time [h]', ylabel='temp_mean [degC]', title=f'{r} (ETCC)', ylim=(40, 52)); ax.grid(alpha=.3)
    axs[-2].legend(markerscale=8, fontsize=8, ncol=2, loc='upper right')
    ax = axs[-1]
    for i, bb in enumerate(boards):
        ax.plot(range(len(runs) + 1), [cal[bb]] + [temp[r].get(bb, np.nan) for r, _ in runs], 'o-', color=cmap(i))
    ax.set_xticks(range(len(runs) + 1)); ax.set_xticklabels(['calibration'] + [r for r, _ in runs])
    ax.set(ylabel='median temp_mean [degC]', title='Median per board', ylim=(40, 52)); ax.grid(alpha=.3)
    fig.suptitle(f'{args.label}: HA board temperature (ch 0 hits, 30-60 degC)')
    fig.tight_layout(); fig.savefig(out / 'temperature.png', dpi=100)

    # ---- events
    files = sum((f for _, f in runs), [])
    d, _ = read_events(files)
    st = masks(d, 1.0, args.margin, args.alpha)
    Eg, Ke = d['Eg'], d['Ke']; E0 = Eg + Ke
    cuts = [(st[0][0], st[0][1]), (st[3][0], st[3][1]), (st[4][0] + ' (all cuts)', st[4][1])]
    kb = np.arange(0, 410, 10); eb = np.arange(0, 910, 10); kk = np.array([0, 400])
    allc = st[4][1]
    # E0 peak per Ke slice (all cuts)
    slices = []
    for lo in range(0, 260, 20):
        w = allc & (Ke >= lo) & (Ke < lo + 20)
        if w.sum() < 150: continue
        mu, er, sg, cv = peak(E0[w])
        slices.append(dict(Ke_lo=lo, Ke_hi=lo + 20, N=int(w.sum()), peak=mu, err=er, sigma=sg, curve=cv))
    low = [s for s in slices if s['Ke_hi'] <= 100 and np.isfinite(s['peak'])]
    wsum = sum(1 / s['err'] ** 2 for s in low)
    e0_low = sum(s['peak'] / s['err'] ** 2 for s in low) / wsum
    fig, axs = plt.subplots(2, 3, figsize=(21, 12.5))
    for j, (lab, m) in enumerate(cuts):
        H, _, _ = np.histogram2d(Ke[m], Eg[m], bins=[kb, eb])
        ax = axs[0, j]
        im = ax.pcolormesh(kb, eb, np.where(H > 0, H, np.nan).T, cmap='turbo', norm=LogNorm(vmin=1, vmax=np.percentile(H[H > 0], 99.5)))
        plt.colorbar(im, ax=ax, label='events / (10 keV)$^2$ (log)'); ax.set_title(f'{lab}\nN = {m.sum():,}', fontsize=11)
        ax = axs[1, j]; Hn = H / np.maximum(H.sum(1, keepdims=True), 1)
        vmax = np.nanpercentile(np.where(H.sum(1, keepdims=True) >= 200, Hn, np.nan), 99.5)
        im = ax.pcolormesh(kb, eb, np.where(H > 0, Hn, np.nan).T, cmap='turbo', vmin=0, vmax=vmax)
        plt.colorbar(im, ax=ax, label='fraction of the Ke column / 10 keV')
        ax.set_title(f'{lab}\neach Ke column normalised (columns with < 200 events are noisy)', fontsize=10)
        for a in axs[:, j]:
            a.plot(kk, E - kk, 'w--', lw=1.5, label=f'Eg + Ke = {E:g} keV')
            a.plot(kk, e0_low - kk, 'w-', lw=1, alpha=.8, label=f'Eg + Ke = {e0_low:.0f} keV (E0 peak, Ke < 100, all cuts)')
            a.set(xlabel='Ke [keV] (TPC)', ylabel='Eg [keV] (HA)', xlim=(0, 400), ylim=(0, 900)); a.set_facecolor('#202020')
            a.legend(fontsize=8, loc='upper right', facecolor='white', framealpha=.8)
    fig.suptitle(f'{args.label}: Eg vs Ke (no Eg cut, no E0 window)', fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .97)); fig.savefig(out / 'eg_vs_ke.png', dpi=85)

    n = len(slices); nc = 4; nr = int(np.ceil(n / nc))
    fig, axs = plt.subplots(nr + 1, nc, figsize=(20, 4 * (nr + 1)), squeeze=False)
    for ax, s in zip(axs[:nr].ravel(), slices):
        w = allc & (Ke >= s['Ke_lo']) & (Ke < s['Ke_hi'])
        ax.hist(E0[w], np.arange(300, 900, 5), histtype='step', color='k')
        if s['curve'] is not None:
            ax.plot(s['curve'][0], s['curve'][1], 'r-', lw=1.5); ax.plot(s['curve'][0], s['curve'][2], 'b--', lw=1)
        ax.axvline(E, color='gray', ls=':')
        ax.set_title(f"Ke {s['Ke_lo']}-{s['Ke_hi']} keV (N={s['N']}): peak {s['peak']:.0f}+-{s['err']:.0f}, sigma {s['sigma']:.0f}", fontsize=9)
        ax.set_xlabel('E0 [keV]', fontsize=8)
    for ax in axs[:nr].ravel()[n:]: ax.axis('off')
    ax = axs[nr, 0]
    ax.errorbar([(s['Ke_lo'] + s['Ke_hi']) / 2 for s in slices], [s['peak'] for s in slices], yerr=[s['err'] for s in slices], fmt='o')
    ax.axhline(E, color='k', ls=':'); ax.set(xlabel='Ke [keV]', ylabel='E0 peak [keV]', title='E0 peak per Ke slice (all cuts)'); ax.grid(alpha=.3)
    ax = axs[nr, 1]
    for (lo, hi), c in zip(((0, 60), (60, 120), (120, 180), (180, 260)), ('C0', 'C1', 'C2', 'C3')):
        w = allc & (Ke >= lo) & (Ke < hi); h, b = np.histogram(E0[w], np.arange(300, 900, 10))
        ax.stairs(h / max(h.sum(), 1), b, color=c, label=f'Ke {lo}-{hi} keV (N={w.sum()})')
    ax.axvline(E, color='gray', ls=':'); ax.set(xlabel='E0 [keV]', ylabel='fraction / 10 keV', title='E0 in Ke ranges (all cuts)'); ax.legend(fontsize=8)
    for ax in axs[nr, 2:]: ax.axis('off')
    fig.suptitle(f'{args.label}, all cuts: E0 per Ke slice; red = Gaussian + exponential (480-780 keV), blue dashed = exponential', fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .97)); fig.savefig(out / 'e0_slices.png', dpi=80)

    # ---- per board
    B = event_boards(files, d['evt_id'], Eg)
    sel = st[3][1] & (Ke < 100)
    tab = []
    for bb in boards:
        m = sel & (B == bb)
        if m.sum() < 100: continue
        mu, er, sg, _ = peak(E0[m])
        Te = [temp[r].get(bb, np.nan) for r, _ in runs]
        tab.append(dict(board=bb, N=int(m.sum()), E0_peak=mu, err=er, sigma=sg, T_calibration=cal[bb], T_etcc=Te,
                        dT=float(np.nanmean(Te) - cal[bb])))
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for t in tab:
        ax.errorbar(t['dT'], t['E0_peak'], yerr=t['err'], fmt='o', color=cmap(boards.index(t['board'])), label=f"ha{t['board']:02d} (N={t['N']})")
    ax.axhline(E, color='k', ls=':')
    ax.set(xlabel='T(ETCC) - T(calibration), median [degC]', ylabel='E0 peak, fiducial + dE/dx, Ke < 100 keV [keV]',
           title=f'{args.label}: E0 peak per HA board'); ax.grid(alpha=.3); ax.legend(fontsize=7, ncol=2)
    fig.tight_layout(); fig.savefig(out / 'board_peak_vs_dT.png', dpi=100)
    res = dict(label=args.label, line_keV=E, temperature_median=temp, E0_peak_Ke_lt_100_all_cuts=e0_low,
               slices=[{k: v for k, v in s.items() if k != 'curve'} for s in slices], boards=tab)
    (out / 'energy_scale.json').write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: v for k, v in res.items() if k != 'temperature_median'}, indent=1, default=float))


if __name__ == '__main__':
    main()
