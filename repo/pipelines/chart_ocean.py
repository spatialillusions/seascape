"""White water geometry for the chart overlay, independent of bathymetry coverage.

Features deliberately have no IDs or tile-coordinate attributes. Interior ocean
tiles can therefore share byte-identical MVT payloads in the PMTiles directory.
The source covering must partition the requested area (GEBCO supplies the world).
"""
import json
from functools import lru_cache
from collections import OrderedDict
import re
import math
import shutil
import tempfile
import os

import geopandas as gpd
import mercantile
import shapely
from pyproj import Transformer
from shapely.geometry import box, mapping
from shapely.ops import transform

import landmask


def read_fgb(path, **options):
    """Read Windows-mounted vector inputs through a native temporary copy.

    FlatGeobuf's many small seeks are expensive across WSL/Windows. The copy
    is sequential, and only one file is retained while its frame is loaded.
    """
    source = os.path.realpath(path)
    if source.startswith('/state/') and os.environ.get('CHART_NATIVE_READ_CACHE','1') != '0':
        with tempfile.TemporaryDirectory(prefix='chart-vector-read-') as folder:
            native = os.path.join(folder,'input.fgb')
            shutil.copyfile(source,native)
            return gpd.read_file(native,**options)
    return gpd.read_file(path,**options)


def polygon_parts(geometry):
    if geometry.geom_type == 'Polygon':
        return [] if geometry.is_empty else [geometry]
    if hasattr(geometry, 'geoms'):
        return [part for g in geometry.geoms for part in polygon_parts(g)]
    return []


def mask_geometry(path, bounds):
    if not path.startswith("/vsi") and not os.path.isfile(path):
        raise FileNotFoundError(f"Chart overlay requires mask: {path}")
    frame = gpd.read_file(path, bbox=tuple(bounds), columns=[])
    if frame.crs is None or frame.crs.to_epsg() != 3857:
        raise ValueError(f"Mask must be EPSG:3857: {path}")
    return shapely.union_all([part for g in shapely.make_valid(frame.geometry.values) for part in polygon_parts(g)])


def water_geometry(bounds, inland=True):
    """Exact effective-water clip, preserving islands and optionally mapped lakes."""
    clip = box(*bounds)
    if os.environ.get('BBOX'):
        west, south, east, north = map(float, os.environ['BBOX'].split(','))
        if east <= west:
            raise ValueError('Regional chart BBOX must not cross the antimeridian')
        to_xy = Transformer.from_crs(4326,3857,always_xy=True).transform
        clip = clip.intersection(transform(to_xy,box(west,south,east,north)))
        if clip.is_empty:
            return clip
        bounds = clip.bounds
    land = mask_geometry(landmask.path(), bounds)
    water = clip.difference(land)
    if inland:
        lakes = mask_geometry(landmask.water_path(), bounds)
        water = shapely.union_all([water, lakes.intersection(clip)])
    elif os.environ.get('CHART_LAKEMASK'):
        # Only explicitly selected lakes with real bathymetric sources belong
        # in this overlay. The broad inland-water mask also contains unsurveyed
        # lakes and rivers and must not implicitly enable them all. Actual
        # depth bands still determine where any fill can be written.
        lakes = mask_geometry(os.environ['CHART_LAKEMASK'], bounds)
        water = shapely.union_all([water, lakes.intersection(clip)])
    return shapely.union_all(polygon_parts(shapely.make_valid(water)))


class OceanClip:
    """Prepared sea geometry with lazy, reusable local mask pieces."""
    def __init__(self, geometry, divisions=16):
        self.geometry=geometry
        shapely.prepare(geometry)
        self.divisions=divisions
        self.chunks={}
        self.combined=OrderedDict()
        self.bounds=geometry.bounds if not geometry.is_empty else (0,0,1,1)
        l,b,r,t=self.bounds
        self.dx=max((r-l)/divisions,1e-12)
        self.dy=max((t-b)/divisions,1e-12)

    def covers(self, geometry):
        return self.geometry.covers(geometry)

    def local_mask(self, bounds):
        if self.geometry.is_empty:
            return self.geometry
        l,b,r,t=bounds
        west,south,_,_=self.bounds
        pad=max(1e-8,(r-l+t-b)*1e-10)
        ix0=max(0,math.floor((l-pad-west)/self.dx))
        ix1=min(self.divisions-1,math.floor((r+pad-west)/self.dx))
        iy0=max(0,math.floor((b-pad-south)/self.dy))
        iy1=min(self.divisions-1,math.floor((t+pad-south)/self.dy))
        # Broad features are cheaper against the complete prepared sea mask.
        if (ix1-ix0+1)*(iy1-iy0+1)>16:
            return self.geometry
        region=ix0,ix1,iy0,iy1
        if region in self.combined:
            self.combined.move_to_end(region)
            return self.combined[region]
        pieces=[]
        for ix in range(ix0,ix1+1):
            for iy in range(iy0,iy1+1):
                key=ix,iy
                if key not in self.chunks:
                    x,y=west+ix*self.dx,south+iy*self.dy
                    piece=shapely.clip_by_rect(self.geometry,x,y,west+(ix+1)*self.dx,south+(iy+1)*self.dy)
                    if not shapely.is_valid(piece):
                        piece=shapely.make_valid(piece)
                    self.chunks[key]=shapely.union_all(polygon_parts(piece))
                if not self.chunks[key].is_empty:
                    pieces.append(self.chunks[key])
        if not pieces:
            return shapely.GeometryCollection()
        if len(pieces)==1:
            return pieces[0]
        # Grid cells have disjoint interiors and identical shared boundaries.
        # Use the coverage dissolve, with a result guard and ordinary-union
        # fallback for any numerically incompatible shared edge.
        try:
            result=shapely.coverage_union_all(pieces)
            total=float(shapely.area(pieces).sum())
            if not shapely.is_valid(result) or abs(result.area-total)>1e-9*total+1e-15:
                result=shapely.union_all(pieces)
        except shapely.errors.GEOSException:
            result=shapely.union_all(pieces)
        self.combined[region]=result
        if len(self.combined)>32:
            self.combined.popitem(last=False)
        return result


@lru_cache(maxsize=int(os.environ.get("CHART_MASK_CACHE_SIZE","2")))
def _cached_ocean_clip(bounds, mask_path, region, lake_path=''):
    geometry = water_geometry(bounds,inland=False)
    geometry = transform(Transformer.from_crs(3857,4326,always_xy=True).transform,geometry)
    return OceanClip(geometry)


def ocean_clip_for_file(path, frame=None):
    """Share the exact sea mask across a stem's display tiers and layers."""
    name = os.path.splitext(os.path.basename(path))[0]
    match = re.fullmatch(r"(\d+)-(\d+)-(\d+)-(\d+)(?:-t\d+)?",name)
    if match:
        z,x,y,_ = map(int,match.groups())
        bounds = tuple(mercantile.xy_bounds(x,y,z))
    elif frame is not None:
        bounds = tuple(frame.to_crs(3857).total_bounds)
    else:
        raise ValueError('Cannot determine chart sea clip for '+str(path))
    return _cached_ocean_clip(bounds,landmask.path(),os.environ.get('BBOX',''),os.environ.get('CHART_LAKEMASK',''))


def clip_geometry(geometry, water):
    """Clip against a local mask without paying for a whole coast per feature.

    The rectangle extends beyond the feature, so its artificial edges cannot
    change the intersection. Repair only the rectangle-clipping remnants; a
    fixed precision retry handles near-coincident source/mask edges without
    discarding the feature.
    """
    if water.covers(geometry):
        return geometry
    if isinstance(water,OceanClip) and geometry.geom_type=='MultiLineString':
        # A contour row contains distant island rings. Clip those components
        # locally instead of noding the whole coast in one large overlay.
        from shapely.geometry import GeometryCollection
        return GeometryCollection([part for g in geometry.geoms
            if not (part:=clip_geometry(g,water)).is_empty])
    left,bottom,right,top = geometry.bounds
    pad = max(1e-8, (right-left+top-bottom)*1e-10)
    if isinstance(water,OceanClip):
        local=water.local_mask((left,bottom,right,top))
    else:
        local=shapely.clip_by_rect(water,left-pad,bottom-pad,right+pad,top+pad)
        if not shapely.is_valid(local):
            local=shapely.make_valid(local)
    try:
        return geometry.intersection(local)
    except shapely.errors.GEOSException:
        # make_valid may return polygon + collapsed line remnants. GEOS's
        # fixed-precision overlay rejects mixed dimensions; only the polygonal
        # portion can contribute to an area clip. Keep line features as lines.
        repaired=shapely.make_valid(geometry)
        if geometry.geom_type in ('Polygon','MultiPolygon'):
            repaired=shapely.union_all(polygon_parts(repaired))
        mask=shapely.union_all(polygon_parts(shapely.make_valid(local)))
        result = shapely.intersection(repaired,mask,grid_size=1e-9)
        if not shapely.is_valid(result):
            raise ValueError('Invalid chart shoreline clip after precision retry')
        budget = (geometry.length+local.length)*2e-9+1e-18
        if result.area > geometry.area+budget:
            raise ValueError('Chart shoreline clip invented polygonal area')
        print('chart: shoreline clip required 1e-9 degree precision retry',flush=True)
        return result


def write_seq(stems, destination, minzoom=0):
    to_lonlat = Transformer.from_crs(3857, 4326, always_xy=True).transform
    count = 0
    with open(destination, "w") as out:
        for stem in stems:
            z, x, y, _ = map(int, stem.split("-"))
            geometry = ocean_clip_for_file(stem).geometry
            if geometry.is_empty:
                continue
            out.write(json.dumps({"type": "Feature", "properties": {},
                                  "tippecanoe": {"minzoom": minzoom},
                                  "geometry": mapping(geometry)}) + "\n")
            count += 1
    return count


def deep_fill_geometries(parts):
    """Dissolve white bands when possible, preserving exact coverage on failure.

    GEOS can fail to dissolve valid, nearly coincident coastal rings. Dissolving
    is only a size optimization: separate, same-colour polygon features render
    the same coverage. Keep their original coordinates rather than rounding
    them or dropping an island hole to make the union succeed.
    """
    valid=[]
    for part in parts:
        repaired=part if shapely.is_valid(part) else shapely.make_valid(part)
        valid.extend(polygon_parts(repaired))
    if not valid:
        return []
    try:
        merged=shapely.union_all(valid)
        if not shapely.is_valid(merged):
            raise ValueError('Invalid dissolved deep-water fill')
        return [merged]
    except (shapely.errors.GEOSException, ValueError) as error:
        if any(not shapely.is_valid(g) for g in valid):
            raise ValueError('Invalid undissolved deep-water fill') from error
        print(f'chart: deep-water dissolve fallback: preserving {len(valid)} valid polygon parts ({error})',flush=True)
        return valid


def write_depth_seq(fgbs,destination,minzoom,maxzoom=None):
    """Append white polygons ONLY from explicit 30m-and-deeper depth bands.

    An independent sea backdrop would paint gaps and unknown data white too.
    Empty properties/IDs still let fully deep-ocean MVT payloads deduplicate.
    Use the same display tier and exact sea mask as the coloured depth bands.
    """
    count=0
    with open(destination,'a') as out:
        for path in fgbs:
            frame=read_fgb(path,where="sys = 'm' AND drval1 >= 30")
            if frame.empty:continue
            water=ocean_clip_for_file(path,frame)
            parts=[]
            for geometry in frame.geometry:
                parts.extend(polygon_parts(clip_geometry(geometry,water)))
            if not parts:continue
            span={'minzoom':minzoom}
            if maxzoom is not None:span['maxzoom']=maxzoom
            for geometry in deep_fill_geometries(parts):
                out.write(json.dumps({'type':'Feature','properties':{},'tippecanoe':span,
                                      'geometry':mapping(geometry)})+'\n')
                count+=1
    return count
