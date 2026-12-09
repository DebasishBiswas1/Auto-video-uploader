"""Free AI layer with automatic fallback.

Order (change with the LLM_CHAIN setting):
  1. Google Gemini (free tier, AI Studio key)      - also does Google Search + images
  2. Groq (free tier)                               - gpt-oss can browse the web
  3. OpenRouter free models (":free" / openrouter/free)
  4. GitHub Models (free OpenAI models, uses the workflow's own GITHUB_TOKEN)

When a model hits its limit (HTTP 429/413/quota) it is skipped for the rest of the run and the
next one in the chain takes over. Every step is logged to llm_log.json so you can see which
model did what. Nothing here costs money.
"""
import base64
import json
import re
import time

import jsonschema
import requests

import config

OPENAI_COMPAT = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "github": ("https://models.github.ai/inference", "GITHUB_TOKEN"),
}
# Models that can look at images (for the visual check)
VISION = ("gemini", "github:openai/gpt-4.1", "github:openai/gpt-4o")
# Models that can search the web while researching
SEARCH = ("gemini", "groq:openai/gpt-oss")


class AllModelsFailed(RuntimeError):
    pass


class Skip(Exception):
    """This model can't be used right now (limit reached, not found, too big...)."""


def _extract_json(text):
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", t, re.S)
    if m:
        t = m.group(1)
    else:
        a, b = t.find("{"), t.rfind("}")
        if a < 0 or b < 0:
            raise ValueError("no JSON object in reply")
        t = t[a:b + 1]
    t = re.sub(r",\s*([}\]])", r"\1", t)  # trailing commas, a common small-model slip
    return json.loads(t)


class LLM:
    def __init__(self):
        self.keys = {p: getattr(config, env) for p, (_, env) in OPENAI_COMPAT.items()}
        self.keys["gemini"] = config.GEMINI_API_KEY
        self.chain = [m for m in config.LLM_CHAIN if self.keys.get(m.split(":", 1)[0])]
        if not self.chain:
            raise SystemExit("No AI key found. Add GEMINI_API_KEY (and optionally GROQ_API_KEY, "
                             "OPENROUTER_API_KEY) as GitHub secrets.")
        self.dead = {}     # model -> reason
        self.log = []
        print(f"  [ai] model chain: {' -> '.join(self.chain)}")

    # ------------------------------------------------------------------ transport
    def _post(self, url, headers, body, timeout=300):
        for attempt in range(3):
            try:
                r = requests.post(url, headers=headers, json=body, timeout=timeout)
            except requests.RequestException as e:
                if attempt == 2:
                    raise Skip(f"network: {e}")
                time.sleep(5)
                continue
            if r.status_code == 200:
                return r.json()
            txt = r.text[:400]
            if r.status_code == 429 or "RESOURCE_EXHAUSTED" in txt:
                wait = float(r.headers.get("retry-after", "0") or 0)
                m = re.search(r'retryDelay"?\s*:\s*"?(\d+)', txt) or re.search(r"try again in ([\d.]+)s", txt)
                wait = wait or (float(m.group(1)) if m else 0)
                # per-minute limits: wait and retry; daily limits: give up on this model
                if 0 < wait <= 65 and attempt < 2 and "per day" not in txt.lower() and "PerDay" not in txt:
                    print(f"    rate limit, waiting {wait:.0f}s")
                    time.sleep(wait + 1)
                    continue
                raise Skip(f"limit reached ({r.status_code})")
            if r.status_code in (500, 502, 503, 504) and attempt < 2:
                time.sleep(8 * (attempt + 1))
                continue
            raise Skip(f"HTTP {r.status_code}: {txt}")
        raise Skip("gave up after retries")

    def _gemini(self, model, system, parts, max_tokens, json_mode, search):
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.9},
        }
        if json_mode and not search:
            body["generationConfig"]["responseMimeType"] = "application/json"
        if search:
            body["tools"] = [{"google_search": {}}]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        d = self._post(url, {"x-goog-api-key": self.keys["gemini"]}, body)
        cand = (d.get("candidates") or [{}])[0]
        text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", [])
                       if not p.get("thought"))
        if not text:
            raise Skip(f"empty reply ({cand.get('finishReason')})")
        if cand.get("finishReason") == "MAX_TOKENS":
            raise Skip("reply cut off (MAX_TOKENS)")
        sources = [{"url": c["web"].get("uri"), "title": c["web"].get("title", "")}
                   for c in (cand.get("groundingMetadata", {}).get("groundingChunks") or [])
                   if c.get("web")]
        return text, sources

    def _openai(self, provider, model, system, parts, max_tokens, json_mode, search):
        base, _ = OPENAI_COMPAT[provider]
        content = []
        for p in parts:
            if "text" in p:
                content.append({"type": "text", "text": p["text"]})
            else:
                d = p["inline_data"]
                content.append({"type": "image_url", "image_url": {
                    "url": f"data:{d['mime_type']};base64,{d['data']}"}})
        if all(c["type"] == "text" for c in content):
            content = "\n\n".join(c["text"] for c in content)
        body = {"model": model, "max_tokens": max_tokens, "temperature": 0.9,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": content}]}
        if json_mode and not search:
            body["response_format"] = {"type": "json_object"}
        if search:
            body["tools"] = [{"type": "browser_search"}]
        headers = {"Authorization": f"Bearer {self.keys[provider]}"}
        try:
            d = self._post(f"{base}/chat/completions", headers, body)
        except Skip as e:
            if "response_format" in body and "400" in str(e):
                body.pop("response_format")          # some free models don't support JSON mode
                d = self._post(f"{base}/chat/completions", headers, body)
            else:
                raise
        ch = (d.get("choices") or [{}])[0]
        text = (ch.get("message") or {}).get("content") or ""
        if not text:
            raise Skip("empty reply")
        if ch.get("finish_reason") == "length":
            raise Skip("reply cut off (length)")
        return text, []

    def _call(self, model, system, parts, max_tokens, json_mode=False, search=False):
        provider, name = model.split(":", 1)
        if provider == "gemini":
            return self._gemini(name, system, parts, max_tokens, json_mode, search)
        return self._openai(provider, name, system, parts, max_tokens, json_mode, search)

    # ------------------------------------------------------------------ public
    def _run(self, label, fn, models):
        last = None
        for model in models:
            if model in self.dead:
                continue
            t0 = time.time()
            try:
                out = fn(model)
                self.log.append({"step": label, "model": model, "ok": True,
                                 "sec": round(time.time() - t0, 1)})
                print(f"  [ai] {label}: {model} ({time.time() - t0:.0f}s)")
                return out
            except Skip as e:
                last = str(e)
                reason = str(e)
                self.log.append({"step": label, "model": model, "ok": False, "error": reason[:200]})
                print(f"  [ai] {label}: {model} failed -> {reason[:120]}")
                # limits, missing models and auth errors: don't try this model again today
                if any(k in reason for k in ("limit", "HTTP 404", "HTTP 401", "HTTP 403")):
                    self.dead[model] = reason
            except (ValueError, jsonschema.ValidationError) as e:
                last = str(e)
                self.log.append({"step": label, "model": model, "ok": False, "error": last[:200]})
                print(f"  [ai] {label}: {model} gave unusable output -> {last[:120]}")
        raise AllModelsFailed(f"{label}: every model failed (last error: {last})")

    def json(self, label, system, prompt, schema, max_tokens=8000, images=None, fix=None):
        """Ask for JSON matching `schema`. A model whose JSON is invalid gets one repair try.
        `fix(data)` may clean the data before validation."""
        sys_full = (system + "\n\nReply with ONE JSON object only (no markdown, no comments) "
                    "that matches this JSON schema:\n" + json.dumps(schema, separators=(",", ":")))
        parts = [{"text": prompt}]
        for img in images or []:
            parts.append({"inline_data": {"mime_type": "image/jpeg",
                                          "data": base64.b64encode(img).decode()}})
        models = [m for m in self.chain if not images or m.startswith(VISION)]

        def attempt(model):
            text, _ = self._call(model, sys_full, parts, max_tokens, json_mode=True)
            try:
                data = _extract_json(text)
                if fix:
                    data = fix(data)
                jsonschema.validate(data, schema)
                return data
            except (ValueError, jsonschema.ValidationError) as e:
                msg = getattr(e, "message", str(e))[:300]
                repair = parts + [{"text": f"Your previous reply was invalid: {msg}\n"
                                           f"Previous reply:\n{text[:6000]}\n\nSend the corrected JSON."}]
                text2, _ = self._call(model, sys_full, repair, max_tokens, json_mode=True)
                data = _extract_json(text2)
                if fix:
                    data = fix(data)
                jsonschema.validate(data, schema)
                return data
        return self._run(label, attempt, models)

    def text(self, label, system, prompt, max_tokens=8000, check=None):
        """Plain text reply. `check(text)` raises ValueError if the reply is unusable."""
        def attempt(model):
            text, _ = self._call(model, system, [{"text": prompt}], max_tokens)
            return check(text) if check else text
        return self._run(label, attempt, self.chain)

    def research(self, label, system, prompt, max_tokens=8000):
        """Web-grounded answer. Models without web access are used last, as a fallback."""
        with_search = [m for m in self.chain if m.startswith(SEARCH)]
        without = [m for m in self.chain if m not in with_search]

        def attempt(model):
            search = model in with_search
            text, sources = self._call(model, system, [{"text": prompt}], max_tokens, search=search)
            data = _extract_json(text)
            data["web_checked"] = search
            data["grounding"] = sources
            return data
        return self._run(label, attempt, with_search + without)
