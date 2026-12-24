"""Distance-weighted local PCA around a fixed scattering point [mm]."""
import numpy as np


def fit_local(points, pe, radius_mm, decay_mm=None, min_points=3):
    """Use an inclusive sphere and weights exp(-distance/decay_mm).

    None decay gives equal weights. The principal line passes through the
    weighted centroid; its sign points from Pe toward that centroid.
    """
    if radius_mm<=0 or min_points<2 or (decay_mm is not None and decay_mm<=0):
        raise ValueError('Positive radius/decay and at least two points required')
    distance=np.linalg.norm(points-pe,axis=1)
    mask=distance<=radius_mm
    x=points[mask]
    if len(x)<min_points:return {'valid':False,'reason':'too_few_points','n_used':len(x)}
    w=np.ones(len(x)) if decay_mm is None else np.exp(-distance[mask]/decay_mm)
    total=w.sum();center=np.sum(x*w[:,None],axis=0)/total
    centered=x-center
    cov=(centered*w[:,None]).T@centered/total
    val,vec=np.linalg.eigh(cov);axis=vec[:,-1]
    dot=float(axis@(center-pe))
    if val[-1]<=0 or abs(dot)<1e-12:
        return {'valid':False,'reason':'degenerate_axis_or_sign','n_used':len(x)}
    if dot<0:axis=-axis
    return {'valid':True,'reason':'','n_used':len(x),'Ve':axis,'centroid':center,
            'eigen':val[::-1],'linearity':float(val[-1]/val.sum()),
            'effective_weight_count':float(total**2/np.sum(w*w))}
