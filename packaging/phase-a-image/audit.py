import base64, hashlib, json
from pathlib import Path
root=Path('root')
def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
entries=json.loads(Path('iso/payload.json').read_bytes())
for e in entries:
    assert digest(root/e['path'])==hashlib.sha256(base64.b64decode(e['new'])).hexdigest(), e['path']
model=root/'usr/share/neinos-kern/models/Qwen3.5-2B-Q4_K_M.gguf'
assert digest(model)=='aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223'
release=json.loads((root/'usr/share/neinos-kern/release.json').read_text())
assert release['edition']=='complete' and release['model_id']=='qwen3.5-2b'
print(json.dumps(dict(release=release, verified_files=len(entries),model_sha256=digest(model),
                      available_guest_programs={x:(root/'usr/bin'/x).exists() for x in ['wl-copy','wl-paste','spice-vdagent','spice-vdagentd']},
                      installed_spice_paths=[str(p.relative_to(root)) for d in ['usr/bin','usr/sbin','etc/xdg/autostart','usr/lib/systemd/system'] for p in (root/d).glob('*vdagent*')]),indent=2))
