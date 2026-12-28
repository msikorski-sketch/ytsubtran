"""Permissions of created files and safety of our own state files."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import subtitle_workflow as sw
import youtube_downloader as yt

ROOT = Path(__file__).resolve().parent.parent
posix = pytest.mark.skipif(os.name != 'posix', reason='POSIX permissions and limits')


@posix
def test_translated_subtitles_get_normal_permissions(tmp_path):
    """0600 files are invisible to a media server or a network share."""
    normal = tmp_path / 'normal'
    normal.write_text('')
    source = tmp_path / 'in.srt'
    source.write_text('1\n00:00:00,000 --> 00:00:01,000\nHej\n', encoding='utf-8')
    assert yt.translate_subtitle_file(str(source), 'pl', source_lang='pl')
    output = tmp_path / 'in_PL.srt'
    assert output.stat().st_mode == normal.stat().st_mode

    output.chmod(0o664)
    assert yt.translate_subtitle_file(str(source), 'pl', source_lang='pl')
    assert output.stat().st_mode & 0o777 == 0o664


@posix
def test_private_files_stay_private(tmp_path):
    path = tmp_path / 'config.json'
    path.write_text('{}')
    path.chmod(0o644)
    sw.atomic_write_text(str(path), '{}', private=True)
    assert path.stat().st_mode & 0o777 == 0o600


@posix
@pytest.mark.parametrize('name, action', [
    ('.ytsubtran_downloads.json', "yt.record_download('.', 'new', 'id', 'url', 'video.mp4', 'mp3', None)"),
    ('.ytsubtran_queue.json', "yt.save_pending_queue('.', ['https://youtu.be/ABCDEFGHIJK'])"),
    ('config.json', "yt.save_app_config_value('default_output_dir', '/videos')"),
    ('config.json', "inserts.clear_gemini_key()"),
])
def test_full_disk_does_not_erase_the_download_index_or_settings(tmp_path, name, action):
    """A video often fills the disk just before its index entry is written."""
    before = json.dumps({'gemini_api_key': 'k' * 50, 'default_output_dir': 'd' * 50, 'old': 'x' * 50})
    (tmp_path / name).write_text(before)
    (tmp_path / 'video.mp4').write_bytes(b'video')
    code = (
        'import resource, signal\n'
        'import inserts, youtube_downloader as yt\n'
        "yt.APP_CONFIG_PATH = inserts.CONFIG_PATH = 'config.json'\n"
        'signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n'
        'resource.setrlimit(resource.RLIMIT_FSIZE, (20, resource.RLIM_INFINITY))\n'
        f'{action}\n'
    )
    result = subprocess.run([sys.executable, '-c', code], cwd=tmp_path, capture_output=True, text=True,
                            env={**os.environ, 'PYTHONPATH': str(ROOT)})
    assert result.returncode == 0, result.stderr
    assert (tmp_path / name).read_text() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([name, 'video.mp4'])
