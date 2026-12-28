"""Permissions of created files and safety of our own state files."""
import os

import pytest

import subtitle_workflow as sw
import youtube_downloader as yt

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
