"""Round a depth coverage's shared chains once, in both polygon owners.

The reference RBT pipeline uses Gaussian -> isolines -> two Chaikin passes.
Here the isolines are the boundaries of a polygon coverage: rounding standalone
lines would detach them from their fills. Junctions and external edges stay fixed.
Reject a pass that crosses another boundary, removes a component/hole, or removes
over 25% of any individual feature. This is display geometry, never sounding data.
"""
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon


def _rings(geoms):
    return shapely.get_rings(shapely.get_parts(np.asarray(geoms, dtype=object)))


def _node_coverage(geoms):
    """Rebuild a near-valid partition from ONE noded boundary graph.

    A few millimetres of invalid boundary must not disable curve smoothing for
    an entire coastal tile. Polygonization gives both owners exactly the same
    nodes; in tiny overlaps the shallower (later) band wins. Real outside/nodata
    holes remain unassigned. This operates before tile clipping.
    """
    network=shapely.union_all(shapely.boundary(geoms))
    faces=shapely.get_parts(shapely.polygonize(shapely.get_parts(network)))
    points=shapely.point_on_surface(faces)
    # Query candidate owners by bbox, then use PREPARED polygon containment.
    # STRtree's point-within query prepares the tiny query points instead of
    # the multi-million-vertex bands and makes this assignment very expensive.
    shapely.prepare(geoms)
    a,b=shapely.STRtree(geoms).query(points)
    keep=shapely.contains(np.asarray(geoms,dtype=object)[b],points[a])
    a,b=a[keep],b[keep]
    owners=np.full(len(faces),-1,dtype=np.int32)
    np.maximum.at(owners,a,b)
    result=[shapely.union_all(faces[owners==i]) for i in range(len(geoms))]
    before=shapely.area(geoms).sum();after=shapely.area(result).sum()
    if abs(before-after)>max(1.,before*1e-9) or not shapely.coverage_is_valid(result):
        raise RuntimeError(f'Cannot normalize source coverage: area drift {after-before}m2')
    print(f'chart smooth: noded {len(faces)} partition faces; area drift {after-before:.6f}m2',flush=True)
    return result


def _pass(geoms, alpha, extra=()):
    rings = _rings(geoms)
    counts = shapely.get_num_coordinates(rings)
    coords = shapely.get_coordinates(rings)
    if not len(coords):
        return geoms
    # Give every bit-identical coordinate a vertex ID. Unique undirected edges
    # reveal both junction degree and single-owner outside boundaries.
    vertices, ids = np.unique(coords, axis=0, return_inverse=True)
    keep = np.ones(len(ids)-1, dtype=bool)
    keep[np.cumsum(counts)[:-1]-1] = False
    edges = np.sort(np.column_stack((ids[:-1][keep],ids[1:][keep])),axis=1)
    edges = edges[edges[:,0] != edges[:,1]]
    unique, ownership = np.unique(edges,axis=0,return_counts=True)
    degree = np.bincount(unique.ravel(), minlength=len(vertices))
    pinned = degree != 2
    pinned[np.unique(unique[ownership != 2])] = True
    if len(extra):
        # IDs in successive attempts of this pass use the same sorted input.
        pinned[np.asarray(list(extra),dtype=int)] = True
    new_rings=[]
    sources=[]; ring_sources=[]
    offset=0
    for n in counts:
        pts=coords[offset:offset+n-1]
        fixed=pinned[ids[offset:offset+n-1]]
        # The same weighted points in reverse order are obtained by the other
        # owner, so there are no separate line/fill or band/band smooths.
        q=(1-alpha)*pts+alpha*np.roll(pts,1,axis=0)
        r=(1-alpha)*pts+alpha*np.roll(pts,-1,axis=0)
        pair=np.stack((q,r),axis=1).reshape(-1,2)
        pair[2*np.flatnonzero(fixed)]=pts[fixed]
        selected=np.ones(len(pair),dtype=bool)
        selected[2*np.flatnonzero(fixed)+1]=False
        out=pair[selected]
        new_rings.append(np.vstack((out,out[0])))
        src=np.repeat(ids[offset:offset+n-1],2)[selected]
        sources.append(np.r_[src,src[0]])
        ring_sources.append(ids[offset:offset+n-1])
        offset+=n
    result=[]; index=0;part_sources=[]
    for geom in geoms:
        parts=[]
        for poly in shapely.get_parts(geom):
            if poly.geom_type != 'Polygon':
                continue
            exterior=new_rings[index];index+=1
            holes=new_rings[index:index+len(poly.interiors)]
            part_sources.append(np.concatenate(ring_sources[index-1:index+len(poly.interiors)]))
            index+=len(poly.interiors)
            parts.append(Polygon(exterior,holes))
        result.append(parts[0] if len(parts)==1 else MultiPolygon(parts))
    return result, np.concatenate(new_rings), np.concatenate(sources), part_sources


def round_coverage(geoms, iterations=2):
    original=list(geoms)
    if not original or not iterations:
        return original
    # Use a fixed world grid in EVERY stem, even those already valid. Otherwise
    # a neighbour which needed snapping could acquire a different seam position.
    original=list(shapely.set_precision(original,.002))
    active=[i for i,g in enumerate(original) if not g.is_empty]
    if len(active)!=len(original):
        if not active:
            return original
        rounded=round_coverage([original[i] for i in active],iterations)
        for i,g in zip(active,rounded):original[i]=g
        return original
    if not shapely.coverage_is_valid(original):
        invalid=shapely.coverage_invalid_edges(original)
        print(f'chart smooth: normalizing {shapely.length(invalid).sum():.3f}m invalid source edges',flush=True)
        original=_node_coverage(original)
    baseline=shapely.get_parts(np.asarray(original,dtype=object))
    old_area=shapely.area(baseline)
    old_holes=shapely.get_num_interior_rings(baseline)
    result=original
    for iteration in range(iterations):
        extra=set()
        for attempt in range(12):
            if attempt:
                print(f'chart smooth: pass {iteration+1} local protection attempt {attempt+1}, pinned={len(extra)}',flush=True)
            candidate,coords,sources,part_sources=_pass(result,.25,extra)
            parts=shapely.get_parts(np.asarray(candidate,dtype=object))
            if len(parts)!=len(baseline) or not np.array_equal(shapely.get_num_interior_rings(parts),old_holes):
                raise RuntimeError('Chaikin changed the coverage component topology')
            areas=shapely.area(parts)
            bad_parts=(areas < old_area*.75) | (areas > old_area*1.25) | ~shapely.is_valid(parts)
            invalid=shapely.coverage_invalid_edges(candidate)
            bad_edges=shapely.get_coordinates(invalid)
            if not bad_parts.any() and not len(bad_edges):
                result=candidate
                print(f'chart smooth: pass {iteration+1}, alpha=.25, protected vertices={len(extra)}',flush=True)
                break
            # Protect ONLY local vertices responsible for a rejected curve.
            # A tile-wide reduction in smoothing would change a distant shared
            # seam whenever another small shoal elsewhere in the tile failed.
            old_count=len(extra)
            for i in np.flatnonzero(bad_parts):extra.update(part_sources[i].tolist())
            if len(bad_edges):
                _, labels=np.unique(np.vstack((coords,bad_edges)),axis=0,return_inverse=True)
                affected=np.isin(labels[:len(coords)],labels[len(coords):])
                extra.update(sources[affected].tolist())
            if len(extra)==old_count:
                # GEOS can report the already-pinned side of an invalid shared
                # edge, without reporting the rounded vertices of its other
                # owner. Find candidate segments touching that edge and protect
                # BOTH endpoints' source vertices, rather than repeatedly
                # searching only for exact coordinates in GEOS's report.
                counts=shapely.get_num_coordinates(_rings(candidate))
                keep=np.ones(len(coords)-1,dtype=bool)
                keep[np.cumsum(counts)[:-1]-1]=False
                starts=np.flatnonzero(keep)
                segments=shapely.linestrings(np.stack((coords[starts],coords[starts+1]),axis=1))
                _,hits=shapely.STRtree(segments).query(invalid,predicate='dwithin',distance=.002)
                extra.update(sources[starts[hits]].tolist())
                extra.update(sources[starts[hits]+1].tolist())
                if len(extra)>old_count:
                    print(f'chart smooth: protected opposite edge owners, added={len(extra)-old_count}',flush=True)
                    continue
                import os
                if os.environ.get('CHART_SMOOTH_DEBUG'):
                    import pickle
                    with open(os.environ['CHART_SMOOTH_DEBUG'],'wb') as out:
                        pickle.dump(dict(original=original,result=result,candidate=candidate,extra=extra,
                                         iteration=iteration,old_area=old_area,bad_parts=bad_parts,invalid=invalid),out)
                print(f'chart smooth stalled: bad parts={np.flatnonzero(bad_parts).tolist()}, invalid edge length={shapely.length(invalid).sum():.9g}',flush=True)
                raise RuntimeError('Cannot identify local vertices for topology protection')
        else:
            raise RuntimeError('Local topology protection did not converge in 12 attempts')
    return result
