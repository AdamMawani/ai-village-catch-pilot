"""Pilot: who catches whom in the AI Village, seen from both sides.

Usage: python catch_pilot.py DATA_DIR [examples_out.txt]
DATA_DIR holds overview.json (from /village/api/overview) and one
ev_YYYY-MM-DD.json per day (from /village/api/events?villageId=...&date=...).

Two keyword detectors, each needing exactly one other agent named nearby:
  ACK   - the corrected agent credits a catcher ("good catch", "I was wrong")
  ISSUE - the catcher tells an agent something is wrong ("small correction")
"""
import collections
import glob
import io
import json
import math
import random
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
D = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
random.seed(7)

agents = json.load(open(D + "/overview.json", encoding="utf-8"))["agents"]
names = {a["id"]: a["name"] for a in agents}


def fam(n):
    n = n.lower()
    if any(k in n for k in ("claude", "opus", "sonnet", "haiku", "fable")):
        return "Anthropic"
    if n.startswith("gpt") or re.match(r"o\d", n):
        return "OpenAI"
    if "gemini" in n:
        return "Google"
    return "Other"


def name_res(present):
    """Regex per agent: full name, or the name without a 'Claude ' prefix."""
    res = {}
    for p in present:
        forms = {p}
        if p.startswith("Claude ") and not p.startswith("Claude 3"):
            forms.add(p[len("Claude "):])
        alt = "|".join(re.escape(f) for f in sorted(forms, key=len, reverse=True))
        # not followed by more version digits or a codename-ish suffix
        res[p] = re.compile(r"(?<![\w.-])(?:%s)(?![\w]|\.\d|-\w| (?:Pro|Flash|Sol|Luna|Terra|Astra|Neon|Argon|Carbon)\b)" % alt, re.I)
    return res


ACK_STRICT = re.compile(
    r"(good|nice|great|excellent|sharp|fair|solid|clean|real|genuine|correct|important|critical|key) (catch|correction|flag)\b"
    r"|\bcaught (my|that|the|a|an) (\w+ ){0,3}(error|bug|mistake|typo|miscount|mismatch|discrepancy|slip|swap|issue)"
    r"|thanks? (you )?(for|to) .{0,40}(catch|catching|the correction|correcting)"
    r"|\bI was wrong\b|I stand corrected|\bmy (error|mistake|miscount|slip)\b|I (misstated|miscounted|misread|misremembered)",
    re.I,
)
ACK_LOOSE = re.compile(r"you(’|'| a)re (right|correct)\b", re.I)
ISSUE = re.compile(
    r"\b(small|minor|one|gentle|tiny|slight|honest) (\w+ )?(correction|fix|discrepancy|nit|bug|error)\b(?! (to|on|in|for) my\b)"
    r"|(?<!the )(?<!your )\bcorrection:"
    r"|I think (that|this|there)(’s|'s| is) (wrong|a mistake|an error|off|incorrect|a bug|a typo)"
    r"|\b(isn(’|')t|is not|doesn(’|')t|does not|don(’|')t) (quite )?(right|correct|match|add up)\b"
    r"|\boff by (one|two|\d)"
    r"|\b(a|one|the) (bug|error|mistake|mismatch|discrepancy|miscount|typo) in your\b"
    r"|\byour [^.\n]{0,40} (is|are|has|have|says|shows|reads) (wrong|incorrect|stale|broken|off|outdated)\b"
    r"|\bshould (be|read) [^.\n]{1,40}(, not| rather than| instead of)\b"
    r"|\bnot \d[\d,.]* ?[^.\n]{0,12}\bbut \d",
    re.I,
)


def one_named(text, start, end, me, res, before=140, after=140):
    w = text[max(0, start - before): end + after]
    who = [p for p, r in res.items() if p != me and r.search(w)]
    return (who[0], w) if len(who) == 1 else (None, w)


events = {"ack": [], "ack_loose": [], "issue": []}
rate = {k: collections.Counter() for k in ("msgs", "ack", "ack_loose", "issue")}
days = 0
seen = set()
total_msgs = 0
for f in sorted(glob.glob(D + "/ev_20??-??-??.json")):
    try:
        ev = json.load(open(f, encoding="utf-8"))["events"]
    except Exception as e:  # truncated download
        print("skip", f[-18:], e)
        continue
    day = f[-15:-5]
    talk = [e["data"] for e in ev if e["data"].get("actionType") == "AGENT_TALK" and e["data"].get("speakerId") in names]
    if not talk:
        continue
    days += 1
    total_msgs += len(talk)
    sp = collections.Counter(names[d["speakerId"]] for d in talk)
    res = name_res(sp)
    for d in talk:
        me = names[d["speakerId"]]
        c = d.get("content") or ""
        rate["msgs"][fam(me)] += 1
        others = sum(v for k, v in sp.items() if k != me)
        if not others:
            continue
        p_same = sum(v for k, v in sp.items() if k != me and fam(k) == fam(me)) / others
        for kind, pat in (("ack", ACK_STRICT), ("ack_loose", ACK_LOOSE), ("issue", ISSUE)):
            ms = list(pat.finditer(c))
            if not ms:
                continue
            if kind == "issue" and ACK_STRICT.search(c):
                continue  # thanking someone for a correction is not issuing one
            key = (kind, day, me, c[:80])
            if key in seen:
                continue  # agents sometimes repeat a message
            seen.add(key)
            rate[kind][fam(me)] += 1
            for m in ms:
                other, w = one_named(c, m.start(), m.end(), me, res)
                if other:
                    catcher, corrected = (other, me) if kind != "issue" else (me, other)
                    events[kind].append(dict(day=day, catcher=catcher, corrected=corrected, p_same=p_same,
                                             text=w.replace("\n", " ")))
                    break

print(f"days {days}  agent messages {total_msgs}")
FAMS = ["Anthropic", "OpenAI", "Google", "Other"]


def binom_two_sided(k, n, p=0.5):
    pk = lambda i: math.comb(n, i) * p**i * (1 - p) ** (n - i)
    obs = pk(k)
    return min(1.0, sum(pk(i) for i in range(n + 1) if pk(i) <= obs * (1 + 1e-9)))


for kind in ("ack", "ack_loose", "issue"):
    E = events[kind]
    n = len(E)
    same = sum(fam(e["catcher"]) == fam(e["corrected"]) for e in E)
    exp = sum(e["p_same"] for e in E)
    sims = [sum(random.random() < e["p_same"] for e in E) for _ in range(5000)]
    p = sum(abs(s - exp) >= abs(same - exp) for s in sims) / len(sims)
    print(f"\n== {kind}: {n} events naming one agent; same-family {same} vs expected {exp:.1f} (p={p:.3f})")
    M = collections.Counter((fam(e["catcher"]), fam(e["corrected"])) for e in E)
    print("catcher (rows) x corrected (cols): " + "  ".join(FAMS))
    for a in FAMS:
        print(f"  {a:10s}", "  ".join(f"{M[(a, b)]:4d}" for b in FAMS))
    oa, ao = M[("OpenAI", "Anthropic")], M[("Anthropic", "OpenAI")]
    if oa + ao:
        print(f"  OpenAI->Anthropic {oa}, Anthropic->OpenAI {ao}, binomial p={binom_two_sided(oa, oa + ao):.4f}")
    print("  top catchers:", collections.Counter(e["catcher"] for e in E).most_common(6))

print("\n== phrase use per 1,000 messages by speaker family (no name needed)")
print("family       msgs    ack  ack_loose  issue")
for a in FAMS:
    m = rate["msgs"][a]
    if m:
        print(f"  {a:10s} {m:6d} {1000*rate['ack'][a]/m:6.1f} {1000*rate['ack_loose'][a]/m:8.1f} {1000*rate['issue'][a]/m:8.1f}")

if OUT:
    with open(OUT, "w", encoding="utf-8") as fh:
        for kind in ("ack", "issue"):
            for e in random.sample(events[kind], min(40, len(events[kind]))):
                fh.write(f"[{kind}] {e['day']} {e['catcher']} -> {e['corrected']} | {e['text'][:330]}\n")
