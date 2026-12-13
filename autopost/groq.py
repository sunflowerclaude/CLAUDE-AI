"""Speech-to-text (word timestamps) and text generation via Groq's API."""
import json
import os
import time

import requests

BASE = "https://api.groq.com/openai/v1"


def _headers():
    # In GitHub Actions the key comes from the GROQ_API_KEY secret.
    return {"Authorization": f"Bearer {os.environ.get('GROQ_API_KEY', 'injected-by-proxy')}"}


def _post(url, **kw):
    for attempt in range(4):
        r = requests.post(url, headers=_headers(), timeout=300, **kw)
        if r.status_code in (429, 500, 502, 503) and attempt < 3:
            time.sleep(2 ** attempt * 3)
            continue
        r.raise_for_status()
        return r.json()


def transcribe(audio_path, model="whisper-large-v3-turbo"):
    """Return {'text', 'language', 'words': [{'word','start','end'}]}."""
    with open(audio_path, "rb") as f:
        fields = [("model", model), ("response_format", "verbose_json"),
                  ("timestamp_granularities[]", "word"), ("timestamp_granularities[]", "segment")]
        data = _post(f"{BASE}/audio/transcriptions", data=fields, files={"file": f})
    words = [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w["end"])}
             for w in data.get("words", []) if w["word"].strip()]
    return {"text": data.get("text", "").strip(), "language": data.get("language"), "words": words}


def chat_json(system, user, model="openai/gpt-oss-120b"):
    data = _post(f"{BASE}/chat/completions", json={
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
        "temperature": 0.8,
    })
    return json.loads(data["choices"][0]["message"]["content"])
