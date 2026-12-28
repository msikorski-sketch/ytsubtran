"""Real yt-dlp against a local HTTP server; no request leaves the machine."""
import http.server
import shutil
import subprocess
import threading

import pytest

import youtube_downloader as yt

pytestmark = pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),
                                reason='ffmpeg and ffprobe required')
LONG_TITLE = '日本語の講義' * 16


@pytest.fixture
def playlist(tmp_path, monkeypatch):
    """A feed with one working and one missing video. Returns (url, path of the video file)."""
    source = tmp_path / 'source.mp4'
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', 'testsrc=duration=1:size=160x120:rate=10',
                    '-f', 'lavfi', '-i', 'sine=duration=1',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(source)], check=True)

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            self.do_GET(body=False)

        def do_GET(self, body=True):
            if self.path == '/playlist.rss':
                base = f'http://127.0.0.1:{self.server.server_port}'
                items = ''.join(f'<item><title>{title}</title><link>{base}/{name}.mp4</link></item>'
                                for title, name in ((LONG_TITLE, 'good'), ('Removed', 'gone')))
                data, kind = f'<rss version="2.0"><channel><title>L</title>{items}</channel></rss>', 'application/rss+xml'
                data = data.encode()
            elif self.path == '/good.mp4':
                data, kind = source.read_bytes(), 'video/mp4'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            if body:
                self.wfile.write(data)

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(yt, 'update_ytdlp', lambda: False)
    yield f'http://127.0.0.1:{server.server_port}/playlist.rss'
    server.shutdown()
    server.server_close()


def test_long_non_ascii_title_fits_the_file_name_limit(playlist, tmp_path, capsys):
    yt.download_youtube(playlist, output_dir=str(tmp_path / 'out'))
    saved, = (tmp_path / 'out').glob('*.mp4')
    assert saved.name.startswith('日本語') and saved.name.endswith(' [good].mp4')
    assert len(saved.name.encode()) <= 200


def test_playlist_as_mp3_after_mp4_is_not_skipped(playlist, tmp_path):
    out = tmp_path / 'out'
    yt.download_youtube(playlist, output_dir=str(out))
    yt.download_youtube(playlist, output_dir=str(out), format_choice='mp3')
    assert len(list(out.glob('*.mp4'))) == len(list(out.glob('*.mp3'))) == 1


@pytest.mark.parametrize('force', [False, True])
def test_mp3_fallback_keeps_the_video_downloaded_earlier(playlist, tmp_path, force):
    """The server offers only a combined MP4, so mp3 falls back to format "best"."""
    url = playlist.replace('playlist.rss', 'good.mp4')
    out = tmp_path / 'out'
    yt.download_youtube(url, output_dir=str(out))
    video, = out.glob('*.mp4')
    before = (video.read_bytes(), video.stat().st_mtime_ns)
    yt.download_youtube(url, output_dir=str(out), format_choice='mp3', force_download=force)
    assert video.exists() and (video.read_bytes(), video.stat().st_mtime_ns) == before
    assert len(list(out.glob('*.mp3'))) == (0 if force else 1)


def test_forced_playlist_does_not_replace_finished_items_with_fallback_formats(playlist, tmp_path, capsys):
    """One missing item makes yt-dlp exit with 1, so the fallback strategies run too."""
    yt.download_youtube(playlist, output_dir=str(tmp_path / 'out'), force_download=True)
    output = capsys.readouterr().out
    assert 'Strategy 6/6' in output
    saves = [line for line in output.splitlines()
             if line.startswith('[download] Destination:') and '[good]' in line]
    assert len(saves) == 1
    # Forcing it again must still download it again.
    yt.download_youtube(playlist, output_dir=str(tmp_path / 'out'), force_download=True)
    assert '[download] Destination:' in capsys.readouterr().out
