# Step-by-step: run Cold Outreach Personaliser

## 1. Install Python
You need Python 3.10 or newer. Check with `python --version` (Mac/Linux: `python3 --version`).
Download from https://www.python.org/downloads/ if needed. On Windows, tick "Add Python to PATH" during install.

## 2. Unzip
Unzip `cold-outreach-personaliser.zip`. Open a terminal (Windows: Command Prompt or PowerShell) inside the unzipped folder:
```
cd path/to/cold-outreach-personaliser
```

## 3. Create a virtual environment
Windows:
```
python -m venv .venv
.venv\Scripts\activate
```
Mac/Linux:
```
python3 -m venv .venv
source .venv/bin/activate
```

## 4. Install dependencies
```
pip install -r requirements.txt
```

## 5. Get a free Groq API key
1. Go to https://console.groq.com and sign up.
2. Open **API Keys**, click **Create API Key**, copy the key.

## 6. Create your .env file
Windows: `copy .env.example .env`
Mac/Linux: `cp .env.example .env`

Open `.env` in any text editor and replace `your_key_here` with your real key:
```
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxx
GROQ_MODEL=openai/gpt-oss-120b
```
(No quotes, no spaces around `=`. For a faster option use `openai/gpt-oss-20b`.)

Optional: to use the Claude API instead, also set `ANTHROPIC_API_KEY` and pick "Claude API" in the sidebar (paid per use).

## 7. Run
```
streamlit run app.py
```
Your browser opens at http://localhost:8501.

## 8. Use it
- **Single tab:** paste a profile, set tone/goal/sender in the sidebar, click Generate. Use Regenerate for a new variation.
- **Batch tab:** upload `sample_prospects.csv` (or your own CSV with a `profile` column), click "Generate for all rows", then download `outreach_results.csv`.

## Troubleshooting
- **400 json_validate_failed:** the app now retries automatically without JSON mode. If it still fails, switch the sidebar model to `openai/gpt-oss-20b` or `qwen/qwen3.6-27b`.
- **404 model not found:** Groq retired the llama 3.x models. Set `GROQ_MODEL=openai/gpt-oss-120b` in `.env` and restart.
- **"GROQ_API_KEY is missing":** `.env` must be in the same folder as `app.py`, named exactly `.env` (not `.env.txt`). Restart Streamlit after editing it.
- **401 error:** the key is wrong or revoked. Create a new one.
- **429 / rate limit:** raise the batch delay, lower the row cap, or switch to `openai/gpt-oss-20b`.
- **`streamlit` not found:** activate the virtual environment again (step 3).
- **Stop the app:** press Ctrl+C in the terminal.
