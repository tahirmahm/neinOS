"""Score a single previously generated, model-masked run; unblind only after score persistence."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

directory = Path(sys.argv[1])
output = Path(sys.argv[2])
group = sys.argv[3]
score_script = Path(sys.argv[4])
oracles = json.loads((directory / 'oracle.json').read_text())['cases']
extra = directory / 'oracle-extra.json'
if extra.is_file():
    oracles += json.loads(extra.read_text())['cases']
cases = {c['id'] for c in oracles}
def read_rows(name):
    return [r for r in map(json.loads,(directory/name).read_text().splitlines()) if r['case'] in cases]
programs = read_rows('anonymous.jsonl')
if len(programs) != len(oracles)*2 or len({(r['alias'],r['case']) for r in programs}) != len(programs):
    raise ValueError(f'The paired run is incomplete: {len(programs)} programs for {len(oracles)} cases.')
with tempfile.TemporaryDirectory() as h:
    q=Path(h)
    (q/'oracle.json').write_text(json.dumps({'cases':oracles}))
    (q/'anonymous.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in programs))
    subprocess.run([sys.executable,str(score_script),h],check=True)
    mask=(q/'blind-scores.json').read_bytes()
scores=json.loads(mask)
mapping=json.loads((directory/'unblind.json').read_text())
measured={(m['alias'],m['case']):m['stats'] for m in read_rows('measurements.jsonl')}
out={'protocol':'Same anonymous scorer and grading criteria as compact-pair/score.py.',
     'group':group,'masked_score_sha256':hashlib.sha256(mask).hexdigest(),
     'host':'AMD EPYC 9V45 x86_64, single allowed CPU per worker, nice 19, loopback-only netns, b13077.',
     'models':{}}
for alias,model in mapping.items():
    samples=[]
    for score in sorted((s for s in scores if s['alias']==alias),key=lambda s:s['case']):
        s=dict(score)
        del s['alias']
        m=measured[alias,s['case']]
        s['data']={k:m.get(k) for k in ('verify_seconds','start_seconds','total_seconds','peak_model_rss_kib','attempts','child_reaped')}
        s['calls']=[{'candidate':c.get('candidate'),'validation_error':c.get('validation_error'),'seconds':c['seconds'],'usage':c.get('tokens')} for c in m['calls']]
        samples.append(s)
    supported = [s for s in samples if s['case'] != 'soundings']
    def sum_metric(fn): return sum(fn(s) for s in supported)
    elapsed=[s['data']['total_seconds'] for s in supported]
    peaks=[s['data']['peak_model_rss_kib'] for s in supported]
    totals=[]
    for s in supported:
        for c in s['calls']:
            tokens=c.get('usage') or {}
            if 'prompt_tokens' in tokens:
                totals.append((tokens['prompt_tokens'],tokens['completion_tokens']))
    out['models'][model]={'sha256':next(m['model_sha256'] for m in measured.values() if m['model_id']==model),
         'n':len(supported),'schema_valid':sum_metric(lambda s:s['program_returned']),
         'semantic_3_point_pass':sum_metric(lambda s:s['semantic_pass']),
         'strict_label_and_semantic_pass':sum_metric(lambda s:s['exact_labels_pass']),
         'verified_points':sum_metric(lambda s:sum(p['pass'] for p in s['scenarios'])),
         'tested_points':3*len(supported),'retries':sum_metric(lambda s:s['data']['attempts']==2),
         'median_seconds':statistics.median(elapsed),'range_seconds':[min(elapsed),max(elapsed)],
         'max_peak_worker_kib':max(peaks),'median_prompt_tokens_per_response':statistics.median(i for i,_ in totals) if totals else None,
         'median_completion_tokens_per_response':statistics.median(o for _,o in totals) if totals else None,'cases':samples}
output.write_text(json.dumps(out,indent=2)+'\n')
for k,x in out['models'].items(): print(k,{a:b for a,b in x.items() if a not in ('sha256','cases')})
