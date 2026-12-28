"""Small helpers around insert detection."""
import shutil
import sys
import tempfile
import types

import pytest

import inserts
import resolve_markers as rm


def test_markers_are_not_taken_from_a_video_with_a_longer_name():
    lists = ['/v/lecture 10_inserts.txt', '/v/lecture 1_v2_inserts.txt']
    assert rm.list_for_video('/v/lecture 1.mp4', lists[:1]) is None
    assert rm.list_for_video('/v/lecture 1.mp4', lists) == lists[1]


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='ffmpeg required')
def test_transcribing_a_span_leaves_no_temporary_folder(tmp_path, monkeypatch):
    model = types.SimpleNamespace(transcribe=lambda *args, **kwargs: {'text': ' ok '})
    monkeypatch.setitem(sys.modules, 'whisper', types.SimpleNamespace(load_model=lambda size: model))
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path))
    assert inserts._transcribe_span('missing.mp4', 0, 1) == 'ok'
    assert list(tmp_path.iterdir()) == []
