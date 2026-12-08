"""Cold Outreach Personaliser: Streamlit UI (navy corporate theme)."""
from __future__ import annotations

import time

import pandas as pd
import streamlit as st

import generator as gen
import styles
import utils
from prompts import GOALS, TONES

st.set_page_config(page_title="Cold Outreach Personaliser", page_icon="✉️", layout="wide")
st.markdown(styles.CSS, unsafe_allow_html=True)

# Input helper only: lets you try the app quickly. Not used as output anywhere.
SAMPLE_PROFILE = (
    "Maya Ramanathan, VP Engineering at Dovetail Billing. Previously staff engineer at a payments "
    "startup. Recently posted about migrating their invoicing system from MySQL to Postgres, and how "
    "they ran both systems in parallel for a month before cutover. Speaks at regional meetups about "
    "boring technology and on-call health."
)


@st.cache_resource
def get_client(provider: str, api_key: str):
    """Create the SDK client once per provider and key."""
    return gen.make_client(provider, api_key)


def load_sample() -> None:
    """Callback: fill the profile box with the sample text."""
    st.session_state["single_profile"] = SAMPLE_PROFILE


def clear_single() -> None:
    """Callback: reset the single-mode input and output."""
    st.session_state["single_profile"] = ""
    st.session_state.pop("single_result", None)
    st.session_state["variation"] = 0


st.markdown(styles.hero("✉️ Cold Outreach Personaliser",
                        "Paste a profile, get an email that does not sound AI-generated."),
            unsafe_allow_html=True)

# ---------- sidebar ----------
provider = gen.get_provider()
with st.sidebar:
    st.header("Settings")
    
    key_name = gen.KEY_NAMES[provider]
    api_key = gen.get_api_key(provider)
    if api_key:
        st.success(f"{key_name} detected")
    else:
        st.error(f"{key_name} not found")
    default_model = gen.get_default_model(provider)
    old_model = gen.configured_model_deprecated() if provider == "groq" else None
    if old_model:
        st.warning(f"GROQ_MODEL={old_model} was retired by Groq. Using {default_model} instead. Update your .env.")
    model = default_model
    st.markdown(styles.section("Style"), unsafe_allow_html=True)
    tone = st.selectbox("Tone", list(TONES))
    st.caption(TONES[tone])
    goal = st.selectbox("Goal", list(GOALS))
    st.caption(GOALS[goal])
    st.markdown(styles.section("Sender (optional)"), unsafe_allow_html=True)
    sender_name = st.text_input("Sender name")
    sender_company = st.text_input("Sender company")
    offer = st.text_area("What you offer (1-2 lines)", height=80)

if not api_key:
    signup = "https://console.anthropic.com" if provider == "anthropic" else "https://console.groq.com"
    st.error(f"**{key_name} is missing.** Setup:")
    st.markdown(
        f"1. Get a key at [{signup.split('//')[1]}]({signup}).\n"
        f"2. Copy `.env.example` to `.env` and set `{key_name}=your_real_key`.\n"
        f"3. On Streamlit Community Cloud, add it under **Settings > Secrets**.\n"
        "4. Restart the app, or pick the other provider in the sidebar."
    )
    st.stop()

client = get_client(provider, api_key)
settings = dict(tone=tone, goal=goal, sender_name=sender_name, sender_company=sender_company,
                offer=offer, model=model)

tab_single, tab_batch = st.tabs(["Single prospect", "Batch (CSV)"])

# ---------- single mode ----------
with tab_single:
    left, right = st.columns([3, 1], gap="large")
    with left:
        with st.container(border=True):
            st.markdown(styles.section("Step 1 · Prospect profile"), unsafe_allow_html=True)
            profile = st.text_area("Paste prospect profile", height=230, key="single_profile",
                                   placeholder="LinkedIn About, headline, experience, bio, a recent post...",
                                   label_visibility="collapsed")
            st.caption(f"{len(profile.split())} words pasted. More specific detail gives better personalisation.")
            b1, b2, b3, b4 = st.columns([1.2, 1.2, 1, 1.4])
            gen_clicked = b1.button("Generate", type="primary", use_container_width=True)
            regen_clicked = b2.button("Regenerate", use_container_width=True,
                                      disabled="single_result" not in st.session_state)
            b3.button("Clear", on_click=clear_single, use_container_width=True)
            b4.button("Try a sample", on_click=load_sample, use_container_width=True)
    with right:
        with st.container(border=True):
            st.markdown(styles.section("Tips"), unsafe_allow_html=True)
            st.markdown('<div class="tip">• Include a recent post or project.<br>'
                        '• Fill in sender and offer in the sidebar.<br>'
                        '• Not happy? Hit <b>Regenerate</b> for a new angle.<br>'
                        '• Check facts before sending.</div>', unsafe_allow_html=True)

    if gen_clicked or regen_clicked:
        if not profile.strip():
            st.warning("Paste a profile first.")
        else:
            variation = 0 if gen_clicked else st.session_state.get("variation", 0) + 1
            with st.spinner("Writing your email..."):
                try:
                    result = gen.generate_outreach(client, profile, variation=variation, **settings)
                except gen.OutreachError as exc:
                    st.error(str(exc))
                else:
                    st.session_state["single_result"] = result
                    st.session_state["variation"] = variation
                    st.toast("Draft ready")

    res = st.session_state.get("single_result")
    if res:
        st.markdown(styles.section("Step 2 · Your outreach"), unsafe_allow_html=True)
        for w in res["warnings"]:
            st.warning(w)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Email words", res["word_count"])
        m2.metric("Subject characters", len(res["subject"]))
        m3.metric("Follow-up words", utils.word_count(res["follow_up"]))
        m4.metric("Variation", f"#{st.session_state.get('variation', 0) + 1}")
        st.caption("Use the copy icon at the top right of each box.")

        with st.container(border=True):
            st.markdown(styles.section("Subject line"), unsafe_allow_html=True)
            st.code(res["subject"], language=None)
            if res["alt_subjects"]:
                with st.expander("Alternative subject lines", expanded=True):
                    for alt in res["alt_subjects"]:
                        st.code(alt, language=None)
        with st.container(border=True):
            st.markdown(styles.section("Email"), unsafe_allow_html=True)
            st.code(res["email"], language=None)
        with st.container(border=True):
            st.markdown(styles.section("Follow-up (send after 3-5 days with no reply)"), unsafe_allow_html=True)
            st.code(res["follow_up"], language=None)

        everything = (f"SUBJECT: {res['subject']}\n"
                      + "".join(f"ALT SUBJECT: {a}\n" for a in res["alt_subjects"])
                      + f"\nEMAIL:\n{res['email']}\n\nFOLLOW-UP:\n{res['follow_up']}\n")
        st.download_button("Download as .txt", everything, file_name="outreach.txt", mime="text/plain")

# ---------- batch mode ----------
with tab_batch:
    with st.container(border=True):
        st.markdown(styles.section("Step 1 · Upload and configure"), unsafe_allow_html=True)
        st.write("CSV with a required `profile` column. Optional: name, company, role, email, or any "
                 "other columns (preserved). Uses the sidebar tone, goal and sender settings.")
        upload = st.file_uploader("CSV file", type=["csv"])
        b1, b2 = st.columns(2)
        cap = int(b1.number_input("Max rows per run", min_value=1, max_value=500, value=50))
        delay = float(b2.number_input("Delay between calls (seconds)", min_value=0.0, max_value=30.0,
                                      value=1.0, step=0.5))
    df = None
    if upload is not None:
        df, err = utils.read_csv_upload(upload)
        if err:
            st.error(err)
        else:
            with st.container(border=True):
                st.markdown(styles.section("Preview (first 5 rows)"), unsafe_allow_html=True)
                st.caption(f"{len(df)} rows loaded.")
                st.dataframe(df.head(5))
                if len(df) > cap:
                    st.info(f"Only the first {cap} rows will be processed (cap).")

    if df is not None and st.button("Generate for all rows", type="primary"):
        rows = df.head(cap).reset_index(drop=True)
        total = len(rows)
        progress = st.progress(0.0)
        status = st.empty()
        out_cols = ["subject", "email", "follow_up", "error"]
        records = []
        for i, row in rows.iterrows():
            n = i + 1
            status.info(f"Processing {n}/{total}: {utils.row_label(row, n)}")
            rec = {"subject": "", "email": "", "follow_up": "", "error": ""}
            text = utils.build_prospect_text(row)
            called = False
            if not text:
                rec["error"] = "Empty profile"
            else:
                called = True
                try:
                    r = gen.generate_outreach(client, text, **settings)
                    rec.update(subject=r["subject"], email=r["email"], follow_up=r["follow_up"])
                except Exception as exc:  # a failed row must never crash the batch
                    rec["error"] = str(exc)
            records.append(rec)
            progress.progress(n / total)
            if called and delay and n < total:
                time.sleep(delay)  # spacing between real calls to respect free-tier limits
        base = rows.drop(columns=[c for c in out_cols if c in rows.columns])
        result_df = pd.concat([base, pd.DataFrame(records)], axis=1)
        if not result_df["error"].astype(bool).any():
            result_df = result_df.drop(columns=["error"])
        st.session_state["batch_df"] = result_df
        status.success(f"Done: {total} rows processed.")

    out = st.session_state.get("batch_df")
    if out is not None:
        failed = int(out["error"].astype(bool).sum()) if "error" in out.columns else 0
        st.markdown(styles.section("Step 2 · Results"), unsafe_allow_html=True)
        k1, k2, k3 = st.columns(3)
        k1.metric("Rows processed", len(out))
        k2.metric("Succeeded", len(out) - failed)
        k3.metric("Failed", failed)
        st.dataframe(out)
        st.download_button("Download outreach_results.csv", out.to_csv(index=False).encode("utf-8"),
                           file_name="outreach_results.csv", mime="text/csv", type="primary")
