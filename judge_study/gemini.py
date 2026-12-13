"""Minimal Gemini REST client with an on-disk cache, retries and a pause between calls.

Every response is cached by (model, prompt, temperature, tag), so re-running a step never re-spends quota
and the exact judge outputs behind every number are kept in cache/responses.jsonl.
"""
import hashlib
import json
import random
import time
import urllib.error
import urllib.request

from . import config

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_cache = None
_last_call = 0.0


def _cache_path():
    config.CACHE.mkdir(exist_ok=True)
    return config.CACHE / "responses.jsonl"


def _load_cache():
    global _cache
    if _cache is None:
        _cache = {}
        p = _cache_path()
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                _cache[rec["key"]] = rec["response"]
    return _cache


def _key(model, prompt, temperature, tag):
    return hashlib.sha256(json.dumps([model, prompt, temperature, tag]).encode()).hexdigest()


def _http(model, prompt, temperature):
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }).encode()
    req = urllib.request.Request(URL.format(model=model), data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "x-goog-api-key": config.API_KEY})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 5:
                wait = min(60, 5 * 2 ** attempt)
                print(f"  gemini {e.code}, retrying in {wait}s")
                time.sleep(wait)
                continue
            raise RuntimeError(f"Gemini error {e.code}: {e.read().decode()[:500]}") from e
        except (TimeoutError, urllib.error.URLError, ConnectionError) as e:
            if attempt < 5:
                print(f"  gemini network error ({e.__class__.__name__}), retrying in 10s")
                time.sleep(10)
                continue
            raise RuntimeError(f"Gemini unreachable: {e}") from e
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"unexpected Gemini response: {json.dumps(data)[:500]}") from e


def _mock(prompt, tag):
    rng = random.Random(hashlib.md5((prompt + tag).encode()).hexdigest())
    if tag.startswith("judge-pair"):
        return json.dumps({"choice": rng.choice("AB"), "reason": "mock"})
    if tag.startswith("judge"):
        return json.dumps({"verdict": rng.choice(["PASS", "FAIL"]), "confidence": round(rng.random(), 2),
                           "reason": "mock"})
    return json.dumps({"files": {}, "explanation": "mock: no change"})


def generate_json(prompt, temperature=0.0, tag="", model=None):
    """Return (parsed_json, raw_text, model_used)."""
    global _last_call
    model = "mock" if config.MOCK else (model or config.MODEL)
    cache = _load_cache()
    k = _key(model, prompt, temperature, tag)
    if k in cache:
        raw = cache[k]
    else:
        if config.MOCK:
            raw = _mock(prompt, tag)
        else:
            if not config.API_KEY:
                raise SystemExit("Set GEMINI_API_KEY (from https://aistudio.google.com/apikey).")
            wait = config.SECONDS_BETWEEN_CALLS - (time.time() - _last_call)
            if wait > 0:
                time.sleep(wait)
            raw = _http(model, prompt, temperature)
            _last_call = time.time()
        cache[k] = raw
        with open(_cache_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"key": k, "model": model, "tag": tag, "temperature": temperature,
                                "response": raw}) + "\n")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = None
    return parsed, raw, model


def list_models():
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": config.API_KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return [m["name"].removeprefix("models/") for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]


def pick_model(names):
    """Newest stable Flash text model from the account's list (skips lite/preview/image/audio variants)."""
    import re
    bad = ("lite", "preview", "exp", "image", "tts", "audio", "live", "embedding", "thinking", "latest")
    ok = [n for n in names if "flash" in n and n.startswith("gemini-") and not any(b in n for b in bad)]
    def version(n):
        m = re.match(r"gemini-(\d+(?:\.\d+)?)", n)
        return float(m.group(1)) if m else 0.0
    return max(ok, key=lambda n: (version(n), -len(n))) if ok else None
