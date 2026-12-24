"""Compare recoil-electron direction algorithms of the ETCC reconstruction (smile3_reconstruct outputs).

Three directions are compared per cut stage of compare_etcc_cuts.py (Lambert ETCC image, SPD, ARM):
  reference  : single_hit of the reference reconstruction (default chain: ToT correction + TPC_TOT_Skewness line fits)
  test_line  : tot_skewness Ve of the test reconstruction (TPC_TOT_Skewness line fits on the test point cloud);
               Vi and the alpha cut are recomputed from it as in Reconstruct
  test_pca   : single_hit of the test reconstruction (run with Reconstruct.electron_direction=TPC_ElectronDirectionPCA)
The test reconstruction is usually TPC_TOT_Skewness.tot_correction=false, coincidence_window_clock=0.
Controls for test_pca (fiducial + dE/dx stage) show what part of the SPD / image gain comes from the polar angle of
Ve alone: Ve vertical only, XY azimuth of Ve randomised, Ve rotated randomly about the scattered gamma.
Pe of the two reconstructions is compared run by run (evt_id join inside each --reference/--test pair).
"""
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

ROOT.gROOT.SetBatch(True)
MC2 = 510.998950   # [keV]
CENTRE = np.array([0., 0., 160.])   # detector centre for the source marker [mm] (as compare_etcc_cuts.py)


def expand(patterns):
    files = sorted(set(f for p in patterns for f in glob.glob(p)))
    if not files:
        raise SystemExit(f'no input files: {patterns}')
    return files


def read_vectors(files, tree, branch, ids_from=None):
    """branch[3] of tree for every single_hit row (by evt_id when tree is not single_hit)"""
    out = []
    for f in files:
        fh = ROOT.TFile.Open(f)
        sh = ROOT.RDataFrame(fh.Get('Reconstruct/single_hit')).AsNumpy(['evt_id'])['evt_id']
        df = ROOT.RDataFrame(fh.Get(tree))
        for j in range(3):
            df = df.Define(f'v{j}', f'{branch}[{j}]')
        x = df.AsNumpy(['evt_id', 'v0', 'v1', 'v2'])
        if tree == 'Reconstruct/single_hit':
            k = np.arange(len(sh))
        else:
            idx = {e: i for i, e in enumerate(x['evt_id'])}
            k = np.array([idx[e] for e in sh], dtype=int)
        out.append(np.column_stack([x[f'v{j}'][k] for j in range(3)]))
        fh.Close()
    return np.concatenate(out)


def geometry(d, src):
    pe = np.column_stack([d[f'Pe{j}'] for j in range(3)])
    pg = np.column_stack([d[f'Pg{j}'] for j in range(3)])
    g = pg - pe
    n = np.linalg.norm(g, axis=1)
    n[n == 0] = 1
    d['g'] = g / n[:, None]
    d['inc'] = pe - src
    d['inc'] /= np.linalg.norm(d['inc'], axis=1)[:, None]
    ke = np.maximum(d['Ke'], 0)
    d['pm'] = np.sqrt(ke * (ke + 2 * MC2))
    d['vi'] = np.column_stack([d[f'Vi{j}'] for j in range(3)])


def incident(d, e):
    v = d['Eg'][:, None] * d['g'] + d['pm'][:, None] * e
    return v / np.linalg.norm(v, axis=1)[:, None]


def stages(d, args, extra=None):
    w = (d['E0'] >= args.emin) & (d['E0'] <= args.emax) & (np.abs(d['cos_phi']) <= 1)
    if extra is not None:
        w &= extra
    return [(n, m & w) for n, m in cec.masks(d, args.len_scale, args.margin, args.alpha)]


def psf_angles(d, vi, m):
    """Angular distance [deg] between reconstructed and true incoming directions."""
    return np.degrees(np.arccos(np.clip(np.sum(vi[m] * d['inc'][m], 1), -1, 1)))


def psf_density(angles, edges):
    """Unit-normalised radial PSF [sr^-1], corrected for spherical annulus area."""
    finite = angles[np.isfinite(angles)]
    counts = np.histogram(finite, edges)[0]
    area = 2 * np.pi * (np.cos(np.radians(edges[:-1])) - np.cos(np.radians(edges[1:])))
    return counts / max(len(finite), 1) / area


def metrics(d, vi, m):
    """N, fraction within 20 deg of the source [%], SPD array, ARM array"""
    ang = psf_angles(d, vi, m)
    spd = cec.scatter_plane_deviation(d['inc'][m], vi[m], d['g'][m])
    arm = np.degrees(np.arccos(np.clip(np.sum(d['g'][m] * d['inc'][m], 1), -1, 1)) - np.arccos(d['cos_phi'][m]))
    return int(m.sum()), float(np.mean(ang < 20) * 100) if m.any() else None, spd[np.isfinite(spd)], arm


def cone_within(d, m, limit=20., n_psi=180):
    """fraction of Compton cone weight within limit of the source [%] (no electron direction)"""
    axis = -d['g'][m]
    cp = d['cos_phi'][m]
    u = np.cross(axis, [0, 0, 1.])
    u /= np.linalg.norm(u, axis=1)[:, None]
    w = np.cross(axis, u)
    psi = np.linspace(0, 2 * np.pi, n_psi, endpoint=False)
    s = np.sqrt(1 - cp**2)
    inc = -d['inc'][m]
    tot = 0.
    for a in range(0, len(cp), 3000):
        sl = slice(a, a + 3000)
        dirs = axis[sl, None] * cp[sl, None, None] + s[sl, None, None] * (
            u[sl, None] * np.cos(psi)[None, :, None] + w[sl, None] * np.sin(psi)[None, :, None])
        tot += np.sum(np.degrees(np.arccos(np.clip(np.sum(dirs * inc[sl, None], 2), -1, 1))) < limit) / n_psi
    return float(tot / max(m.sum(), 1) * 100)


def summary(arr):
    if len(arr) == 0:
        return None, None
    q = np.percentile(arr, [25, 50, 75])
    return float(q[1]), float(q[2] - q[0])


def lambert(ax, vi, src, nb, title):
    half = float(cec.sky_radius(90., 'lambert'))
    s = -vi
    th = np.degrees(np.arccos(np.clip(-s[:, 2], -1, 1)))
    ph = np.arctan2(s[:, 1], s[:, 0])
    k = th <= 90
    r = cec.sky_radius(th, 'lambert')
    h = np.histogram2d((r * np.cos(ph))[k], (r * np.sin(ph))[k], bins=nb, range=[[-half, half]] * 2)[0]
    im = ax.imshow(h.T, origin='lower', extent=(-half, half, -half, half), cmap='turbo', vmin=0)
    sd = src - CENTRE
    sd /= np.linalg.norm(sd)
    r0 = float(cec.sky_radius(np.degrees(np.arccos(-sd[2])), 'lambert'))
    p0 = np.arctan2(sd[1], sd[0])
    ax.plot(r0 * np.cos(p0), r0 * np.sin(p0), 'k+', ms=12, mew=2)
    for rr in (30, 60, 90):
        ax.add_patch(Circle((0, 0), float(cec.sky_radius(rr, 'lambert')), fill=False, color='k', lw=.5, ls=':'))
    ax.set_title(title, fontsize=10)
    ax.set(xlabel='Lambert X [deg-eq.] (+X = E)', ylabel='Lambert Y [deg-eq.] (+Y = S)')
    plt.colorbar(im, ax=ax, shrink=.8, label='Events / bin')


def compare_pe(ref_groups, test_groups):
    """Pe of tot_skewness of the two reconstructions, joined by evt_id inside each run"""
    def read(files):
        out = {}
        for f in files:
            fh = ROOT.TFile.Open(f)
            df = ROOT.RDataFrame(fh.Get('TOT_Skewness/tot_skewness'))
            cols = ['evt_id']
            for v in ['Pe', 'track_min', 'track_max']:
                for j in range(3):
                    df = df.Define(f'{v}{j}', f'{v}[{j}]')
                    cols.append(f'{v}{j}')
            x = df.AsNumpy(cols + ['skewness_x', 'skewness_y'])
            fh.Close()
            for i, e in enumerate(x['evt_id']):
                out[int(e)] = [x[k][i] for k in cols[1:] + ['skewness_x', 'skewness_y']]
        return out
    rows_a, rows_b = [], []
    for ra, rb in zip(ref_groups, test_groups):
        a, b = read(ra), read(rb)
        for e in a:
            if e in b and a[e][0] < 1e6 and b[e][0] < 1e6:
                rows_a.append(a[e])
                rows_b.append(b[e])
    A, B = np.array(rows_a), np.array(rows_b)
    d = B[:, :3] - A[:, :3]
    dist = np.linalg.norm(d, axis=1)
    length = np.linalg.norm(A[:, 6:9] - A[:, 3:6], axis=1)
    return {'events': int(len(A)),
            'distance_mm_percentiles_50_75_90': [float(x) for x in np.percentile(dist, [50, 75, 90])],
            'xy_distance_mm_median': float(np.median(np.linalg.norm(d[:, :2], axis=1))),
            'dz_mm_median_abs': float(np.median(np.abs(d[:, 2]))), 'dz_mm_mean': float(d[:, 2].mean()),
            'fraction_within_2mm': float(np.mean(dist < 2)),
            'fraction_moved_more_than_half_track_length': float(np.mean(dist > length / 2)),
            'fraction_same_sign_skewness_x': float(np.mean(np.sign(A[:, 9]) == np.sign(B[:, 9]))),
            'fraction_same_sign_skewness_y': float(np.mean(np.sign(A[:, 10]) == np.sign(B[:, 10]))),
            'fraction_same_dominant_axis': float(np.mean((np.abs(A[:, 9]) > np.abs(A[:, 10])) == (np.abs(B[:, 9]) > np.abs(B[:, 10]))))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--reference', nargs='+', action='append', required=True,
                    help='reference reconstruction files (glob patterns) of one run; repeat per run')
    ap.add_argument('--test', nargs='+', action='append', required=True,
                    help='test reconstruction files of the same run (same order as --reference); repeat per run')
    ap.add_argument('--src', required=True, type=float, nargs=3, help='source position [mm]')
    ap.add_argument('--label', default='ETCC')
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--emin', type=float, default=630., help='E0 minimum [keV]')
    ap.add_argument('--emax', type=float, default=700., help='E0 maximum [keV]')
    ap.add_argument('--alpha', type=float, default=.5, help='max |delta cos alpha| [dimensionless]')
    ap.add_argument('--margin', type=float, default=5., help='fiducial margin [mm]')
    ap.add_argument('--len-scale', type=float, default=1., help='dE/dx band scale (2 atm: 1)')
    ap.add_argument('--bins', type=int, default=24, help='Lambert map bins per axis')
    ap.add_argument('--seed', type=int, default=3, help='random seed of the controls')
    args = ap.parse_args()
    if len(args.reference) != len(args.test):
        ap.error('give --reference and --test once per run, in the same order')
    args.out.mkdir(parents=True, exist_ok=True)
    src = np.array(args.src)
    rng = np.random.default_rng(args.seed)

    ref_groups = [expand(g) for g in args.reference]
    test_groups = [expand(g) for g in args.test]
    ref_files = [f for g in ref_groups for f in g]
    test_files = [f for g in test_groups for f in g]

    A, _ = cec.read_events(ref_files)
    geometry(A, src)
    B, _ = cec.read_events(test_files)
    geometry(B, src)
    B['Ve'] = read_vectors(test_files, 'Reconstruct/single_hit', 'Ve')
    vt = read_vectors(test_files, 'TOT_Skewness/tot_skewness', 'Ve')
    ok_line = np.all(np.isfinite(vt), axis=1) & np.all(np.abs(vt) < 1e3, axis=1) & (np.linalg.norm(vt, axis=1) > 0)
    e_line = np.where(ok_line[:, None], vt, [0, 0, 1.])
    e_line /= np.linalg.norm(e_line, axis=1)[:, None]
    C = dict(B)
    C['vi'] = incident(B, e_line)
    C['Ve'] = e_line
    C['delta_cos_alpha'] = np.where(ok_line, np.sum(B['g'] * e_line, 1) - B['cos_alpha_kin'], np.nan)
    for j in range(3):
        C[f'Vi{j}'] = C['vi'][:, j]

    methods = [('reference', 'ToT corr. + line fit (reference)', A, stages(A, args), '0.35'),
               ('test_line', 'test cloud + line fit', C, stages(C, args, ok_line), '#2467df'),
               ('test_pca', 'test cloud + PCA', B, stages(B, args), '#c4512b')]

    result = {'psf_definition': {'angle': 'acos(Vi dot unit(Pe - source)) [deg]',
                               'normalisation': 'counts / N / (2*pi*(cos(theta_low)-cos(theta_high))) [sr^-1]',
                               'bin_width_deg': 5, 'range_deg': [0, 180],
                               'radii': 'Observed r50/r68 contain background and selection effects; not fitted intrinsic angular resolution.'},
              'arguments': {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()},
              'reference_files': ref_files, 'test_files': test_files, 'stages': []}
    fig, axs = plt.subplots(5, 6, figsize=(37.2, 28))
    sbins, abins = np.arange(-180, 181, 10), np.arange(-90, 91, 2)
    pbins = np.arange(0, 181, 5)
    cfig, caxs = plt.subplots(1, 5, figsize=(23, 5), sharey=True)
    for row in range(5):
        stage = {'cut': methods[0][3][row][0]}
        for col, (key, lab, d, st, colour) in enumerate(methods):
            m = st[row][1]
            n, w20, spd, arm = metrics(d, d['vi'], m)
            lambert(axs[row, col], d['vi'][m], src, args.bins,
                    (f'{stage["cut"]}\n' if col == 0 else '\n') + f'{lab}  N={n:,}, <20 deg {w20:.1f}%')
            psf = psf_angles(d, d['vi'], m)
            ordered = np.sort(psf)
            caxs[row].step(ordered, np.arange(1, len(ordered) + 1) / max(len(ordered), 1), where='post', color=colour, label=f'{lab}: HPR={np.median(ordered):.1f} deg')
            med_arm, iqr_arm = summary(arm)
            stage[key] = {'PSF_r50_deg': float(np.percentile(psf, 50)) if len(psf) else None,
                          'PSF_r68_deg': float(np.percentile(psf, 68)) if len(psf) else None, 'events': n, 'within_20deg_percent': w20, 'cone_within_20deg_percent': cone_within(d, m),
                          'SPD_abs_median_deg': float(np.median(np.abs(spd))) if len(spd) else None,
                          'SPD_within_30deg_percent': float(np.mean(np.abs(spd) < 30) * 100) if len(spd) else None,
                          'ARM_median_deg': med_arm, 'ARM_IQR_deg': iqr_arm,
                          'Ve_z_abs_median': float(np.median(np.abs(d['Ve'][m, 2]))) if key != 'reference' else None}
            axs[row, 3].stairs(np.histogram(spd, sbins)[0] / max(len(spd), 1) / 10, sbins, color=colour, lw=2,
                               label=f'{lab}: N={len(spd):,}, median |SPD| {stage[key]["SPD_abs_median_deg"]:.0f} deg')
            axs[row, 4].stairs(np.histogram(arm, abins)[0] / max(len(arm), 1) / 2, abins, color=colour, lw=2,
                               label=f'{lab}: median {med_arm:.1f}, IQR {iqr_arm:.1f} deg')
            axs[row, 5].stairs(psf_density(psf, pbins), pbins, color=colour, lw=2,
                               label=f'{lab}: HPR={stage[key]["PSF_r50_deg"]:.1f}, r68={stage[key]["PSF_r68_deg"]:.1f} deg')
        # control on the PCA direction: XY azimuth of Ve randomised (polar angle kept)
        m = methods[2][3][row][1]
        e = B['Ve'][m]
        phi = rng.uniform(0, 2 * np.pi, len(e))
        r = np.hypot(e[:, 0], e[:, 1])
        er = np.column_stack([r * np.cos(phi), r * np.sin(phi), e[:, 2]])
        er /= np.linalg.norm(er, axis=1)[:, None]
        sub = {k: B[k][m] for k in ('Eg', 'g', 'pm', 'inc', 'cos_phi')}
        vr = incident(sub, er)
        _, w20, spd, _ = metrics(sub, vr, np.ones(len(vr), bool))
        stage['test_pca_xy_random'] = {'within_20deg_percent': w20, 'SPD_abs_median_deg': float(np.median(np.abs(spd)))}
        axs[row, 3].stairs(np.histogram(spd, sbins)[0] / max(len(spd), 1) / 10, sbins, color='#c4512b', ls=':', lw=2,
                           label=f'test PCA, XY azimuth random (control): median |SPD| {np.median(np.abs(spd)):.0f}, <20 deg {w20:.1f}%')
        random_psf = psf_angles(sub, vr, np.ones(len(vr), bool))
        stage['test_pca_xy_random']['PSF_r50_deg'] = float(np.percentile(random_psf, 50))
        stage['test_pca_xy_random']['PSF_r68_deg'] = float(np.percentile(random_psf, 68))
        axs[row, 5].stairs(psf_density(random_psf, pbins), pbins, color='#c4512b', ls=':', lw=2,
                           label=f'test PCA, XY random: HPR={stage["test_pca_xy_random"]["PSF_r50_deg"]:.1f} deg')
        ax = axs[row, 3]
        ax.axhline(1 / 360, color='0.7', lw=1)
        ax.set(xlim=(-180, 180), xticks=np.arange(-180, 181, 60), xlabel='SPD [deg]', ylabel='fraction / deg', title='SPD')
        # Include every stairs curve, including the randomised control, before fixing the limits.
        spd_peak = max([1 / 360] + [float(patch.get_data().values.max()) for patch in ax.patches])
        ax.set_ylim(0, 1.3 * spd_peak)
        ax.grid(alpha=.3)
        ax.legend(fontsize=7, loc='upper left')
        ax = axs[row, 4]
        ax.axvline(0, color='0.5', ls=':')
        ax.set(xlim=(-90, 90), xlabel='ARM [deg]', ylabel='fraction / deg', title='ARM')
        ax.set_ylim(0, None)
        ax.grid(alpha=.3)
        ax.legend(fontsize=7, loc='upper right')
        ax = axs[row, 5]
        ax.axhline(1 / (4 * np.pi), color='0.7', lw=1)
        psf_peak = max([1 / (4 * np.pi)] + [float(patch.get_data().values.max()) for patch in ax.patches])
        ax.set(xlim=(0, 180), ylim=(0, 1.3 * psf_peak), xticks=np.arange(0, 181, 30),
               xlabel='Angular distance from source [deg]', ylabel='fraction / sr', title='PSF')
        ax.grid(alpha=.3)
        ax.legend(fontsize=7, loc='upper right')
        result['stages'].append(stage)
    fig.suptitle(f'{args.label}; Lambert ETCC images, SPD, ARM and PSF per cut; E0 {args.emin:g}-{args.emax:g} keV; '
                 f'{args.bins} x {args.bins} bins; alpha cut with each direction', y=.997)
    fig.tight_layout(rect=(0, 0, 1, .99))
    fig.savefig(args.out / 'direction_comparison.png', dpi=75)
    plt.close(fig)

    for row, ax in enumerate(caxs):
        ax.axhline(.5, color='0.5', ls=':')
        for hpr, marker, label in [(30, 's', 'SMILE-2+ flight paper: 30 deg'),
                                   (22, 'o', 'SMILE-2+ traditional: 22 deg'),
                                   (15, '^', 'SMILE-2+ CNN: 15 deg')]:
            ax.plot(hpr, .5, marker=marker, color='0.2', ms=6, linestyle='none', label=label)
        ax.set(xlim=(0, 180), ylim=(0, 1), xlabel='Angular distance [deg]',
               title=result['stages'][row]['cut'].replace(' + ', ' +\n'))
        ax.grid(alpha=.3)
        ax.legend(fontsize=6, loc='lower right')
    caxs[0].set_ylabel('Cumulative event fraction')
    cfig.suptitle(f'Observed containment (background included); E0 {args.emin:g}-{args.emax:g} keV; {args.label}\n'
                  'SMILE-2+ markers are published HPR references at 662 keV; selections and incidence differ')
    cfig.tight_layout(rect=(0, 0, 1, .88))
    cfig.savefig(args.out / 'psf_containment_smile2p.png', dpi=120)
    plt.close(cfig)

    # controls of the PCA direction on the fiducial + dE/dx stage (no alpha cut)
    m = methods[2][3][3][1]
    sub = {k: B[k][m] for k in ('Eg', 'g', 'pm', 'inc', 'cos_phi')}
    e = B['Ve'][m]
    ones = np.ones(int(m.sum()), bool)
    controls = {}
    for name, ec in (('measured', e),
                     ('vertical_only', np.column_stack([0 * e[:, 0], 0 * e[:, 0], np.where(e[:, 2] >= 0, 1., -1.)])),
                     ('xy_azimuth_random', None), ('rotated_about_gamma', None)):
        if name == 'xy_azimuth_random':
            phi = rng.uniform(0, 2 * np.pi, len(e))
            r = np.hypot(e[:, 0], e[:, 1])
            ec = np.column_stack([r * np.cos(phi), r * np.sin(phi), e[:, 2]])
        if name == 'rotated_about_gamma':
            th = rng.uniform(0, 2 * np.pi, len(e))
            k = sub['g']
            ec = e * np.cos(th)[:, None] + np.cross(k, e) * np.sin(th)[:, None] + k * np.sum(k * e, 1)[:, None] * (1 - np.cos(th))[:, None]
        ec = ec / np.linalg.norm(ec, axis=1)[:, None]
        _, w20, spd, _ = metrics(sub, incident(sub, ec), ones)
        controls[name] = {'within_20deg_percent': w20, 'SPD_abs_median_deg': float(np.median(np.abs(spd)))}
    controls['compton_cone'] = {'within_20deg_percent': cone_within(B, m)}
    result['test_pca_controls_fiducial_dedx'] = controls
    result['pe_comparison'] = compare_pe(ref_groups, test_groups)
    (args.out / 'direction_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'stages': result['stages'], 'controls': controls, 'pe': result['pe_comparison']}, indent=1))


if __name__ == '__main__':
    main()
