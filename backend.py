"""Unified word/phrase lookup backend using Python stdlib only."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from config import AppConfig
from mdx_engine import MdxHit, query_mdx

CHINESE_RE = re.compile(r"[\u4e00-\u9fff]")
URL_RE = re.compile(r"^(https?://|www\.)", re.IGNORECASE)
SINGLE_EN_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z'\-]*$")

SYSTEM_PROMPT = """你是一个简洁、精准的中英双向词典助手。
- 如果输入是英文单词或词组：给出音标（单词才给）、词性、核心中文释义、1-2个常见搭配或用法注意点，以及1句简短自然的例句（附中文）。
- 如果输入是英文短句：给出自然中文翻译，并简要拆解其中 1-2 个关键表达。
- 如果输入是中文词/短语/短句：给出 2-3 个地道英文表达（标注语气/语境差异），以及 1 句简短例句。
输出要求：纯文本、克制精炼、不寒暄、不用多余 Emoji。"""


@dataclass
class LookupResult:
    query: str
    direction: str  # "EN → ZH" | "ZH → EN"
    engine: str  # "FREE" | "GEMINI" | "OPENAI" | "MDX" | "FREE (FALLBACK)"
    phonetic: str
    content: str
    elapsed_ms: int
    error: str = ""
    html: str = ""
    mdx_hits: list[MdxHit] = field(default_factory=list)


def detect_direction(text: str) -> str:
    return "ZH → EN" if CHINESE_RE.search(text) else "EN → ZH"


def is_ignorable_clipboard(text: str, max_len: int) -> bool:
    stripped = text.strip()
    if not stripped or len(stripped) > max_len:
        return True
    if URL_RE.match(stripped):
        return True
    if "\n" in stripped and len(stripped.splitlines()) > 3:
        return True
    # Skip pure numbers / punctuation
    if not re.search(r"[A-Za-z\u4e00-\u9fff]", stripped):
        return True
    return False


def _build_opener(proxy_url: str) -> urllib.request.OpenerDirector:
    proxy = proxy_url.strip()
    if proxy:
        handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        return urllib.request.build_opener(handler)
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict | None = None,
    proxy_url: str = "",
    timeout: int = 15,
) -> dict | list:
    data = None
    req_headers = {"User-Agent": "WordLens/1.0"}
    if headers:
        req_headers.update(headers)
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    opener = _build_opener(proxy_url)
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _lookup_free(query: str, direction: str, cfg: AppConfig) -> tuple[str, str]:
    proxy = cfg.proxy_url if cfg.use_proxy_for_free else ""
    phonetic = ""
    parts: list[str] = []

    if direction == "EN → ZH" and SINGLE_EN_WORD_RE.match(query):
        # 1. Free Dictionary API for phonetic, definitions, examples
        encoded = urllib.parse.quote(query.lower())
        try:
            dict_data = _http_json(
                f"https://api.dictionaryapi.dev/api/v2/entries/en/{encoded}",
                proxy_url=proxy,
                timeout=min(cfg.timeout_sec, 10),
            )
            if isinstance(dict_data, list) and dict_data:
                entry = dict_data[0]
                phonetic = entry.get("phonetic", "") or ""
                if not phonetic:
                    for ph in entry.get("phonetics", []):
                        if ph.get("text"):
                            phonetic = ph["text"]
                            break
                for meaning in entry.get("meanings", [])[:3]:
                    pos = meaning.get("partOfSpeech", "")
                    defs = meaning.get("definitions", [])[:2]
                    if not defs:
                        continue
                    parts.append(f"[{pos}]")
                    for d in defs:
                        definition = d.get("definition", "").strip()
                        if definition:
                            parts.append(f"  · {definition}")
                        example = d.get("example", "").strip()
                        if example:
                            parts.append(f"    例: {example}")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
            pass

    # 2. MyMemory translation (bidirectional)
    langpair = "zh-CN|en-US" if direction == "ZH → EN" else "en-US|zh-CN"
    encoded_q = urllib.parse.quote(query)
    trans_text = ""
    alt_matches: list[str] = []
    try:
        mm = _http_json(
            f"https://api.mymemory.translated.net/get?q={encoded_q}&langpair={urllib.parse.quote(langpair)}",
            proxy_url=proxy,
            timeout=cfg.timeout_sec,
        )
        if isinstance(mm, dict):
            trans_text = (
                mm.get("responseData", {}).get("translatedText", "") or ""
            ).strip()
            seen = {trans_text.lower()}
            for m in mm.get("matches", [])[:4]:
                seg = (m.get("translation") or "").strip()
                if seg and seg.lower() not in seen:
                    seen.add(seg.lower())
                    alt_matches.append(seg)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
        if not parts:
            raise RuntimeError(f"免费接口请求失败: {exc}") from exc

    lines: list[str] = []
    if trans_text:
        lines.append(f"释义：{trans_text}")
    if alt_matches:
        lines.append(f"近义参考：{' / '.join(alt_matches[:3])}")
    if parts:
        lines.append("")
        lines.append("英英释义：")
        lines.extend(parts)

    if not lines:
        raise RuntimeError("未查到有效结果")

    return phonetic, "\n".join(lines).strip()


def _lookup_gemini(query: str, cfg: AppConfig) -> str:
    key = cfg.gemini_api_key.strip()
    if not key:
        raise RuntimeError("未配置 Gemini API Key")
    model = cfg.gemini_model.strip() or "gemini-2.5-flash"
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(key)}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": query}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 500},
    }
    proxy = cfg.proxy_url if cfg.use_proxy_for_gemini else ""
    data = _http_json(
        url,
        method="POST",
        payload=payload,
        proxy_url=proxy,
        timeout=cfg.timeout_sec,
    )
    candidates = data.get("candidates", []) if isinstance(data, dict) else []
    if not candidates:
        raise RuntimeError("Gemini 未返回内容")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("Gemini 返回为空")
    return text


def _lookup_openai(query: str, cfg: AppConfig) -> str:
    key = cfg.openai_api_key.strip()
    if not key:
        raise RuntimeError("未配置 OpenAI 兼容接口 API Key")
    base = (cfg.openai_base_url.strip() or "https://api.deepseek.com/v1").rstrip("/")
    if not base.endswith("/chat/completions"):
        url = f"{base}/chat/completions"
    else:
        url = base
    model = cfg.openai_model.strip() or "deepseek-chat"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ],
        "temperature": 0.2,
        "max_tokens": 500,
    }
    proxy = cfg.proxy_url if cfg.use_proxy_for_openai else ""
    data = _http_json(
        url,
        method="POST",
        headers={"Authorization": f"Bearer {key}"},
        payload=payload,
        proxy_url=proxy,
        timeout=cfg.timeout_sec,
    )
    choices = data.get("choices", []) if isinstance(data, dict) else []
    if not choices:
        raise RuntimeError("接口未返回内容")
    text = (choices[0].get("message", {}).get("content") or "").strip()
    if not text:
        raise RuntimeError("接口返回为空")
    return text


def lookup(raw_query: str, cfg: AppConfig) -> LookupResult:
    query = raw_query.strip()
    direction = detect_direction(query)
    start = time.monotonic()

    if not query:
        return LookupResult(query, direction, cfg.provider.upper(), "", "", 0, "输入为空")

    provider = cfg.provider
    try:
        if provider == "mdx":
            hits = query_mdx(query, cfg.mdx_dir)
            if not hits:
                raise RuntimeError("本地 MDX 词典未收录该词条")
            first = hits[0]
            return LookupResult(
                query,
                direction,
                f"MDX ({len(hits)})",
                "",
                first.text,
                int((time.monotonic() - start) * 1000),
                html=first.html,
                mdx_hits=hits,
            )
        if provider == "gemini":
            content = _lookup_gemini(query, cfg)
            return LookupResult(
                query, direction, "GEMINI", "", content, int((time.monotonic() - start) * 1000)
            )
        if provider == "openai":
            content = _lookup_openai(query, cfg)
            return LookupResult(
                query, direction, "OPENAI", "", content, int((time.monotonic() - start) * 1000)
            )
        phonetic, content = _lookup_free(query, direction, cfg)
        return LookupResult(
            query, direction, "FREE", phonetic, content, int((time.monotonic() - start) * 1000)
        )
    except Exception as exc:
        if provider != "free" and cfg.fallback_to_free:
            try:
                phonetic, content = _lookup_free(query, direction, cfg)
                note = f"[AI 接口失败，已切免 Key 兜底：{exc}]\n\n{content}"
                return LookupResult(
                    query,
                    direction,
                    "FREE (FALLBACK)",
                    phonetic,
                    note,
                    int((time.monotonic() - start) * 1000),
                )
            except Exception as fb_exc:
                err_msg = f"AI 失败 ({exc})；兜底失败 ({fb_exc})"
        else:
            err_msg = str(exc)
        return LookupResult(
            query,
            direction,
            provider.upper(),
            "",
            "",
            int((time.monotonic() - start) * 1000),
            error=err_msg,
        )
