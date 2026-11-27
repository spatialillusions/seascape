from pathlib import Path
import gzip,json,itertools
from portable_env import ROOT
from pmtiles.reader import Reader,all_tiles
test=ROOT/'validation/encoder-replay';count=0;different=[]
with (test/'old.pmtiles').open('rb') as old,(test/'new.pmtiles').open('rb') as new:
    def read(stream):return lambda offset,length:(stream.seek(offset),stream.read(length))[1]
    a=Reader(read(old));b=Reader(read(new))
    for before,after in itertools.zip_longest(all_tiles(a.get_bytes),all_tiles(b.get_bytes)):
        assert before is not None and after is not None,'Tile count changed'
        assert before[0]==after[0],('Tile address changed',before[0],after[0])
        z,x,y=after[0];assert z>=4 and x>>(z-4)==15 and y>>(z-4)==3,'Tile escaped shard ownership'
        if before[1]!=after[1]:
            assert gzip.decompress(before[1])==gzip.decompress(after[1]),('MVT changed',after[0])
            if len(different)<10:different.append(after[0])
        count+=1
    report=dict(status='passed',tiles_compared=count,all_tile_addresses_identical=True,all_decoded_mvt_payloads_identical=True,compression_only_examples=different)
(ROOT/'reports/encoder-tile-equivalence.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
