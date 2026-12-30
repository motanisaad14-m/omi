"""Groq self-hosted route: LLM provider/profile + Whisper batch STT selection."""

import os

os.environ.setdefault('ENCRYPTION_SECRET', 'test-secret-for-unit-tests-only-32chars!!')

from config.prerecorded_stt import PrerecordedSTTService, provider_for_model_token, required_env_for_model_config
from config.stt_provider_policy import GROQ_PROVIDER, STTServingSurface, provider_is_enabled
from utils.llm.model_config import MODEL_QOS_PROFILES
from utils.llm.providers import GROQ_OPENAI_BASE_URL, OPENAI_COMPATIBLE_PROVIDERS, groq_default_model
from utils.stt.pre_recorded import get_prerecorded_service, groq_batch_words


def test_groq_llm_provider_registered():
    cfg = OPENAI_COMPATIBLE_PROVIDERS['groq']
    assert cfg.api_key_env == 'GROQ_API_KEY'
    assert cfg.base_url == GROQ_OPENAI_BASE_URL == 'https://api.groq.com/openai/v1'
    assert groq_default_model()


def test_groq_qos_profile_routes_features_to_groq():
    profile = MODEL_QOS_PROFILES['groq']
    assert profile['conv_structure'][1] == 'groq'
    assert profile['memories'][1] == 'groq'
    assert profile['chat_agent'][1] == 'groq'
    # Perplexity-only web search is not silently moved to Groq.
    assert profile['web_search'][1] == 'perplexity'


def test_groq_stt_policy_batch_only(monkeypatch):
    assert provider_is_enabled(GROQ_PROVIDER, STTServingSurface.PRERECORDED)
    assert not provider_is_enabled(GROQ_PROVIDER, STTServingSurface.STREAMING)
    assert provider_for_model_token('groq-whisper') == PrerecordedSTTService.GROQ
    assert provider_for_model_token('whisper-large-v3-turbo') == PrerecordedSTTService.GROQ
    assert 'GROQ_API_KEY' in required_env_for_model_config('groq-whisper')


def test_groq_stt_selection_hindi_and_multi(monkeypatch):
    monkeypatch.setenv('STT_PRERECORDED_MODEL', 'groq-whisper')
    assert get_prerecorded_service('hi') == ('groq', 'hi', 'whisper-large-v3-turbo')
    assert get_prerecorded_service('multi') == ('groq', 'multi', 'whisper-large-v3-turbo')
    monkeypatch.setenv('STT_PRERECORDED_MODEL', 'whisper-large-v3')
    assert get_prerecorded_service('en') == ('groq', 'en', 'whisper-large-v3')


def test_groq_batch_words_parse():
    result = {
        'text': 'namaste duniya',
        'language': 'hindi',
        'duration': 1.5,
        'words': [
            {'word': 'namaste', 'start': 0.0, 'end': 0.7},
            {'word': 'duniya', 'start': 0.8, 'end': 1.5},
        ],
        'segments': [],
    }
    words, lang = groq_batch_words(result, True, 'hi')
    assert [w['text'] for w in words] == ['namaste', 'duniya']
    assert words[0]['timestamp'] == [0.0, 0.7]
    assert words[0]['speaker'] == 'SPEAKER_00'
    # Groq reports a language name; normalized fallback keeps the hint.
    assert lang in {'hi', 'hindi'}
