"""Check recorded gestures separately from the isolated notes used to fit radiation."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import bench as b
from collection import ROOT


def compare(before, after, output, *ids):
    catalog = list(csv.DictReader((ROOT/'docs/measurements/pms-collection.csv').open()))
    manifests = b.manifests()
    with tempfile.TemporaryDirectory() as tmp, open(output,'w') as out:
        writer = csv.writer(out,lineterminator='\n')
        writer.writerow(['id','clip','kind','source','before_db','after_db','previous_peak','new_peak'])
        for row in catalog:
            i = row['id']
            if row['comparison'] != 'catalog match' or (ids and i not in ids):
                continue
            m = manifests[i]
            clips = [(k,c) for k,c in m.items() if k!='_setup' and c['kind']!='note' and c['events']]
            if not clips: continue
            stats = []
            for binary in [before, after]:
                commands = []
                for j,(k,c) in enumerate(clips):
                    commands.append(f"clip {i} {c['dur']} {tmp}/{j}.wav 2026")
                    commands.extend('0 '+' '.join(map(str,e)) for e in m.get('_setup',{}).get('events',[]))
                    commands.extend(' '.join(map(str,e)) for e in c['events'])
                subprocess.run([binary],input='\n'.join(commands),text=True,check=True,
                               env={**os.environ,'PMS_THREADS':'3'},stdout=subprocess.DEVNULL)
                scores = []
                for j,(k,c) in enumerate(clips):
                    ref = b.melgram(b.load(Path(b.REF)/c['ref']))
                    y = b.load(f'{tmp}/{j}.wav')
                    if not np.isfinite(y).all():
                        raise ValueError((binary,i,k))
                    model = b.melgram(y)
                    length = min(len(ref),len(model))
                    # Keep timing, weight only energetic bins and remove a single
                    # constant gain offset per performance.
                    active = ref[:length] > ref.max()-55.
                    delta = (model[:length]-ref[:length])[active]
                    scores.append((round(float(abs(delta-np.median(delta)).mean()),4),
                                   round(float(abs(y).max()),5)))
                stats.append(scores)
            for (k,c),a,z in zip(clips,*stats):
                writer.writerow([i,k,c['kind'],row['comparison'],a[0],z[0],a[1],z[1]])
            out.flush()


if __name__=='__main__':
    compare(*sys.argv[1:])
