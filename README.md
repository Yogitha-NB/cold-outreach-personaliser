# ✉️ Cold Outreach Personaliser

> **Paste a profile, get an email that does not sound AI-generated.**

A Streamlit app that turns a prospect's profile into a personalised cold email, with a subject line and a follow-up message. Upload a CSV to do the same for every prospect in one go.

---

## Features

**Single mode**
- Paste a prospect profile (LinkedIn About, bio, recent post, and so on)
- Choose a tone: Professional, Friendly, Casual, Direct/Short, Consultative, Witty
- Choose a goal: Book a meeting, Get a reply, Sales pitch, Partnership, Recruiting, Networking, Ask for an introduction
- Get a subject line, 2 alternative subjects, the email and a follow-up, each in a copy-ready box
- Word counts, a **Regenerate** button for a different variation, and a `.txt` download

**Batch mode**
- Upload a CSV with a `profile` column
- Live progress, for example `Processing 3/25: Jane Doe`
- Returns your original data with `subject`, `email` and `follow_up` columns added (plus `error` if a row failed)
- A failed row never stops the batch

## How it avoids sounding like AI

The AI writes the text, and plain code enforces the rules.

| Layer | What it does |
|---|---|
| **Prompt** | Write like a person, use only facts from the profile, one clear ask, 60-120 word email, 30-60 word follow-up, one good and one bad example |
| **Banned list** | No "I hope this email finds you well", "I'm reaching out because", "synergy", "leverage", "touch base" and similar |
| **Code cleanup** | Removes em dashes, emojis and exclamation marks |
| **Quality check** | Detects banned phrases and bad length, then makes **one automatic retry** asking the model to fix them |
| **Last resort** | Deletes any sentence that still contains a banned phrase and shows a warning |

## Tech stack

- [Streamlit](https://streamlit.io) for the UI
- [Groq API](https://console.groq.com) for text generation (free tier)
- python-dotenv for loading your key from `.env`
- pandas for CSV handling
- Optional: the Claude API as an alternative provider

## Project structure

```
cold-outreach-personaliser/
├── app.py                 # Streamlit UI (sidebar, tabs, results)
├── generator.py           # AI call, JSON parsing, cleaning, retry logic
├── prompts.py             # System prompt, tones, goals, banned phrases
├── utils.py               # CSV validation, backoff, error messages
├── styles.py              # Navy theme CSS
├── sample_prospects.csv   # 5 fictional prospects for testing
├── tests/test_pure.py     # Unit tests (no API key needed)
├── .streamlit/config.toml # Theme colors
├── requirements.txt
├── .env.example
└── RUN_GUIDE.md           # Step-by-step beginner guide
```

Single and batch mode both call `generator.generate_outreach()`, so there is one code path.

## Quick start

**Requirements:** Python 3.10 or newer.

**1. Create a virtual environment**
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# Mac / Linux
python3 -m venv .venv
source .venv/bin/activate
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```

**3. Get a free Groq API key**
Sign up at [console.groq.com](https://console.groq.com), open **API Keys**, and create a key.

**4. Configure `.env`**
```bash
# Windows: copy .env.example .env
cp .env.example .env
```
Edit `.env`:
```
LLM_PROVIDER=groq
GROQ_API_KEY=your_real_key
GROQ_MODEL=openai/gpt-oss-120b
```
Use no quotes and no spaces around `=`. Never commit this file.

**5. Run**
```bash
streamlit run app.py
```
The app opens at http://localhost:8501.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `LLM_PROVIDER` | `groq` or `anthropic` | `groq` |
| `GROQ_API_KEY` | Your Groq key | none (required for Groq) |
| `GROQ_MODEL` | Groq model name | `openai/gpt-oss-120b` |
| `ANTHROPIC_API_KEY` | Claude API key (optional, paid) | none |
| `ANTHROPIC_MODEL` | Claude model name | `claude-sonnet-5-5` |

Other Groq models you can try: `openai/gpt-oss-20b` (faster, lighter on limits) and `qwen/qwen3.6-27b`. Groq retires models from time to time, as it did with the llama 3.x models. If you get a 404 error, pick a current model from [console.groq.com/docs/models](https://console.groq.com/docs/models).

To use Claude, set `ANTHROPIC_API_KEY` and `LLM_PROVIDER=anthropic`. If only an Anthropic key exists, the app picks Claude automatically.

## Using the app

**Single mode**
1. In the sidebar, choose a tone and goal, and optionally add your name, company and what you offer.
2. Paste a profile (or click **Try a sample**) and click **Generate**.
3. Copy the results with the copy icon on each box. Click **Regenerate** for a new variation.

**Batch mode**
1. Open the **Batch (CSV)** tab and upload a CSV.
2. Set the row cap (default 50) and the delay between calls (default 1 second).
3. Click **Generate for all rows**, then download `outreach_results.csv`.

### CSV format

| Column | Required | Notes |
|---|---|---|
| `profile` | Yes | The prospect text (column name is case-insensitive) |
| `name`, `company`, `role` | No | Added as context for the model and used in the progress message |
| `email` and any others | No | Preserved untouched in the output |

```csv
name,company,role,profile
Maya Ramanathan,Dovetail Billing,VP Engineering,"VP Engineering at Dovetail Billing. Posted about migrating from MySQL to Postgres..."
```

The output adds `subject`, `email` and `follow_up`. An `error` column appears only if some row failed. If your file already has columns with those names, they are replaced.

## Rate limits and reliability

- Rate limits (429), connection errors and server errors are retried up to 4 times with exponential backoff
- A configurable delay between rows and a rows-per-run cap protect the free tier
- A row can use up to 2 API calls when the quality retry triggers
- If Groq's JSON mode fails, the app retries without it
- Errors show as clear messages, never a raw traceback

## Tests

```bash
pip install pytest
pytest -q
```

The tests cover JSON parsing, banned-phrase cleaning, CSV validation, retry logic and provider selection. They do not call any API, so they cannot judge email quality. Judge that by running real profiles.

## Deploy free on Streamlit Community Cloud

1. Push the project to GitHub. **Do not commit `.env`.**
2. Go to [share.streamlit.io](https://share.streamlit.io), click **Create app**, choose your repository, branch `main` and file `app.py`.
3. Open **Advanced settings** and paste your secrets:
   ```toml
   LLM_PROVIDER = "groq"
   GROQ_API_KEY = "your_real_key"
   GROQ_MODEL = "openai/gpt-oss-120b"
   ```
4. Click **Deploy**.

The app reads `.env` locally and falls back to `st.secrets` online. A public app lets anyone use your key's limits, so consider making it private in the app's sharing settings.

## Troubleshooting

| Problem | Fix |
|---|---|
| "API key not found" | `.env` must be named exactly `.env` and sit next to `app.py`. Restart the app after editing. |
| 401 error | The key is wrong or revoked. Create a new one. |
| 404 model error | The model was retired. Set `GROQ_MODEL` to a current model. |
| 429 / rate limit | Wait a minute, raise the delay, lower the row cap, or use a lighter model. |
| `streamlit` not found | Activate the virtual environment again. |

## Limitations

- Emails need a human read-through. Check facts before sending.
- Quality depends on how much detail the profile contains. Thin profiles give lighter personalisation.
- Batch rows run one at a time, so big batches are slow on the free tier.
- Triple-adjective lists are discouraged in the prompt but not detected by code.

## Ideas for next steps

- Parallel batch processing with a rate limiter
- Automatic quality scoring of generated emails
- A stop button for long batch runs
- Export to a CRM or email tool
