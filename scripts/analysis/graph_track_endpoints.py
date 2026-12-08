"""Geodesic endpoint candidates on a voxel-neighbor graph (no source information)."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra


def raw_cloud(t, velocity, offset, gem):
    """Vectorised same-clock, same-panel Cartesian products; preserve duplicate hits."""
    groups=[]
    for strips,clocks in [(t.hit_a_strip,t.hit_a_clock),(t.hit_c_strip,t.hit_c_clock)]:
        g={}
        for s,c in zip(strips,clocks):
            if 0<=s<1536 and 0<=c<1024:g.setdefault((int(s)//384,int(c)),[]).append(int(s)%384)
        groups.append(g)
    chunks=[]
    for (panel,clock),av in groups[0].items():
        cv=groups[1].get((panel,clock))
        if cv is None:continue
        a=np.tile(av,len(cv));c=np.repeat(cv,len(av))
        if panel==0:x,y=.4*(a+.5),.4*(c-383.5)
        elif panel==1:x,y=.4*(-c+383.5),.4*(a+.5)
        elif panel==2:x,y=.4*(-a-.5),.4*(-c+383.5)
        else:x,y=.4*(c-383.5),.4*(-a-.5)
        chunks.append(np.column_stack([x,y,np.full(len(a),velocity*(clock-offset)+gem)]))
    return np.concatenate(chunks) if chunks else np.empty((0,3))


def graph_endpoint_positions(points, voxel_mm=1., cap_mm=2.):
    """Largest component, farthest-point sweeps, geodesic end-cap means.

    The two-sweep diameter is approximate on cyclic graphs. Edge weights are
    centroid distances [mm], with edges only between 26-neighbor occupied voxels.
    """
    if voxel_mm<=0 or cap_mm<0:raise ValueError('voxel_mm > 0 and cap_mm >= 0 required')
    info={'failure':None,'voxel_nodes':0,'components':0,'component_nodes':0,
          'component_point_fraction':0.,'path_length_mm':0.}
    if len(points)<3 or not np.all(np.isfinite(points)):
        info['failure']='insufficient_or_invalid_points';return None,info
    indices,inverse,counts=np.unique(np.floor(points/voxel_mm).astype(np.int64),axis=0,return_inverse=True,return_counts=True)
    nodes=np.column_stack([np.bincount(inverse,weights=points[:,j],minlength=len(counts))/counts for j in range(3)])
    info['voxel_nodes']=len(nodes)
    pairs=cKDTree(indices).query_pairs(np.sqrt(3)+1e-9,output_type='ndarray')
    if len(pairs)==0:
        info['failure']='no_neighbor_edges';return None,info
    weights=np.linalg.norm(nodes[pairs[:,0]]-nodes[pairs[:,1]],axis=1)
    graph=coo_matrix((np.tile(weights,2),(np.r_[pairs[:,0],pairs[:,1]],np.r_[pairs[:,1],pairs[:,0]])),shape=(len(nodes),len(nodes))).tocsr()
    ncomponents,labels=connected_components(graph,directed=False)
    largest=int(np.argmax(np.bincount(labels)))
    keep=np.flatnonzero(labels==largest)
    info.update(components=int(ncomponents),component_nodes=len(keep),
                component_point_fraction=float(counts[keep].sum()/len(points)))
    if len(keep)<3:
        info['failure']='component_too_small';return None,info
    graph=graph[keep][:,keep];nodes=nodes[keep]
    seed=int(np.argmax(np.sum((nodes-nodes.mean(axis=0))**2,axis=1)))
    dist=dijkstra(graph,directed=False,indices=seed)
    a=int(np.argmax(dist))
    da,predecessors=dijkstra(graph,directed=False,indices=a,return_predecessors=True)
    b=int(np.argmax(da));db=dijkstra(graph,directed=False,indices=b)
    length=float(da[b]);info['path_length_mm']=length
    if length<=2*cap_mm:
        info['failure']='overlapping_geodesic_caps';return None,info
    pe=np.array([nodes[da<=cap_mm].mean(axis=0),nodes[db<=cap_mm].mean(axis=0)])
    path=[b]
    while path[-1]!=a:
        prev=int(predecessors[path[-1]])
        if prev<0 or len(path)>len(nodes):raise ValueError('Broken graph predecessor path')
        path.append(prev)
    info['path_xyz']=nodes[np.array(path[::-1])]
    return pe,info
