"""Repeat the call measurements with alternate noise seeds, keeping the same targets."""
import csv
from pathlib import Path
import sys
import tempfile
from call_check import clips, recording, profile, FS, KEYS

def run(engine, table, dest):
    with open(table) as f:
        cases = list(csv.DictReader(f))
    seeds = (7, 53, 419, 2027)
    with tempfile.TemporaryDirectory() as tmp, open(dest,'w') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(['call','key','template',*seeds])
        for k, key in enumerate(KEYS):
            ref = recording(k)
            for full in (True,False):
                renders = [dict(clips(engine,k,Path(tmp)/'notes.wav',full,seed)) for seed in seeds]
                for row in cases:
                    if int(row['key']) != (key if full else key-12):
                        continue
                    start = round(float(row['offset'])*FS)
                    target = profile(ref[start:start+round(float(row['seconds'])*FS)])
                    idx = int(row['template'])
                    scores = [round(abs(profile(r[idx])-target).sum()/2,6) for r in renders]
                    writer.writerow([row['call'],row['key'],idx,*scores])

if __name__ == '__main__':
    run(*sys.argv[1:])
