"""Turn call_check's combined local WAVs into a switchable browser player."""
import csv
import json
from pathlib import Path
import sys
import wave


def build(folder):
    directory = Path(folder)
    with (directory/'calls.csv').open() as file:
        rows = [r for r in csv.DictReader(file) if int(r['key'])>=84]
    for row in rows:
        stem = row['call']
        with wave.open(str(directory/(stem+'.wav'))) as source:
            fs = source.getframerate()
            length = round(fs*float(row['seconds']))
            for tag in ['reference','previous','current']:
                with wave.open(str(directory/(stem+'-'+tag+'.wav')),'wb') as dest:
                    dest.setparams(source.getparams())
                    dest.writeframes(source.readframes(length))
                source.readframes(fs//2)
    template = Path(__file__).with_suffix('.html').read_text()
    (directory/'index.html').write_text(template.replace('/*TAKES*/',json.dumps(rows)))


if __name__=='__main__':
    build(sys.argv[1])
