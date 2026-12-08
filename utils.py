"""CSV validation, retry/backoff helpers and small pure utilities."""
from __future__ import annotations

import random
import time
from typing import Callable, Mapping, Optional, TypeVar

import anthropic
import groq
import pandas as pd

T = TypeVar("T")
REQUIRED_COLUMN = "profile"


def validate_csv(df: Optional[pd.DataFrame]) -> tuple[Optional[pd.DataFrame], Optional[str]]:
    """Validate an uploaded DataFrame. Returns (clean_df, None) or (None, error_message).

    Column names are stripped; a column named 'profile' (any case) is renamed to 'profile'.
    All other columns are preserved untouched.
    """
    if df is None or len(df) == 0:
        return None, "The CSV is empty. Add at least one row with a 'profile' column."
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    match = next((c for c in df.columns if c.lower() == REQUIRED_COLUMN), None)
    if match is None:
        return None, (
            "Missing required column 'profile'. "
            f"Columns found: {', '.join(df.columns) or '(none)'}."
        )
    if match != REQUIRED_COLUMN:
        df = df.rename(columns={match: REQUIRED_COLUMN})
    df[REQUIRED_COLUMN] = df[REQUIRED_COLUMN].fillna("").astype(str)
    if not df[REQUIRED_COLUMN].str.strip().any():
        return None, "Every 'profile' cell is empty. Add profile text to at least one row."
    return df, None


def read_csv_upload(file) -> tuple[Optional[pd.DataFrame], Optional[str]]:
    """Read a file-like CSV (e.g. Streamlit upload) and validate it."""
    try:
        try:
            df = pd.read_csv(file, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        except UnicodeDecodeError:
            file.seek(0)
            df = pd.read_csv(file, dtype=str, keep_default_na=False, encoding="latin-1")
    except pd.errors.EmptyDataError:
        return None, "The CSV is empty."
    except pd.errors.ParserError as exc:
        return None, f"Could not parse the CSV: {exc}"
    return validate_csv(df)


def build_prospect_text(row: Mapping[str, object]) -> str:
    """Combine name/company/role (if present) with the profile text. Empty if no profile."""
    lower = {str(k).lower(): str(v).strip() for k, v in row.items()}
    profile = lower.get(REQUIRED_COLUMN, "")
    if not profile:
        return ""
    header = [f"{label}: {lower[key]}" for key, label in
              (("name", "Name"), ("role", "Role"), ("company", "Company")) if lower.get(key)]
    return ("\n".join(header) + "\n\n" + profile) if header else profile


def row_label(row: Mapping[str, object], index: int) -> str:
    """Human-friendly label for progress messages."""
    for key in ("name", "company"):
        value = str(row.get(key, "")).strip()
        if value:
            return value
    return f"row {index}"


def word_count(text: str) -> int:
    """Count whitespace-separated words."""
    return len(text.split())


def is_retryable(exc: BaseException) -> bool:
    """True for rate limits (429), connection/timeouts and 5xx Groq errors."""
    if isinstance(exc, (groq.RateLimitError, groq.APIConnectionError,
                        anthropic.RateLimitError, anthropic.APIConnectionError)):
        return True
    if isinstance(exc, (groq.APIStatusError, anthropic.APIStatusError)):
        return exc.status_code >= 500 or exc.status_code == 529  # 529 = Anthropic overloaded
    return False


def describe_error(exc: BaseException) -> str:
    """Turn an exception into a clear user-facing message."""
    if isinstance(exc, anthropic.AuthenticationError):
        return "Anthropic rejected the API key (401). Check ANTHROPIC_API_KEY."
    if isinstance(exc, anthropic.RateLimitError):
        return "Claude API rate limit (429) still hit after retries. Wait a minute or raise the batch delay."
    if isinstance(exc, anthropic.NotFoundError):
        return "Claude API says this model does not exist (404). Set ANTHROPIC_MODEL to a valid model name."
    if isinstance(exc, anthropic.APIConnectionError):
        return f"Could not reach the Claude API: {exc}"
    if isinstance(exc, anthropic.APIStatusError):
        return f"Claude API error {exc.status_code}: {exc}"
    if isinstance(exc, groq.AuthenticationError):
        return "Groq rejected the API key (401). Check GROQ_API_KEY."
    if isinstance(exc, groq.RateLimitError):
        return ("Groq rate limit (429) still hit after retries. Wait a minute, raise the delay, "
                "or switch to openai/gpt-oss-20b.")
    if isinstance(exc, groq.NotFoundError):
        return ("Groq says this model does not exist (404). Groq retired the llama 3.x models. "
                "Set GROQ_MODEL=openai/gpt-oss-120b in .env or pick another model in the sidebar.")
    if isinstance(exc, groq.APIConnectionError):
        return f"Could not reach the Groq API: {exc}"
    if isinstance(exc, groq.APIStatusError):
        return f"Groq API error {exc.status_code}: {exc}"
    return f"{type(exc).__name__}: {exc}"


def retry_with_backoff(
    func: Callable[[], T],
    max_retries: int = 4,
    base_delay: float = 2.0,
    should_retry: Callable[[BaseException], bool] = is_retryable,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Call func(); on a retryable error wait base_delay * 2**attempt (+ jitter) and retry."""
    for attempt in range(max_retries + 1):
        try:
            return func()
        except Exception as exc:  # noqa: BLE001 - re-raised unless retryable
            if attempt >= max_retries or not should_retry(exc):
                raise
            sleep(base_delay * (2 ** attempt) + random.uniform(0, 0.5))
    raise RuntimeError("unreachable")  # pragma: no cover
