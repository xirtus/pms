"""Join a fresh tone_distance CSV to the voice-pass snapshot, retaining all sources."""
import csv
from pathlib import Path
from statistics import mean
import sys

OUT = Path(__file__).resolve().parents[2]/'docs/measurements'


def indexed(path):
    with open(path) as file:
        rows = list(csv.DictReader(file))
    data = {tuple(r[k] for k in ('id','family','clip','split','source')): r for r in rows}
    if len(data)!=len(rows):
        raise ValueError(f'Duplicate clip in {path}')
    return data


def compare(path, stage='resonance'):
    baseline = {'resonance':'tone-distance.csv', 'phrase':'calls-notes.csv'}
    before = indexed(OUT/baseline.get(stage,'resonance-notes.csv'))
    current = indexed(path)
    if before.keys()!=current.keys():
        raise ValueError('Reference list has changed, inspect missing or added clips')
    with (OUT/f'{stage}-notes.csv').open('w') as file:
        w = csv.writer(file,lineterminator='\n')
        w.writerow(['id','family','clip','split','source','before','after','under_0.02'])
        for k,v in before.items():
            d = float(current[k]['distance'])
            if not 0 <= d <= 1: raise ValueError(k)
            w.writerow([*k,v['after'],d,int(d<.02)])
    with (OUT/'pms-collection.csv').open() as f:
        catalog = list(csv.DictReader(f))
    with (OUT/f'{stage}-programs.csv').open('w') as file:
        w = csv.writer(file,lineterminator='\n')
        w.writerow(['id','family','source','takes','before','after','under_0.02','max_error','worst_clip'])
        for row in catalog:
            i = row['id']
            keys = [k for k in before if k[0]==i and k[4]!='octave diagnostic']
            if not keys:
                w.writerow([i,row['family'],'no reference',0,'','','','',''])
            for source in dict.fromkeys(k[4] for k in keys):
                part = [k for k in keys if k[4]==source]
                old = [float(before[k]['after']) for k in part]
                new = [float(current[k]['distance']) for k in part]
                w.writerow([i,row['family'],source,len(part),round(mean(old),6),round(mean(new),6),
                            sum(d<.02 for d in new),max(new),part[new.index(max(new))][2]])


if __name__=='__main__':
    compare(*sys.argv[1:])
