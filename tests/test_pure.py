"""Unit tests for pure functions (no network, no API key needed). Run: pytest -q"""
import pathlib
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import generator as g  # noqa: E402
import utils  # noqa: E402

GOOD = '{"subject":"s","alt_subjects":["a","b"],"email":"Hi Sam","follow_up":"f"}'


def test_parse_plain_fenced_and_prose():
    assert g.parse_json_response(GOOD)["email"] == "Hi Sam"
    assert g.parse_json_response("```json\n" + GOOD + "\n```")["subject"] == "s"
    assert g.parse_json_response("Sure! Here you go: " + GOOD + " Hope it helps")["alt_subjects"] == ["a", "b"]


def test_parse_failures_and_coercion():
    with pytest.raises(ValueError):
        g.parse_json_response("not json at all")
    with pytest.raises(ValueError):
        g.parse_json_response('{"subject":"x"}')
    with pytest.raises(ValueError):
        g.parse_json_response("")
    assert g.parse_json_response('{"email":"e","alt_subjects":"only one"}')["alt_subjects"] == ["only one"]


def test_clean_text():
    out = g.clean_text("Great work \u2014 really! \U0001F600 Wow!!")
    assert "\u2014" not in out and "!" not in out and "\U0001F600" not in out
    assert out.startswith("Great work, really.")


def test_banned_detection_and_removal():
    assert "touch base" in g.find_banned_phrases("Let\u2019s Touch Base soon")
    assert g.find_banned_phrases("I\u2019m reaching out because x") == ["i'm reaching out because"]
    txt = "Nice post on pricing. I want to leverage synergy. Want a quick call?"
    cleaned = g.remove_banned_sentences(txt)
    assert g.find_banned_phrases(cleaned) == []
    assert "Nice post on pricing." in cleaned and "Want a quick call?" in cleaned


def test_find_issues_word_range():
    r = {"subject": "s", "alt_subjects": [], "email": "word " * 200, "follow_up": "f"}
    assert any("words" in i for i in g.find_issues(r, "Friendly"))
    ok = {**r, "email": "word " * 90}
    assert g.find_issues(ok, "Friendly") == []


def test_validate_csv():
    assert utils.validate_csv(pd.DataFrame())[1]
    df, err = utils.validate_csv(pd.DataFrame({"name": ["a"]}))
    assert df is None and "profile" in err
    df, err = utils.validate_csv(pd.DataFrame({" Profile ": ["text"], "extra": ["x"]}))
    assert err is None and list(df.columns) == ["profile", "extra"]
    assert utils.validate_csv(pd.DataFrame({"profile": ["", "  "]}))[1]


def test_build_prospect_text_and_label():
    row = {"name": "Jane", "company": "Acme", "role": "CTO", "profile": "Builds things"}
    t = utils.build_prospect_text(row)
    assert "Name: Jane" in t and t.endswith("Builds things")
    assert utils.build_prospect_text({"profile": " "}) == ""
    assert utils.row_label({"name": ""}, 3) == "row 3"


def test_retry_with_backoff():
    calls, sleeps = [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise ConnectionError("x")
        return "ok"

    retry = lambda e: isinstance(e, ConnectionError)  # noqa: E731
    assert utils.retry_with_backoff(flaky, 4, 1.0, retry, sleeps.append) == "ok"
    assert len(calls) == 3 and sleeps[1] > sleeps[0]
    with pytest.raises(ValueError):
        utils.retry_with_backoff(lambda: (_ for _ in ()).throw(ValueError()), 3, 1, retry, sleeps.append)
    n = []
    with pytest.raises(ConnectionError):
        utils.retry_with_backoff(lambda: n.append(1) or (_ for _ in ()).throw(ConnectionError()), 2, 0, retry, lambda s: None)
    assert len(n) == 3


def test_think_tags_and_model_defaults(monkeypatch):
    assert g.parse_json_response("<think>hmm {x}</think>" + GOOD)["email"] == "Hi Sam"
    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    assert g.get_default_model() == g.DEFAULT_MODEL and g.configured_model_deprecated()
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")
    assert g.get_default_model() == "openai/gpt-oss-20b" and g.configured_model_deprecated() is None


def test_failed_generation_text():
    from types import SimpleNamespace as NS
    e = NS(body={"error": {"code": "json_validate_failed", "failed_generation": '{"email":"x"}'}})
    assert g.failed_generation_text(e) == '{"email":"x"}'
    assert g.failed_generation_text(NS(body={"error": {"failed_generation": ""}})) == ""
    assert g.failed_generation_text(NS(body=None)) == ""


def test_json_mode_400_falls_back_without_json_mode():
    import groq
    import httpx
    import types

    class FakeCompletions:
        calls = []

        def create(self, **kw):
            self.calls.append(kw)
            if "response_format" in kw:
                resp = httpx.Response(400, request=httpx.Request("POST", "http://x"))
                raise groq.BadRequestError(
                    "json_validate_failed", response=resp,
                    body={"error": {"code": "json_validate_failed", "failed_generation": ""}})
            msg = types.SimpleNamespace(content=GOOD)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    comp = FakeCompletions()
    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=comp))
    g._NO_JSON_MODE.clear()
    out = g._complete(client, [{"role": "user", "content": "x"}], "openai/gpt-oss-120b", 0.7, None, 1, 0)
    assert out == GOOD and "response_format" not in comp.calls[-1] and len(comp.calls) == 2
    g._complete(client, [{"role": "user", "content": "x"}], "openai/gpt-oss-120b", 0.7, None, 1, 0)
    assert len(comp.calls) == 3  # second call skips JSON mode straight away
    g._NO_JSON_MODE.clear()


def test_claude_provider_path_and_resolution(monkeypatch):
    import types
    calls = []

    def create(**kw):
        calls.append(kw)
        block = types.SimpleNamespace(type="text", text=GOOD)
        return types.SimpleNamespace(content=[block])

    client = types.SimpleNamespace(messages=types.SimpleNamespace(create=create))
    msgs = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "hi"}]
    assert g._complete(client, msgs, "claude-sonnet-5-5", 0.7, None, 1, 0) == GOOD
    assert calls[0]["system"] == "SYS" and calls[0]["messages"] == [{"role": "user", "content": "hi"}]
    for k in ("LLM_PROVIDER", "GROQ_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert g.get_provider() == "anthropic"
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    assert g.get_provider() == "groq"
    assert g.get_default_model("anthropic") == g.DEFAULT_CLAUDE_MODEL
