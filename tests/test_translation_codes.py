"""Language codes and response shapes seen in real translations."""
import sys
import types

import pytest

import youtube_downloader as yt

# What deep-translator 1.11.4 accepts, limited to the codes used here (case-sensitive).
SUPPORTED = {'auto', 'en', 'pl', 'pt', 'ja', 'no', 'tl', 'iw', 'jw', 'zh-CN', 'zh-TW'}


class FakeGoogle:
    def __init__(self, source, target):
        if source not in SUPPORTED or target not in SUPPORTED:
            raise ValueError('LanguageNotSupportedException')
        self.pair = f'{source}>{target}'

    def translate(self, text):
        return self.pair


@pytest.mark.parametrize('source, target, expected', [
    ('zh', 'pl', 'zh-CN>pl'),     # the code Whisper and Qwen report for Chinese
    ('yue', 'pl', 'auto>pl'),     # Cantonese, unknown to deep-translator
    ('he', 'en', 'iw>en'),
    ('en', 'zh', 'en>zh-CN'),
    ('en', 'zh-tw', 'en>zh-TW'),
    ('EN', 'PL', 'en>pl'),
    ('en', 'pt-BR', 'en>pt'),     # suggested by our own error message
    (None, 'pl', 'auto>pl'),
])
def test_google_gets_codes_it_knows(monkeypatch, source, target, expected):
    monkeypatch.setitem(sys.modules, 'deep_translator', types.SimpleNamespace(GoogleTranslator=FakeGoogle))
    # The timed transport replaces the library call in some versions of the tool.
    monkeypatch.setitem(sys.modules, 'google_translation', types.SimpleNamespace(
        translate_text=lambda text, to, src='auto': FakeGoogle(src, to).translate(text)))
    assert yt.translate_texts(['hello'], target, source) == [expected]


def test_every_listed_code_is_accepted_by_the_real_library():
    translator = pytest.importorskip('deep_translator').GoogleTranslator
    for code in yt.GOOGLE_LANGUAGE_CODES.values():
        translator(source='auto', target=code)


@pytest.mark.parametrize('raw', ['[{"translation": "ala"}]', '[["ala"]]'])
def test_gemini_objects_are_not_written_as_subtitles(raw):
    assert yt.parse_gemini_translation(raw, 1) is None
