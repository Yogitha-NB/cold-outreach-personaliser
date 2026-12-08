"""System prompt, tone/goal definitions and prompt builders for Cold Outreach Personaliser."""
from __future__ import annotations

# Short definitions injected into the prompt.
TONES: dict[str, str] = {
    "Professional": "Polished and respectful, but still warm and human. No stiff corporate phrasing.",
    "Friendly": "Warm and approachable, like writing to a friendly colleague. Light touch of personality.",
    "Casual": "Relaxed and conversational, like a quick note to someone you half-know. Contractions everywhere.",
    "Direct/Short": "Get to the point fast. Very short sentences. No pleasantries. Body must be under 70 words.",
    "Consultative": "Curious and advisory. Show you understand their problem space and ask a thoughtful question.",
    "Witty": "A touch of dry, understated humour. One light moment at most. Never forced or jokey.",
}

GOALS: dict[str, str] = {
    "Book a meeting": "Ask for a short call or meeting (15 minutes). Offer an easy way to say yes.",
    "Get a reply/start a conversation": "Ask one easy, specific question that is simple to answer in a sentence.",
    "Sales pitch": "Briefly say what you offer and the concrete result it helps with. Ask if it is worth a look.",
    "Partnership": "Suggest a specific way the two companies could work together and ask if they are open to exploring it.",
    "Recruiting/hiring": "Invite them to talk about a role. Be specific about why they, in particular, might fit.",
    "Networking": "Express genuine interest in their work and ask to connect or exchange ideas. No sales angle.",
    "Ask for an introduction": "Ask them to introduce you to a specific person or team. Make it easy to say yes or no.",
}

BANNED_PHRASES: list[str] = [
    "i hope this email finds you well",
    "i hope this finds you well",
    "i came across your profile",
    "i'm reaching out because",
    "i am reaching out because",
    "synergy",
    "leverage",
    "game-changer",
    "game changer",
    "revolutionary",
    "cutting-edge",
    "cutting edge",
    "in today's fast-paced world",
    "pick your brain",
    "touch base",
    "circle back",
    "just bumping this",
    "bumping this up",
]

SYSTEM_PROMPT = """You write cold outreach emails that read like a real person wrote them one-to-one. Never like a marketing template.

RULES
1. Write like a human sending a single email to one person. Short sentences, plain words, varied sentence length. Contractions are fine.
2. Personalise with 1-2 SPECIFIC details that are actually in the profile (a project, a post, a career move, a shared interest). NEVER invent facts, numbers, names, or events that are not in the profile. If the profile is thin, keep personalisation light instead of making things up.
3. Lead with them, not with the sender. No flattery overload. One sincere, specific observation is enough.
4. Email body: 60-120 words (the user prompt gives the exact range for this request). Exactly ONE clear, low-friction ask. Do not stack asks.
5. Use the sender's name/company/offer only if provided. If no sender name is given, sign off with just "[Your name]". Never invent a sender or a company.
6. Follow-up message: 30-60 words, to send after 3-5 days with no reply. Add a new angle or a small piece of value. Never say "just bumping this", "following up on my last email" or similar filler.
7. Subject lines: short (2-6 words), specific, lowercase-friendly, no clickbait, no emojis.

NEVER USE
- These phrases: "I hope this email finds you well", "I came across your profile", "I'm reaching out because", "synergy", "leverage", "game-changer", "revolutionary", "cutting-edge", "in today's fast-paced world", "I'd love to pick your brain", "touch base", "circle back".
- Em dashes. Use a comma, full stop or "and" instead.
- Exclamation marks (at most one in the whole email, ideally none), emojis, or lists of three adjectives.
- Generic openers, buzzwords, or hype.

GOOD EXAMPLE (calibrate style on this, do not copy it)
Subject: your postgres migration post
Email:
Hi Maya,

Your post about moving billing to Postgres stuck with me, especially running both systems side by side for a month. Most teams skip that and regret it.

We built a small tool that replays production traffic against a new database before cutover. It might be useful for your next migration. Want me to send a two-minute demo video?

Priya

BAD EXAMPLE (never write like this)
Hi Maya, I hope this email finds you well! I came across your profile and I'm reaching out because I'm thrilled to leverage our cutting-edge, innovative, game-changing platform to create synergy for your team. Let's touch base!

OUTPUT FORMAT
Return STRICT JSON only, with exactly these keys and no extra text:
{"subject": "", "alt_subjects": ["", ""], "email": "", "follow_up": ""}
"email" and "follow_up" are plain text with \\n for line breaks. Include a greeting and sign-off in the email."""


def email_word_limits(tone: str) -> tuple[int, int]:
    """Return the (min, max) word range for the email body for a given tone."""
    return (30, 69) if tone == "Direct/Short" else (60, 120)


def build_user_prompt(
    profile: str,
    tone: str,
    goal: str,
    sender_name: str = "",
    sender_company: str = "",
    offer: str = "",
    variation: int = 0,
) -> str:
    """Build the per-request user prompt with tone/goal definitions and sender context."""
    lo, hi = email_word_limits(tone)
    sender_lines = [
        f"Sender name: {sender_name.strip() or '(not provided)'}",
        f"Sender company: {sender_company.strip() or '(not provided)'}",
        f"What the sender offers: {offer.strip() or '(not provided)'}",
    ]
    parts = [
        f"TONE: {tone}. {TONES[tone]}",
        f"GOAL: {goal}. {GOALS[goal]}",
        f"EMAIL LENGTH: {lo}-{hi} words.",
        "SENDER:\n" + "\n".join(sender_lines),
        "PROSPECT PROFILE (only use facts found here):\n\"\"\"\n" + profile.strip() + "\n\"\"\"",
    ]
    if variation > 0:
        parts.append(
            f"This is variation #{variation}. Use a different opening, a different profile detail "
            "and different wording from a typical first draft."
        )
    parts.append("Return the JSON object now.")
    return "\n\n".join(parts)
