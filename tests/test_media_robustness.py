"""Real ffmpeg runs: interactive input and unusual local files."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import inserts
import youtube_downloader as yt

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),
                                reason='ffmpeg and ffprobe required')


def make_video(path, seconds=1, size='160x120', extra=()):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', f'testsrc=duration={seconds}:size={size}:rate=25',
                    '-f', 'lavfi', '-i', f'sine=duration={seconds}',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', *extra, os.path.abspath(path)], check=True)
    return path


@pytest.mark.parametrize('action', [
    "yt.burn_subtitles('in.mp4', 'in.srt', 'out.mp4')",
    "inserts.cut_segments('in.mp4', [(0, 1)], 'out.mp4')",
])
def test_ffmpeg_does_not_read_our_stdin(tmp_path, action):
    """A "q" on stdin used to stop the encoder early with exit code 0."""
    make_video(tmp_path / 'in.mp4', seconds=40, size='1280x720')
    (tmp_path / 'in.srt').write_text('1\n00:00:00,000 --> 00:00:01,000\nHej\n', encoding='utf-8')
    code = f'import sys; import youtube_downloader as yt, inserts; assert {action}; print("LEFT", sys.stdin.read())'
    result = subprocess.run([sys.executable, '-c', code], input='q\nnext line\n', text=True, encoding='utf-8',
                            capture_output=True, cwd=tmp_path, env={**os.environ, 'PYTHONPATH': str(ROOT)})
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'LEFT q\nnext line' in result.stdout
    assert inserts.ffprobe_duration(str(tmp_path / 'out.mp4')) > 38


def test_every_ffmpeg_call_is_detached_from_stdin(tmp_path, monkeypatch):
    """The short helper calls cannot be timed reliably, so check how they are started."""
    import organize
    video = str(make_video(tmp_path / 'in.mp4'))
    calls = []
    real = subprocess.Popen

    class Recorder(real):
        def __init__(self, command, *args, **kwargs):
            if command[0] == 'ffmpeg':
                calls.append('-nostdin' in command or kwargs.get('stdin') == subprocess.DEVNULL)
            super().__init__(command, *args, **kwargs)

    monkeypatch.setattr(subprocess, 'Popen', Recorder)
    yt.remux_for_resolve(video)
    inserts.loudness_timeline(video)
    inserts.scene_cut_times(video)
    inserts.extract_clips(video, [(0, .5, 'a')], str(tmp_path / 'clips'))
    inserts.extract_clips(video, [(0, .5, 'a')], str(tmp_path / 'copies'), reencode=False)
    assert organize.extract_frames(video, n=1)
    organize.transcribe_intro(video, object())
    assert len(calls) == 7 and all(calls)
