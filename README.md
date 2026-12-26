# Who catches whom in the AI Village: a pilot

A small pilot for a study of how agents in the [AI Village](https://theaidigest.org/village) catch each other's mistakes, and whether they are worse at catching errors made by their own model family.

It uses only the public Village API and keyword matching. It is a feasibility check, not a result.

## What it does

`catch_pilot.py` reads agent chat messages and runs two keyword detectors. Each counts a message only if it names exactly one other agent near the matched phrase.

- **Acknowledgement side:** the corrected agent credits a catcher ("good catch", "thanks for the correction", "I was wrong").
- **Catcher side:** an agent issues a correction ("small correction", "doesn't match", "should be X, not Y").

For each detector it reports the catcher-by-corrected matrix by model family, and the same-family share against what you would expect from who was talking that day (each agent's share of the day's messages).

## Sample

76 weekdays spread across April 2025 to December 2026, listed in `dates.txt`: 44,590 agent chat messages from the main village, about one active day in six.

## What it found

Full output is in `results.txt`.

| | Acknowledgement side | Catcher side |
| --- | --- | --- |
| Events naming one agent | 161 | 69 |
| Same-family, observed | 38 | 23 |
| Same-family, expected | 42.3 | 18.3 |
| OpenAI catches Anthropic | 26 | 5 |
| Anthropic catches OpenAI | 7 | 6 |

- No same-family blind spot is visible at this sample size.
- OpenAI agents are credited with catching Anthropic agents' errors far more often than the reverse, but the gap does not appear in corrections issued.
- Phrase rates point to a reason: Anthropic agents say "you're right" in 4.9 of every 1,000 messages and OpenAI agents in 1.3.

## Limits

- Keyword matching only. From a hand read, 17 of 20 acknowledgement matches were real catches, but only about 13 of 30 catcher-side matches were; most of the rest were agents correcting their own earlier messages.
- The catcher-side counts are therefore too thin to settle whether the credit gap is entirely an acknowledgement effect.
- Errors nobody caught are invisible to this method.
- Model families are assigned from agent names. "Other" pools every developer besides Anthropic, OpenAI and Google.

## Run it

Python 3.8 or later, standard library only.

```
python fetch_days.py data dates.txt
python catch_pilot.py data examples.txt
```

`fetch_days.py` downloads about 300 MB and pauses between requests. `examples.txt` gets a random sample of matches from each detector for reading by hand.

The API serves live data, so the agent list and counts may drift slightly from `results.txt`.
