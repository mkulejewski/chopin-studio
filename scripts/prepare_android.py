"""Verify desktop manifest exports and stage a pinned upstream Python fallback."""

from io import BytesIO
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tarfile
from urllib.request import urlopen

from chopin.learning_definition import BUNDLES
from chopin.mobile_content import MobileSource, development_manifest, manifest

RAPIDFUZZ_URL = ('https://files.pythonhosted.org/packages/18/97/226c43b7b5d957bc3840ed52ea99eed261f99834c4619be7a4742cbaeafa/'
                 'rapidfuzz-3.14.6.tar.gz')
RAPIDFUZZ_SHA256 = 'e13a8160d017b499ec7a2fa9d0ce1ae2e7377080815785819f966fb235d4eb60'


MODULES = (
    '__init__', 'certification_matching', 'domain_types', 'learning',
    'learning_definition', 'learning_matching', 'learning_profiles', 'learning_score',
    'learning_source', 'learning_staves', 'learning_transfer', 'midi_capabilities',
    'midi_files', 'midi_input', 'mobile_capture', 'mobile_content', 'mobile_midi',
    'mobile_practice', 'mobile_studio', 'performance', 'recognition', 'recorder',
    'store', 'velocity',
)


def stage_engine(python, snapshot):
    from chopin import __file__ as init
    source = Path(init).parent
    package = python / 'chopin'
    if package.resolve() == source.resolve():
        raise ValueError('Use a separate generated Python directory.')
    package.mkdir(parents=True, exist_ok=True)
    for module in MODULES:
        filename = module + '.py'
        shutil.copyfile(source / filename, package / filename)
    for folder, glob in [('migrations', '*.sql'), ('platform', '*.py')]:
        destination = package / folder
        destination.mkdir(exist_ok=True)
        for path in (source / folder).glob(glob):
            shutil.copyfile(path, destination / path.name)
    content = package / 'learning_data'
    content.mkdir(exist_ok=True)
    installed = {entry['piece'] for entry in snapshot['lessons']}
    for piece, path in BUNDLES.items():
        output = content / path.name
        if piece in installed:
            shutil.copyfile(path, output)
        else:
            output.unlink(missing_ok=True)


def prepare(assets, python, paths):
    snapshot = development_manifest()
    if paths:
        entries = []
        for path in paths:
            source = MobileSource(json.loads(Path(path).read_text()))
            if set(source.entries) != source.certified:
                raise ValueError('Only approved desktop manifests may be supplied to the build.')
            entries.extend(source.entries.values())
        snapshot = manifest(entries)
        MobileSource(snapshot)
    assets.mkdir(parents=True, exist_ok=True)
    (assets / 'content.json').write_text(json.dumps(snapshot, ensure_ascii=False))
    stage_engine(python, snapshot)
    target = python / 'rapidfuzz'
    if (target / 'source.sha256').is_file() and (target / 'source.sha256').read_text() == RAPIDFUZZ_SHA256:
        return
    with urlopen(RAPIDFUZZ_URL, timeout=60) as response:
        archive = response.read(64 * 1024 * 1024)
    if hashlib.sha256(archive).hexdigest() != RAPIDFUZZ_SHA256:
        raise ValueError('RapidFuzz source checksum differs.')
    with tarfile.open(fileobj=BytesIO(archive), mode='r:gz') as tar:
        for item in tar:
            parts = Path(item.name).parts
            if not item.isfile() or '..' in parts:
                continue
            if parts[1:3] == ('src', 'rapidfuzz') and item.name.endswith('.py'):
                dest = python.joinpath(*parts[2:])
            elif len(parts) == 2 and parts[1] == 'LICENSE':
                dest = target / 'LICENSE'
            else:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(tar.extractfile(item).read())
    (target / 'source.sha256').write_text(RAPIDFUZZ_SHA256)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
