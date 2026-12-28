"""Subtitles corrected by hand must survive another run of the tool."""
import pytest

import subtitle_workflow as sw
import youtube_downloader as yt

SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'helo world'}]


def _finalize(folder, translate_to=None):
    return yt._finalize_subtitle_files(str(folder / 'video.mp4'), SEGMENTS, 'helo world', 'en',
                                       translate_to, None, True, False, False)


def test_second_run_keeps_corrected_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(yt, '_translate_subtitle_texts', lambda texts, *a, **k: ['witaj swiecie'])
    assert _finalize(tmp_path, 'pl')
    assert not list(tmp_path.glob('*.bak*'))
    names = ['video_EN.srt', 'video_EN.vtt', 'video_EN.txt', 'video_PL.srt', 'video_PL.vtt', 'video_PL.txt']
    corrected = {}
    for name in names:
        path = tmp_path / name
        corrected[name] = path.read_text(encoding='utf-8').replace('helo', 'Hello,').replace('swiecie', 'świecie')
        path.write_text(corrected[name], encoding='utf-8')

    assert _finalize(tmp_path, 'pl')
    for name in names:
        assert (tmp_path / (name + '.bak')).read_text(encoding='utf-8') == corrected[name]
        assert (tmp_path / name).read_text(encoding='utf-8') != corrected[name]
    assert 'video_EN.srt.bak' in capsys.readouterr().out

    assert _finalize(tmp_path, 'pl')  # nothing new to keep
    assert len(list(tmp_path.glob('*.bak*'))) == len(names)


def test_older_backup_is_not_overwritten_or_repeated(tmp_path):
    path = tmp_path / 'a.srt'
    for text in ('first', 'generated', 'second', 'generated', 'first', 'generated'):
        path.write_text(text, encoding='utf-8')
        sw.save_output(str(path), 'generated')
    assert {p.name: p.read_text() for p in tmp_path.iterdir()} == {
        'a.srt': 'generated', 'a.srt.bak': 'first', 'a.srt.bak2': 'second'}


def test_other_encoding_and_line_endings(tmp_path):
    path = tmp_path / 'a.srt'
    path.write_bytes('żółw'.encode('cp1250'))
    sw.save_output(str(path), 'żółw\n')
    assert (tmp_path / 'a.srt.bak').read_bytes() == 'żółw'.encode('cp1250')
    path.write_bytes('żółw\r\n'.encode('utf-8'))
    sw.save_output(str(path), 'żółw\n')
    assert not (tmp_path / 'a.srt.bak2').exists()


def test_file_stays_when_backup_fails(tmp_path, monkeypatch):
    path = tmp_path / 'a.srt'
    path.write_text('corrected', encoding='utf-8')

    def full_disk(*args):
        raise OSError('No space left on device')
    monkeypatch.setattr(sw.shutil, 'copy2', full_disk)
    with pytest.raises(OSError):
        sw.save_output(str(path), 'generated')
    assert path.read_text(encoding='utf-8') == 'corrected'


def test_standalone_translation_keeps_corrected_output(tmp_path, monkeypatch):
    monkeypatch.setattr(yt, '_translate_subtitle_texts', lambda texts, *a, **k: ['witaj'])
    source = tmp_path / 'in.srt'
    source.write_text('1\n00:00:00,000 --> 00:00:01,000\nhello\n', encoding='utf-8')
    (tmp_path / 'in_PL.srt').write_text('moja wersja', encoding='utf-8')
    assert yt.translate_subtitle_file(str(source), 'pl')
    assert (tmp_path / 'in_PL.srt.bak').read_text(encoding='utf-8') == 'moja wersja'
