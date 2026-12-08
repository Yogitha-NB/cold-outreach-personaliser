"""Groq call, prompt assembly, JSON parsing and post-processing."""
from __future__ import annotations

import json
import os
import random
import re
from typing import Optional

import groq
from dotenv import load_dotenv

from prompts import BANNED_PHRASES, SYSTEM_PROMPT, build_user_prompt, email_word_limits
from utils import describe_error, is_retryable, retry_with_backoff, word_count

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"  # Groq's recommended replacement for llama-3.3-70b-versatile
FAST_MODEL = "openai/gpt-oss-20b"      # faster, lighter fallback
ALT_MODEL = "qwen/qwen3.6-27b"         # alternative replacement
# Retired by Groq (llama 3.x on 2026-08-16). Never sent to the API.
DEPRECATED_MODELS = {
    "llama-3.3-70b-versatile", "llama-3.1-8b-instant",
    "qwen/qwen3-32b", "meta-llama/llama-4-scout-17b-16e-instruct",
}
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]")


DEFAULT_CLAUDE_MODEL = "claude-sonnet-5-5"
CLAUDE_FAST_MODEL = "claude-haiku-5-5"
PROVIDERS = {"groq": "Groq (free tier)", "anthropic": "Claude API (Anthropic)"}
KEY_NAMES = {"groq": "GROQ_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


class OutreachError(Exception):
    """Raised when generation fails for a reason the user should see."""


# ---------- configuration ----------
def _secret(name: str) -> Optional[str]:
    """Read from env first, then st.secrets (Streamlit Community Cloud)."""
    value = os.getenv(name)
    if value:
        return value.strip()
    try:
        import streamlit as st
        return str(st.secrets[name]).strip()
    except Exception:  # no secrets file / key missing
        return None


def get_api_key(provider: Optional[str] = None) -> Optional[str]:
    """Return the API key for the provider from .env/environment/st.secrets, or None."""
    key = _secret(KEY_NAMES[provider or get_provider()])
    return key if key and key != "your_key_here" else None


def get_provider() -> str:
    """LLM_PROVIDER if set; else Claude if only an Anthropic key exists; else Groq."""
    chosen = (_secret("LLM_PROVIDER") or "").lower()
    if chosen in PROVIDERS:
        return chosen
    if not get_api_key("groq") and get_api_key("anthropic"):
        return "anthropic"
    return "groq"


def configured_model_deprecated() -> Optional[str]:
    """Return the configured GROQ_MODEL if it is a retired model, else None."""
    configured = _secret("GROQ_MODEL")
    return configured if configured in DEPRECATED_MODELS else None


def get_default_model(provider: Optional[str] = None) -> str:
    """Default model for the provider (GROQ_MODEL / ANTHROPIC_MODEL if set and valid)."""
    if (provider or get_provider()) == "anthropic":
        return _secret("ANTHROPIC_MODEL") or DEFAULT_CLAUDE_MODEL
    configured = _secret("GROQ_MODEL")
    return configured if configured and configured not in DEPRECATED_MODELS else DEFAULT_MODEL


def model_options(provider: str) -> list[str]:
    """Models offered in the sidebar for a provider (configured default first)."""
    extra = [CLAUDE_FAST_MODEL] if provider == "anthropic" else [FAST_MODEL, ALT_MODEL]
    base = DEFAULT_CLAUDE_MODEL if provider == "anthropic" else DEFAULT_MODEL
    return list(dict.fromkeys([get_default_model(provider), base, *extra]))


def make_client(provider: str, api_key: str):
    """Create the SDK client for the provider."""
    if provider == "anthropic":
        import anthropic
        return anthropic.Anthropic(api_key=api_key)
    return groq.Groq(api_key=api_key)


# ---------- pure helpers ----------
def normalize_result(data: dict) -> dict:
    """Coerce a parsed dict into the expected shape. Raises ValueError if no email."""
    email = str(data.get("email", "") or "").strip()
    if not email:
        raise ValueError("Model response had no 'email' field.")
    alts = data.get("alt_subjects", [])
    if isinstance(alts, str):
        alts = [alts]
    alts = [str(a).strip() for a in (alts or []) if str(a).strip()][:2]
    return {
        "subject": str(data.get("subject", "") or "").strip(),
        "alt_subjects": alts,
        "email": email,
        "follow_up": str(data.get("follow_up", "") or "").strip(),
    }


def parse_json_response(text: str) -> dict:
    """Parse model output into a normalized dict. Handles code fences and surrounding prose."""
    if not text or not text.strip():
        raise ValueError("Empty model response.")
    raw = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # some models emit reasoning tags
    unfenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    candidates = [raw, unfenced]
    match = re.search(r"\{.*\}", raw, re.S)
    if match:
        candidates.append(match.group(0))
    for cand in candidates:
        try:
            data = json.loads(cand, strict=False)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return normalize_result(data)
    raise ValueError("Could not parse JSON from model response.")


def find_banned_phrases(text: str) -> list[str]:
    """Return banned phrases found in text (case-insensitive, curly apostrophes normalised)."""
    low = text.lower().replace("\u2019", "'")
    return [p for p in BANNED_PHRASES if p in low]


def clean_text(text: str) -> str:
    """Remove em/en dashes, emojis and exclamation marks."""
    t = re.sub(r"\s*[\u2014\u2013]\s*", ", ", text)
    t = EMOJI_RE.sub("", t)
    t = re.sub(r"([?.])!+", r"\1", t)
    t = re.sub(r"!+", ".", t)
    t = re.sub(r",\s*,", ",", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t.strip()


def remove_banned_sentences(text: str) -> str:
    """Drop any sentence containing a banned phrase (last-resort cleanup)."""
    lines = []
    for line in text.split("\n"):
        sentences = re.split(r"(?<=[.!?])\s+", line)
        kept = [s for s in sentences if not find_banned_phrases(s)]
        lines.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def clean_result(result: dict) -> dict:
    """Apply clean_text to every text field."""
    return {
        "subject": clean_text(result["subject"]),
        "alt_subjects": [clean_text(a) for a in result["alt_subjects"]],
        "email": clean_text(result["email"]),
        "follow_up": clean_text(result["follow_up"]),
    }


def find_issues(result: dict, tone: str, tolerance: int = 10) -> list[str]:
    """Issues worth an automatic retry: banned phrases or email far outside the word range."""
    issues = []
    joined = " ".join([result["subject"], *result["alt_subjects"], result["email"], result["follow_up"]])
    banned = find_banned_phrases(joined)
    if banned:
        issues.append("Remove these banned phrases entirely: " + ", ".join(banned) + ".")
    lo, hi = email_word_limits(tone)
    n = word_count(result["email"])
    if n > hi + tolerance or n < lo - tolerance:
        issues.append(f"The email is {n} words. It must be {lo}-{hi} words.")
    return issues


# ---------- Groq call ----------
def _is_json_validate_error(exc: BaseException) -> bool:
    """True for Groq's 400 'json_validate_failed' error."""
    return isinstance(exc, groq.BadRequestError) and "json_validate_failed" in str(exc)


def failed_generation_text(exc: BaseException) -> str:
    """Extract the model's raw text from a json_validate_failed error body ('' if absent)."""
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error", body)
        if isinstance(err, dict):
            return str(err.get("failed_generation") or "")
    return ""


_NO_JSON_MODE: set[str] = set()  # models where Groq's JSON mode failed; skip it afterwards


def _failed_generation(exc: BaseException) -> str:
    """Extract 'failed_generation' text from a Groq 400 error body, if any."""
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error", body)
        if isinstance(err, dict):
            return str(err.get("failed_generation") or "")
    return ""


def _complete_groq(client, messages: list[dict], model: str, temperature: float,
                   seed: Optional[int], max_retries: int, base_delay: float) -> str:
    """One Groq chat completion with backoff on 429/5xx/connection errors.

    Uses Groq JSON mode. If Groq answers 400 json_validate_failed, salvage any partial output,
    otherwise retry once without JSON mode (the prompt still demands JSON; the parser is lenient).
    """
    kwargs = dict(model=model, messages=messages, temperature=temperature, max_tokens=2500)
    if model not in _NO_JSON_MODE:
        kwargs["response_format"] = {"type": "json_object"}
    if model.startswith("openai/gpt-oss"):
        kwargs["extra_body"] = {"reasoning_effort": "low"}  # fast, leaves tokens for the answer
    if seed is not None:
        kwargs["seed"] = seed

    def run(kw: dict) -> str:
        resp = retry_with_backoff(lambda: client.chat.completions.create(**kw),
                                  max_retries=max_retries, base_delay=base_delay,
                                  should_retry=is_retryable)
        return resp.choices[0].message.content or ""

    try:
        return run(kwargs)
    except groq.BadRequestError as exc:
        if "json_validate_failed" not in str(exc):
            raise OutreachError(describe_error(exc)) from exc
        partial = _failed_generation(exc)
        if partial.strip():
            try:
                parse_json_response(partial)
                return partial  # usable output hidden inside the error
            except ValueError:
                pass
        _NO_JSON_MODE.add(model)
        kwargs.pop("response_format", None)
        try:
            return run(kwargs)
        except Exception as exc2:  # noqa: BLE001
            raise OutreachError(describe_error(exc2)) from exc2
    except Exception as exc:  # noqa: BLE001
        raise OutreachError(describe_error(exc)) from exc


def _complete_anthropic(client, messages: list[dict], model: str, temperature: float,
                        max_retries: int, base_delay: float) -> str:
    """One Claude Messages API call with backoff. The prompt demands strict JSON; the parser is lenient."""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    convo = [m for m in messages if m["role"] != "system"]

    def call():
        return client.messages.create(model=model, max_tokens=1500, system=system,
                                      temperature=temperature, messages=convo)

    try:
        resp = retry_with_backoff(call, max_retries=max_retries, base_delay=base_delay,
                                  should_retry=is_retryable)
    except Exception as exc:  # noqa: BLE001
        raise OutreachError(describe_error(exc)) from exc
    return "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")


def _complete(client, messages: list[dict], model: str, temperature: float,
              seed: Optional[int], max_retries: int, base_delay: float) -> str:
    """Dispatch to Claude (client has .messages) or Groq (client has .chat)."""
    if hasattr(client, "messages"):
        return _complete_anthropic(client, messages, model, temperature, max_retries, base_delay)
    return _complete_groq(client, messages, model, temperature, seed, max_retries, base_delay)


def generate_outreach(
    client,
    profile: str,
    tone: str,
    goal: str,
    sender_name: str = "",
    sender_company: str = "",
    offer: str = "",
    model: Optional[str] = None,
    variation: int = 0,
    max_retries: int = 4,
    base_delay: float = 2.0,
) -> dict:
    """Generate subject, alt subjects, email and follow-up via a live Groq call.

    Used by both single and batch mode. Raises OutreachError on failure (never returns canned text).
    Returns keys: subject, alt_subjects, email, follow_up, word_count, warnings.
    """
    if not profile or not profile.strip():
        raise OutreachError("Profile text is empty.")
    model = model or get_default_model("anthropic" if hasattr(client, "messages") else "groq")
    temperature = round(0.7 + 0.05 * (variation % 5), 2)  # 0.70 to 0.90
    seed = random.randint(1, 10**6) if variation > 0 else None
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(
            profile, tone, goal, sender_name, sender_company, offer, variation)},
    ]
    args = (model, temperature, seed, max_retries, base_delay)

    raw = _complete(client, messages, *args)
    try:
        result = clean_result(parse_json_response(raw))
    except ValueError:  # malformed output: one fresh attempt
        raw = _complete(client, messages, model, temperature, None, max_retries, base_delay)
        try:
            result = clean_result(parse_json_response(raw))
        except ValueError as exc:
            raise OutreachError(f"The model returned unusable output twice: {exc}") from exc

    # One automatic "fix these issues" retry.
    issues = find_issues(result, tone)
    if issues:
        retry_messages = messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": "Fix these issues and return the full JSON again:\n- "
             + "\n- ".join(issues)},
        ]
        try:
            fixed = clean_result(parse_json_response(_complete(client, retry_messages, *args)))
            if len(find_issues(fixed, tone)) <= len(issues):
                result = fixed
        except (ValueError, OutreachError):
            pass  # keep the first result; remaining issues are handled below

    warnings: list[str] = []
    if find_banned_phrases(result["email"] + " " + result["follow_up"]):
        result["email"] = remove_banned_sentences(result["email"])
        result["follow_up"] = remove_banned_sentences(result["follow_up"])
        warnings.append("Banned phrases were removed automatically. Re-read the text.")
    lo, hi = email_word_limits(tone)
    n = word_count(result["email"])
    if not lo <= n <= hi:
        warnings.append(f"Email is {n} words (target {lo}-{hi}).")
    fn = word_count(result["follow_up"])
    if not 30 <= fn <= 60:
        warnings.append(f"Follow-up is {fn} words (target 30-60).")
    result["word_count"] = n
    result["warnings"] = warnings
    return result
