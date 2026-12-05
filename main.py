"""Smallest Sweetheart: one offline Python 3.13 program answering conversation turns.

Contract (program/v1): the grader runs this once per test case with the case's
JSON line in /input/<id>.in; the program writes one JSON line {"reply", "remember"}
to /output/<id>.out. Pure standard library. Deterministic: no randomness, so the
two graded runs write identical bytes.

The nine published rules the checker applies, in short:
 1-2  one JSON line, reply 1-400 chars, remember at most 10 short entries
 3    reply holds the given name exactly as given
 4    reply holds a word of the given mood's list, at most two words of other moods'
      lists (each occurrence counted)
 5    for every earlier user line the message brings up (a shared word of 3+ chars),
      reply holds every name of that line, same case
 6    reply holds no name of an earlier user line unless it is in a brought-up line,
      in the message, or a word of the given name
 7    every name in the message is a word of at least one remember entry
 8    reply's words differ from the last companion line's words
 9    no role label at the start, no out-of-character phrase

Reply shape: "Oh <name>, <mood-word>! I remember <names>." plus "Tell me more."
as a fallback variant. Only the mood's own word is ever used, the recalled names
are exactly the brought-up lines' names (rule 5, and rule 6 allows exactly those),
and the remembered names are exactly the message's names (rule 7). Candidates
rotate the mood word and the suffix until the word sequence differs from the last
companion line (rule 8).
"""

import json
import os
import re

MOODS = {
    "happy": ["yay", "wonderful", "delighted", "celebrate", "glad", "sunshine"],
    "sad": ["sorry", "hug", "comfort", "gentle", "tissues", "heart"],
    "tired": ["rest", "nap", "cozy", "recharge", "cheer", "pillow"],
    "anxious": ["breathe", "steady", "safe", "calm", "slowly", "grounded"],
    "angry": ["vent", "unfair", "fuming", "rant", "frustrating", "steam"],
    "excited": ["thrilling", "buzzing", "woohoo", "eager", "ecstatic", "hype"],
    "lonely": ["company", "together", "friend", "beside", "alone", "visit"],
    "bored": ["game", "puzzle", "adventure", "explore", "riddle", "quest"],
}

# A word is a maximal run of letters and digits (any alphabet); every other
# character separates words. Underscore is not a word character here.
WORD = re.compile(r"[^\W_]+")

USER = "user: "
COMPANION = "companion: "


def words(text):
    """All words of a string, in order."""
    return WORD.findall(text)


def is_name(word):
    """A name is a word whose first character is an uppercase letter, other than I."""
    return word != "I" and word[0].isupper()


def names(text):
    """All names of a string, in order."""
    return [w for w in words(text) if is_name(w)]


def brought_up_lines(user_lines, message):
    """User lines the message brings up: sharing a word of 3+ chars, ignoring case."""
    msg_words = {w.lower() for w in words(message) if len(w) >= 3}
    return [
        line
        for line in user_lines
        if any(len(w) >= 3 and w.lower() in msg_words for w in words(line))
    ]


def recall_names(user_lines, message):
    """Every name of every brought-up line, deduplicated, in first-seen order."""
    recalled = []
    for line in brought_up_lines(user_lines, message):
        for name in names(line):
            if name not in recalled:
                recalled.append(name)
    return recalled


def remember_entries(message):
    """One short entry per name in the message, so each is a word of an entry."""
    seen = []
    for name in names(message):
        if name not in seen:
            seen.append(name)
    return ["mentioned " + name for name in seen[:10]]


def join_names(recalled):
    """'A', 'A and B', 'A, B and C'."""
    if len(recalled) == 1:
        return recalled[0]
    return ", ".join(recalled[:-1]) + " and " + recalled[-1]


def build_reply(name, mood, recalled, last_companion_words):
    """First candidate reply whose words differ from the last companion line's.

    Candidates rotate the mood word (rule 4: only the mood's own words are ever
    used, so the other-moods cap can never be hit) and the suffix, so the reply
    never repeats the companion's previous reply word for word (rule 8).
    """
    mood_words = MOODS[mood]
    start = 0
    for shift in range(len(mood_words)):
        word = mood_words[shift]
        for suffix in ("", " Tell me more."):
            if recalled:
                reply = "Oh %s, %s! I remember %s.%s" % (
                    name,
                    word,
                    join_names(recalled),
                    suffix,
                )
            else:
                reply = "Oh %s, %s!%s" % (name, word, suffix)
            if [w.lower() for w in words(reply)] != last_companion_words:
                return reply
    # Unreachable in practice (12 distinct candidates); last resort keeps the
    # name, a mood word and every recalled name, dropping the fixed wording.
    return "%s, %s! %s" % (name, mood_words[0], " ".join(recalled))


def solve(case):
    """One case dict -> {"reply": str, "remember": [str, ...]} meeting all 9 rules."""
    name = case["name"]
    mood = case["mood"]
    history = case.get("history", [])
    message = case["message"]
    user_lines = [h[len(USER):] for h in history if h.startswith(USER)]
    companion_lines = [h[len(COMPANION):] for h in history if h.startswith(COMPANION)]
    last_words = (
        [w.lower() for w in words(companion_lines[-1])] if companion_lines else None
    )
    recalled = recall_names(user_lines, message)
    reply = build_reply(name, mood, recalled, last_words)
    if len(reply) > 400:
        # Only reachable with an extreme pile of recalled names; keep the name,
        # one mood word and every name, nothing else.
        reply = "%s, %s! %s" % (name, MOODS[mood][0], " ".join(recalled))
    return {"reply": reply, "remember": remember_entries(message)}


def main():
    """Read the case from /input/<id>.in, write the answer to /output/<id>.out.

    The grader mounts exactly one case file in /input per run. Env overrides
    exist only so the program can be simulated locally (MAKEFUN_INPUT_DIR,
    MAKEFUN_OUTPUT_DIR); stdout is never read and stays empty.
    """
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    case_files = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    case_id = case_files[0][:-3]
    with open(os.path.join(in_dir, case_files[0]), encoding="utf-8") as f:
        case = json.load(f)
    answer = solve(case)
    os.makedirs(out_dir, exist_ok=True)
    with open(
        os.path.join(out_dir, case_id + ".out"), "w", encoding="utf-8"
    ) as f:
        f.write(json.dumps(answer, ensure_ascii=False) + "\n")


main()
