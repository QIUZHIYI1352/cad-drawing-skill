"""Offline release check. Does not require the CAD dependencies."""
import hashlib
from pathlib import Path
from zipfile import ZipFile
import json

root = Path(__file__).resolve().parents[1]
dist = root / 'downloads'

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

for row in (dist / 'SHA256SUMS').read_text().splitlines():
    expected, filename = row.split()
    require(digest((dist / filename).read_bytes()) == expected, filename)
with ZipFile(dist / 'cad-drawing-v1.6.zip') as source:
    require(source.testzip() is None, 'Skill ZIP CRC')
    for name in source.namelist():
        require(source.read(name) == (root / name).read_bytes(), name)
    print(len(source.namelist()), 'skill files match the repository')
with ZipFile(dist / 'RD012-G1-review.zip') as job:
    require(job.testzip() is None, 'Project ZIP CRC')
    for folder, index, state in [('base-F1/', 'manifest.json', 'PASS'),
                                 ('reviewed/', 'review-state.json', 'REVIEW_ONLY')]:
        manifest = json.loads(job.read(folder + index))
        values = {n[len(folder):]: digest(job.read(n)) for n in job.namelist()
                  if n.startswith(folder) and n != folder + index}
        require(manifest['state'] == state and values == manifest['sha256'], folder)
        print(folder, len(values), 'verified files', state)
