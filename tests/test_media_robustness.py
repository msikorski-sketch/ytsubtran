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


@pytest.mark.parametrize('name', ['Talk: part 1.mp4', '-dash.mp4', "it's 100% \"ok\" żółć.mp4"])
def test_local_file_names_are_not_read_as_protocols_or_options(tmp_path, monkeypatch, name):
    if sys.platform == 'win32':
        pytest.skip('these names are not allowed on Windows')
    make_video(tmp_path / name)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'argv', ['ytsubtran', f'--file={name}', '--resolve-linux', '--output-dir=out'])
    yt.main()
    stem = os.path.splitext(name)[0]
    assert (tmp_path / f'{stem}_resolve.mov').stat().st_size > 1024


def test_tilde_in_paths_means_the_home_folder(tmp_path, monkeypatch):
    home = tmp_path / 'home'
    work = tmp_path / 'work'
    home.mkdir()
    work.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('USERPROFILE', str(home))
    monkeypatch.chdir(work)
    seen = []
    monkeypatch.setattr(yt, 'download_youtube', lambda url, **options: seen.append(options['output_dir']) or True)
    monkeypatch.setattr(sys, 'argv', ['ytsubtran', 'https://youtu.be/ABCDEFGHIJK', '--output-dir=~/Videos'])
    yt.main()

    monkeypatch.setattr(sys, 'stdin', type('Tty', (), {'isatty': lambda self: True})())
    monkeypatch.setattr('builtins.input', lambda prompt: '~/Videos')
    seen.append(yt.prompt_output_dir())
    assert seen == [str(home / 'Videos')] * 2


@pytest.mark.parametrize('kind', ['camera timecode', 'mkv attachment'])
def test_embed_works_with_tracks_mp4_cannot_hold(tmp_path, kind):
    subtitles = tmp_path / 'in.srt'
    subtitles.write_text('1\n00:00:00,000 --> 00:00:01,000\nHej\n', encoding='utf-8')
    if kind == 'camera timecode':
        video = make_video(tmp_path / 'camera.mov', extra=['-timecode', '01:00:00:00'])
    else:
        video = make_video(tmp_path / 'anime.mkv', extra=['-attach', str(subtitles), '-metadata:s:t',
                                                          'mimetype=application/x-truetype-font'])
    output = str(tmp_path / 'out.mp4')
    assert yt.embed_subtitles(str(video), str(subtitles), output, 'pl') == output
    types = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0', output],
                           capture_output=True, text=True, check=True).stdout.split()
    assert types[:3] == ['video', 'audio', 'subtitle']
