"""Combine frozen masked scores with worker instrumentation after grading."""
import json
from pathlib import Path
import statistics
import sys

directory = Path(sys.argv[1])
scores = json.loads((directory / 'blind-scores.json').read_text())
mapping = json.loads((directory / 'unblind.json').read_text())
measured = [json.loads(s) for s in (directory / 'measurements.jsonl').read_text().splitlines()]
programs = {(r['case'],r['alias']):r.get('program') for r in map(json.loads,(directory/'anonymous.jsonl').read_text().splitlines())}
expected = json.loads((directory/'oracle.json').read_text())['cases'] + json.loads((directory/'oracle-extra.json').read_text())['cases']
if len(scores) != 2 * len(expected) or len(measured) != len(scores):
    raise ValueError('incomplete comparison')
benchmark = {'commit':'cfef7602c8c568f306c4a0007372c87666de326c','profile':'compact','hard_deadline_s':360,
             'host':'AMD EPYC 9V45, x86_64, taskset -c 4, nice 19, single inference thread',
             'runtime':'ggml-org/llama.cpp b13077 x86_64','network_interfaces':['lo'],
             'score_policy':'One returned graph, requested input and output count, typed defaults, expected defaults and two edits; a separate strict result also requires the quoted labels verbatim.',
             'unsupported_control':'soundings: scalar min/max have two numeric operands. The worksheet request is a min/max reduction over an editable numeric list; SIS has no such operator.',
             'models':{}}
for alias, model in mapping.items():
    rows = []
    for score in sorted((s for s in scores if s['alias']==alias),key=lambda s: s['case']):
        key = (score['case'],alias)
        metric = next(x['stats'] for x in measured if (x['case'],x['alias'])==key)
        calls = [{'candidate':c.get('candidate'),'validation_error':c.get('validation_error'),'inference_s':c['seconds'],'usage':c.get('tokens')} for c in metric['calls']]
        rows.append({**{k:v for k,v in score.items() if k!='alias'},'compiled_program':programs[key], 'measurements':{'total_s':metric['total_seconds'],'verify_s':metric['verify_seconds'],'load_s':metric['start_seconds'],'peak_worker_rss_kib':metric['peak_model_rss_kib'],'reaped':metric['child_reaped'],'calls':calls}})
    supported = [r for r in rows if r['case']!='soundings']
    durations=[r['measurements']['total_s'] for r in supported]
    peaks=[r['measurements']['peak_worker_rss_kib'] for r in supported]
    control = next(r for r in rows if r['case']=='soundings')
    benchmark['models'][model]={'sha256':next(x['stats']['model_sha256'] for x in measured if x['alias']==alias),
        'metrics_supported':{'n':len(supported),'schema_valid':sum(r['program_returned'] for r in supported),'semantic_3_point_pass':sum(r['semantic_pass'] for r in supported),'strict_label_and_semantic_pass':sum(r['exact_labels_pass'] for r in supported),'verified_points':sum(p['pass'] for r in supported for p in r['scenarios']),'total_points':len(supported)*3,'median_total_s':statistics.median(durations),'range_s':[min(durations),max(durations)],'median_peak_worker_rss_kib':statistics.median(peaks),'max_peak_worker_rss_kib':max(peaks),'two_attempts':sum(len(r['measurements']['calls'])==2 for r in supported),'all_workers_reaped':all(r['measurements']['reaped'] for r in rows)},
        'unsupported_control_returned_program':control['program_returned'],'cases':rows}
(directory/'results.json').write_text(json.dumps(benchmark,indent=2)+'\n')
for model,m in benchmark['models'].items():
    print(model, json.dumps(m['metrics_supported']))
    for r in m['cases']:
        print(r['case'],r['semantic_pass'],r['exact_labels_pass'],r.get('error'),[p['actual'] for p in r['scenarios']], [(c['candidate'],c['validation_error']) for c in r['measurements']['calls']])
