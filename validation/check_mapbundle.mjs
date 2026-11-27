import * as fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const code=await fs.readFile(root+'/stockholm-depth-test/review/vendor/mapbundle.js','utf8');
const {MapBundle,NodeSource}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'));
const file=path.resolve(process.argv[2]??root+'/work/output/world-depth.mapbundle');
const source=new NodeSource(file,{fs});
const bundle=new MapBundle(source,{coverageCheck:false});
const styles=await bundle.getStyles();assert.equal(styles.length,1);
const style=styles[0];assert.ok((style.sources.depth.url??style.sources.depth.tiles?.[0]).startsWith('mapbundle://'));
assert.ok(style.glyphs.startsWith('mapbundle://'));
assert.ok(!style.layers.some(layer=>layer.type==='background'));
const tiles=await bundle.getTilesInstance('data/depth.pmtiles');
const header=await tiles.getHeader();assert.equal(header.maxZoom,13);
const zxy=(z,lon,lat)=>[z,Math.floor((lon+180)/360*2**z),Math.floor((1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*2**z)];
const samples=[];
for(const [name,z,lon,lat,expected] of [
  ['world',0,0,0,true],
  ['deep-Pacific',13,-150,-20,true],
  ['Stockholm-coast',13,19.006,59.37,true],
  ['inland-Berlin',13,13.405,52.52,false],
]){
  const address=zxy(z,lon,lat),tile=await tiles.getZxy(...address);
  assert.equal(Boolean(tile?.data.byteLength),expected,name);
  samples.push({name,zxy:address,tile_bytes:tile?.data.byteLength??0});
}
const glyph=await bundle.getFile('fonts/Noto Sans Regular/0-255.pbf');assert.ok(glyph.byteLength>0);
const report={status:'passed',file,reader:'Pinned MapBundle protocol',max_zoom:header.maxZoom,samples,local_glyph_bytes:glyph.byteLength,transparent_land_style:true};
await fs.writeFile(root+'/reports/world-mapbundle-reader.json',JSON.stringify(report,null,2));
console.log(JSON.stringify(report));
await source.close();
for(const instance of Object.values(bundle.tilesInstances))if(instance.source?.close)await instance.source.close();
