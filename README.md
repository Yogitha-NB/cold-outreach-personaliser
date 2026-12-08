# Cold Outreach Personaliser

> Paste a profile, get an email that does not sound AI-generated.

Streamlit app that calls the free Groq API (live, at runtime) to write a subject line, email and follow-up for each prospect. Single mode and batch (CSV) mode share one code path: `generator.generate_outreach()`.

## Get a free Groq API key
1. Go to [console.groq.com](https://console.groq.com) and sign up (no card needed).
2. Open **API Keys**, click **Create API Key**, copy it.

## Install and run
```bash
cd cold-outreach-personaliser
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then edit .env and paste your real key
streamlit run app.py
```

`.env`:
```
GROQ_API_KEY=your_key_here
GROQ_MODEL=openai/gpt-oss-120b
```
`openai/gpt-oss-120b` is the default. `openai/gpt-oss-20b` is a faster fallback, and `qwen/qwen3.6-27b` is another option. Groq retired the llama 3.x models (llama-3.3-70b-versatile, llama-3.1-8b-instant) on 2026-08-16, so check console.groq.com/docs/models if a model name stops working.

## CSV format
Required column: `profile`. Optional: `name`, `company`, `role`, `email`, plus anything else (all preserved). See `sample_prospects.csv`.

Output adds `subject`, `email`, `follow_up` (and `error` if any row failed). If your file already has columns with those names, they are replaced. Download it as `outreach_results.csv`.

## Free-tier rate limits
Groq's free tier limits requests and tokens per minute and per day (varies by model; see console.groq.com/settings/limits). The app:
- retries 429, 5xx and connection errors up to 4 times with exponential backoff,
- waits a configurable delay (default 1s) between batch calls,
- caps rows per run (default 50),
- records failures in the `error` column and continues.

If you hit limits often, raise the delay or switch to `openai/gpt-oss-20b`. A row may use up to 2 calls when the model needs a fix-up retry.

## Tests
```bash
pip install pytest
pytest -q
```
Covers JSON parsing, banned-phrase cleaning, CSV validation and retry logic. No API key needed.

## Deploy free on Streamlit Community Cloud
1. Push this folder to a GitHub repo (do NOT commit `.env`).
2. At [share.streamlit.io](https://share.streamlit.io) click **New app**, pick the repo and `app.py`.
3. Under **Advanced settings > Secrets** add:
   ```toml
   GROQ_API_KEY = "your_real_key"
   GROQ_MODEL = "openai/gpt-oss-120b"
   ```
4. Deploy. The app reads `.env` locally and falls back to `st.secrets` in the cloud.

## Theme
Colors live in `.streamlit/config.toml` (navy `#1F3A68`) and extra styling in `styles.py`. Edit `primaryColor` or the `NAVY` constants to change the palette. Note: `.streamlit` is a hidden folder, make sure it is copied with the project.

## Using the Claude API instead of Groq
1. Get a key at [console.anthropic.com](https://console.anthropic.com) (paid per use, small cost per email).
2. In `.env` set `ANTHROPIC_API_KEY=...` and `LLM_PROVIDER=anthropic` (or just pick "Claude API" in the sidebar).
3. Default model is `claude-sonnet-5-5`; `claude-haiku-5-5` is cheaper and faster. Override with `ANTHROPIC_MODEL`.
If only an Anthropic key is present, the app picks Claude automatically.
