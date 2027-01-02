"""Build or compare the current Skill ZIP offline. Historical bundles are opt-in."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'cad-drawing'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    # Use the Git inventory so that personal jobs and virtual environments stay out.
    if (ROOT / '.git').exists():
        names = subprocess.check_output(['git', 'ls-files', '-z', '--', 'cad-drawing'],
                                        cwd=ROOT).decode().split('\0')[:-1]
    else:
        names = [p.relative_to(ROOT).as_posix() for p in SKILL.rglob('*')
                 if p.is_file() and not set(p.parts) & {'.venv','__pycache__','runs','.pytest_cache'}]
    for item in ['SKILL.md','README.md','requirements.txt','scripts/assistant.py',
                 'scripts/run_tests.py','assets/recipes.json','agents/openai.yaml','assets/version.json']:
        require('cad-drawing/' + item in names, 'Missing ' + item)
    items = {}
    for name in sorted(names):
        path = ROOT / name
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(SKILL),
                'Invalid source ' + name)
        require(path.suffix in {'.md','.txt','.py','.yaml','.csv','.json','.html','.step','.svg'}
                and not set(path.parts) & {'runs','pending','delivery','.venv','__pycache__'},
                'Unexpected content ' + name)
        items[name] = path.read_bytes()
    # Verify bundled examples and links offline, including a source archive without Git.
    version = json.loads(items['cad-drawing/assets/version.json'])['version']
    for path in (ROOT / 'README.md', SKILL / 'README.md'):
        require('v' + version in path.read_text(encoding='utf8'), 'Stale version in ' + path.name)
    for name, data in items.items():
        if name.endswith('.py'):
            compile(data, name, 'exec')
        elif name.endswith('.json'):
            json.loads(data)
        elif name.endswith('.md'):
            for target in re.findall(r'\]\(([^)]+)\)', data.decode()):
                if target.startswith(('https://', 'http://', '#')):
                    continue
                path = (ROOT / name).parent / target.split('#')[0]
                relative = path.resolve().relative_to(ROOT).as_posix()
                require(relative in items, 'Missing link ' + name + ' -> ' + target)
    sys.path.insert(0, str(SKILL / 'scripts'))
    try:
        from assistant import LIBRARY, read, plan
        for family, entry in read(LIBRARY).items():
            example = read(SKILL / 'examples/recipes' / (family + '.json'))
            fields = [entry['fields'][k][0] + str(v) for k, v in example['params'].items()]
            result = plan('，'.join([entry['names'][0], *fields]))
            require(result['state'] == 'READY' and result['recipe'] == example,
                    'Catalog differs from example ' + family)
    finally:
        sys.path.pop(0)
    return items


def verify(archive, items):
    with ZipFile(archive) as z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        require(len(names) == len(set(names)) and set(names) == set(items),
                'Skill ZIP file list differs from current sources')
        for name, data in items.items():
            require(z.read(name) == data, 'Skill ZIP differs at ' + name)
    print(len(items), 'current Skill files verified')


def pack(archive, items):
    with ZipFile(archive, 'x') as z:
        for name, data in sorted(items.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    verify(archive, items)


def legacy():
    folder = ROOT / 'downloads'
    for row in (folder / 'SHA256SUMS').read_text().splitlines():
        expected, name = row.split()
        require(digest((folder / name).read_bytes()) == expected, name)
    with ZipFile(folder / 'cad-drawing-v1.6.zip') as z:
        require(z.testzip() is None and 'cad-drawing/SKILL.md' in z.namelist(), 'v1.6 Skill ZIP')
    with ZipFile(folder / 'RD012-G1-review.zip') as z:
        require(z.testzip() is None, 'RD012 ZIP')
        for prefix, index, state in [('base-F1/', 'manifest.json', 'PASS'),
                                      ('reviewed/', 'review-state.json', 'REVIEW_ONLY')]:
            record = json.loads(z.read(prefix + index))
            values = {n[len(prefix):]: digest(z.read(n)) for n in z.namelist()
                      if n.startswith(prefix) and n != prefix + index}
            require(record['state'] == state and values == record['sha256'], prefix)
    print('Historical v1.6 checksums and engineering manifests verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', type=Path, help='Create a new Skill-only ZIP')
    group.add_argument('--verify', type=Path, help='Compare a ZIP with current sources')
    parser.add_argument('--legacy', action='store_true', help='Also check historical downloads')
    args = parser.parse_args()
    items = sources()
    if args.write:
        pack(args.write, items)
        print(digest(args.write.read_bytes()), args.write.name)
    elif args.verify:
        verify(args.verify, items)
    else:
        from io import BytesIO
        temp = BytesIO()
        pack(temp, items)
    if args.legacy:
        legacy()


if __name__ == '__main__':
    main()
