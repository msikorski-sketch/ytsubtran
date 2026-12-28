"""The declared, documented and CI-tested Python versions must agree."""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _project():
    return tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))


def test_minimum_python_is_the_same_everywhere():
    project = _project()
    minimum = re.fullmatch(r'>=(\d+\.\d+)', project['project']['requires-python']).group(1)
    workflow = (ROOT / '.github/workflows/ci.yml').read_text(encoding='utf-8')
    matrix = re.findall(r'"(\d+\.\d+)"', re.search(r'python-version: \[(.*)\]', workflow).group(1))
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')

    assert min(matrix, key=lambda v: tuple(map(int, v.split('.')))) == minimum
    # yt-dlp and google-genai dropped 3.10, and GitHub no longer builds 3.9 for ubuntu-latest.
    assert tuple(map(int, minimum.split('.'))) >= (3, 11)
    assert f'Python-{minimum}%2B' in readme
    assert f'**Python {minimum}+**' in readme
    assert project['tool']['ruff']['target-version'] == 'py' + minimum.replace('.', '')


def test_minimum_ytdlp_knows_every_flag_we_pass():
    # --remote-components first appeared in 2025.11.12; older releases stop with
    # "no such option" before downloading anything.
    pinned = [line for line in _project()['project']['dependencies'] if line.startswith('yt-dlp')]
    requirements = (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines()
    pinned += [line for line in requirements if line.startswith('yt-dlp')]
    assert len(pinned) == 2
    for line in pinned:
        assert tuple(map(int, line.split('>=')[1].split('.'))) >= (2025, 11, 12)
