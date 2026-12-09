#!/usr/bin/env python3
"""Transcription via the Groq API (Whisper) for the SIGMA CUT desktop build.

Replaces the local faster-whisper venv used by the hosted version:
- audio is extracted from the video with ffmpeg and split into ~10-minute
  mp3 chunks (64 kbps mono -> ~4.8 MB each, safely under Groq's 25 MB cap)
- each chunk is POSTed to Groq's OpenAI-compatible transcription endpoint
  with response_format=verbose_json (segment + word timestamps)
- the user's own Groq API keys are used, rotating to the next key on
  HTTP 429 (rate limit) or 401 (bad key)
- chunk results are merged with correct time offsets into the same
  transcript format the pipeline has always used:
  {'language', 'duration', 'segments': [{start, end, text, avg_logprob,
   words: [{start, end, word}]}]}
"""
import os
import subprocess

import requests

import settings as settings_mod
from paths import bin_path

GROQ_URL = 'https://api.groq.com/openai/v1/audio/transcriptions'
MODEL = 'whisper-large-v3-turbo'
CHUNK_SECONDS = 600  # 10 minutes of 64 kbps mp3 ~= 4.8 MB

NO_KEY_MESSAGE = ('No Groq API key saved. Open Settings and add a free Groq '
                  'API key to start clipping - you can get one free at '
                  'groq.com (Console -> API Keys).')

_key_cursor = 0  # index of the key to try first (rotates after each success)


class NoGroqKeyError(Exception):
    pass


class GroqError(Exception):
    pass


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _probe_duration(path):
    r = _run([bin_path('ffprobe'), '-v', 'error', '-show_entries',
              'format=duration', '-of', 'csv=p=0', path])
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def extract_chunks(src, workdir, total_dur):
    """Split the source audio into mp3 chunks; returns [(path, offset), ...]."""
    ffmpeg = bin_path('ffmpeg')
    chunks = []
    n = int(total_dur // CHUNK_SECONDS) + (1 if total_dur % CHUNK_SECONDS else 0)
    for i in range(max(1, n)):
        offset = i * CHUNK_SECONDS
        out = os.path.join(workdir, f'audio_chunk{i:02d}.mp3')
        r = _run([ffmpeg, '-y', '-v', 'error', '-ss', str(offset), '-i', src,
                  '-t', str(CHUNK_SECONDS), '-vn', '-ac', '1', '-ar', '16000',
                  '-b:a', '64k', out])
        if r.returncode != 0 or not os.path.exists(out) or os.path.getsize(out) == 0:
            if i == 0:
                raise GroqError('Audio extraction failed.')
            break
        chunks.append((out, float(offset)))
    return chunks


def _ordered_keys():
    global _key_cursor
    keys = settings_mod.get_keys()
    if not keys:
        return []
    start = _key_cursor % len(keys)
    return keys[start:] + keys[:start]


def _post_chunk(path, lang):
    """POST one chunk, rotating keys on 429/401. Returns parsed JSON."""
    global _key_cursor
    keys = _ordered_keys()
    if not keys:
        raise NoGroqKeyError(NO_KEY_MESSAGE)
    last_err = None
    for attempt, key in enumerate(keys):
        data = {'model': MODEL, 'response_format': 'verbose_json',
                'timestamp_granularities[]': ['word', 'segment']}
        if lang and lang != 'auto':
            data['language'] = lang
        try:
            with open(path, 'rb') as fh:
                resp = requests.post(
                    GROQ_URL, headers={'Authorization': 'Bearer ' + key},
                    files={'file': (os.path.basename(path), fh, 'audio/mpeg')},
                    data=data, timeout=900)
        except requests.RequestException as e:
            raise GroqError(f'Could not reach Groq (network error): {e}')
        if resp.status_code == 200:
            all_keys = settings_mod.get_keys()
            if key in all_keys:
                _key_cursor = all_keys.index(key)
            return resp.json()
        if resp.status_code in (429, 401, 403):
            last_err = resp.status_code
            continue  # try the next saved key
        snippet = ''
        try:
            snippet = (resp.json().get('error') or {}).get('message', '')[:200]
        except Exception:
            snippet = resp.text[:200]
        raise GroqError(f'Groq transcription failed (HTTP {resp.status_code}): {snippet}')
    if last_err == 429:
        raise GroqError('All saved Groq API keys are rate-limited right now. '
                        'Wait a minute and try again, or add another free key '
                        'in Settings.')
    raise GroqError('Groq rejected the saved API key(s) as invalid. Please '
                    'check your key in Settings and try again.')


def _assign_words(segments, words):
    """Attach word timestamps to their segments (both already offset)."""
    words = sorted(words, key=lambda w: w['start'])
    wi = 0
    for seg in segments:
        seg_words = []
        while wi < len(words) and words[wi]['start'] < seg['end'] - 0.01:
            seg_words.append(words[wi])
            wi += 1
        if not seg_words:
            # Fallback: spread the segment's text evenly across its span so
            # captions still work if word timestamps were not returned.
            tokens = seg['text'].split()
            if tokens:
                step = (seg['end'] - seg['start']) / len(tokens)
                seg_words = [{'start': round(seg['start'] + i * step, 2),
                              'end': round(seg['start'] + (i + 1) * step, 2),
                              'word': t} for i, t in enumerate(tokens)]
        seg['words'] = seg_words
    return segments


def transcribe(src, workdir, lang='auto', progress_cb=None):
    """Transcribe a video/audio file via Groq. Returns the transcript dict."""
    if not settings_mod.get_keys():
        raise NoGroqKeyError(NO_KEY_MESSAGE)
    total = _probe_duration(src)
    if total <= 0:
        raise GroqError('Could not read the video file.')
    chunks = extract_chunks(src, workdir, total)
    merged_segments, merged_words = [], []
    language, duration = None, 0.0
    for i, (path, offset) in enumerate(chunks):
        resp = _post_chunk(path, lang)
        language = resp.get('language') or language
        duration = offset + float(resp.get('duration') or 0)
        for s in resp.get('segments') or []:
            merged_segments.append({
                'start': round(float(s['start']) + offset, 2),
                'end': round(float(s['end']) + offset, 2),
                'text': (s.get('text') or '').strip(),
                'avg_logprob': round(float(s.get('avg_logprob') or -0.5), 3),
            })
        for w in resp.get('words') or []:
            merged_words.append({
                'start': round(float(w['start']) + offset, 2),
                'end': round(float(w['end']) + offset, 2),
                'word': w.get('word') or '',
            })
        if progress_cb:
            progress_cb((i + 1) / len(chunks))
    merged_segments = _assign_words(merged_segments, merged_words)
    return {'language': language or (lang if lang != 'auto' else 'en'),
            'duration': round(duration or total, 1),
            'segments': merged_segments}
