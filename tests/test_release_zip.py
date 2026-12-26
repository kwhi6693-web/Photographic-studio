"""release-zip.yml: the "build, unpack, check" step is taken from the workflow file and really run.

Not covered here: the triggers and the upload, which only exist on GitHub."""
import os
import re
import shutil
import subprocess
import textwrap
import zipfile

from conftest import PKG, ROOT

WORKFLOW = (ROOT / '.github' / 'workflows' / 'release-zip.yml').read_text(encoding='utf-8')
URL = 'https://github.com/kwhi6693-web/Photographic-studio/releases/latest/download/photographic-studio.zip'


VERSION = re.search(r"^SKILL_VERSION = '(.+)'$", (PKG / 'optional' / 'pipeline.py').read_text(encoding='utf-8'), re.M).group(1)


def build(repository, temp, tag=VERSION):
    start = WORKFLOW.index('        run: |\n') + len('        run: |\n')
    script = textwrap.dedent(WORKFLOW[start:WORKFLOW.index('      - name: Attach it to the Release')])
    assert 'git archive' in script and 'sha256sum' in script
    temp.mkdir()
    # the options GitHub uses for `shell: bash`
    return subprocess.run(['bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', script], cwd=repository,
                          env={**os.environ, 'RUNNER_TEMP': str(temp), 'TAG': tag, 'GITHUB_WORKSPACE': str(repository)}, capture_output=True, text=True)


def package_repository(folder):
    shutil.copytree(PKG, folder / 'photographic-studio', ignore=shutil.ignore_patterns('__pycache__'))
    (folder / 'outside.txt').write_text('not part of the package')
    shutil.copy(ROOT / '.gitattributes', folder)
    return folder


def commit(folder):
    git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false']
    subprocess.run(['git', 'init', '--quiet'], cwd=folder, check=True)
    subprocess.run([*git, 'add', '-A'], cwd=folder, check=True)
    subprocess.run([*git, 'commit', '--quiet', '-m', 'package'], cwd=folder, check=True)


def test_zip_holds_exactly_the_package(tmp_path):
    folder = package_repository(tmp_path / 'repo')
    commit(folder)
    result = build(folder, tmp_path / 'runner')
    assert result.returncode == 0, result.stdout + result.stderr
    with zipfile.ZipFile(tmp_path / 'runner' / 'photographic-studio.zip') as archive:
        names = [name for name in archive.namelist() if not name.endswith('/')]
        assert {name.split('/')[0] for name in names} == {'photographic-studio'}
        packed = {name.split('/', 1)[1]: archive.read(name) for name in names}
    actual = {p.relative_to(PKG).as_posix(): p.read_bytes() for p in PKG.rglob('*')
              if p.is_file() and '__pycache__' not in p.parts}
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=folder, check=True, capture_output=True, text=True).stdout
    assert packed.pop('COMMIT').decode() == head and actual.pop('COMMIT') == b'$Format:%H$\n'
    assert packed == actual


def test_changed_or_unlisted_file_stops_the_upload(tmp_path):
    changed = package_repository(tmp_path / 'changed')
    with open(changed / 'photographic-studio' / 'SKILL.md', 'a', encoding='utf-8') as page:
        page.write('x')
    unlisted = package_repository(tmp_path / 'unlisted')
    (unlisted / 'photographic-studio' / 'extra.txt').write_text('x')
    for folder in (changed, unlisted):
        commit(folder)
        assert build(folder, tmp_path / f'runner-{folder.name}').returncode != 0


def test_tag_that_is_not_the_packaged_version_stops_the_upload(tmp_path):
    folder = package_repository(tmp_path / 'repo')
    commit(folder)
    result = build(folder, tmp_path / 'runner', tag='v0.0.1')
    assert result.returncode != 0 and 'does not match SKILL_VERSION' in result.stdout


def test_fixed_name_and_readme_links():
    assert URL.rsplit('/', 1)[1] == 'photographic-studio.zip'
    assert '"$RUNNER_TEMP/photographic-studio.zip" --clobber' in WORKFLOW
    for name in ('README.md', 'README.zh-CN.md', 'README.zh-TW.md'):
        assert URL in (ROOT / name).read_text(encoding='utf-8'), name
