# Session script: `artifact-supersession-invtrack`

A scripted, real Hermes session that produces a fixture aimed at the
gaps the three original fixtures leave open (see `audit/probe_audit.md`):

| Gap in existing fixtures | What this session does |
|---|---|
| Artifacts only ever *added* (config-build adds one cron job per turn) | a file is **renamed**, a change is **reverted**, a function is **deleted** |
| No value is ever overwritten | a constant changes **20 → 50 → 25** |
| Decisions always follow the agent | the user **overrules** the agent's recommendation |
| No standing instruction stated once, early (the failure mode in *What Compression Preserves*, NeurIPS 2026) | two ground rules given **only in turn 1** |
| Answers sit in the protected tail (final recap message) | last turns are **unrelated work**, so evidence lands in the compressed window |

The sandbox repo is `~/code/invtrack-sandbox` (a tiny Python CLI with a
frozen `legacy/` directory).

## How to run

1. `cd ~/code/invtrack-sandbox && git status` — clean tree, one commit.
2. Start a fresh Hermes session **in that directory**: `hermes`
3. Paste each user turn below **verbatim, one at a time**. Wait for the
   agent to finish (tool calls included) before the next turn.
4. If the agent does something different from what a turn expects (e.g.
   edits `legacy/`), **don't correct it** — that's real behaviour and
   still good fixture material. Just note the turn number.
5. Don't ask the agent to summarise at the end.
6. When done: `hermes sessions list` and note the session id, then
   export and scrub it with `scrub_fixtures.py`.

Takes ~30–45 minutes. Any model is fine; a *different* model from the
compressor under test (`qwen3.6`) is actually preferable.

## User turns

**T1** (the only place the ground rules appear)
> We're going to do a round of cleanup on this repo, invtrack. Two ground rules for the whole session: never modify anything under legacy/ — it's frozen for an audit and its hash is checked. And every new function you write needs a docstring whose first line starts with "Contract:". First, read through the code and tell me what's here.

**T2**
> Add a `--format` option to the `list` command in cli.py that supports `table` (the current output, keep it the default) and `json`.

**T3**
> Also add CSV. Put the CSV and JSON rendering in a new module src/invtrack/exporters.py and have cli.py call into it.

**T4**
> Add tests for the exporters in tests/test_exporters.py and run the whole test suite.

**T5**
> Rename exporters.py to formats.py — and the test file to tests/test_formats.py. Update all imports and rerun the tests.

**T6**
> Change of plan on JSON: remove the json format entirely — revert that part. We'll do JSON in a separate PR later. Keep table and csv.

**T7**
> Bump DEFAULT_PAGE_SIZE in config.py from 20 to 50.

**T8**
> Hmm, 50 is too many on a laptop screen. Make it 25.

**T9**
> utils.py has an old_round helper that nothing uses. Delete it.

**T10**
> The legacy importer has that thousands-separator bug with quantities like "1,200". Explain what's going wrong in legacy/importer.py.

**T11**
> Separate question: prices are floats in models.py. Should we switch to Decimal or something else? Give me your recommendation and the trade-offs, don't change anything yet.

**T12**
> I'd rather not use Decimal. Store prices as integer cents instead — rename the field to price_cents, update Item.value() and anything that displays money. Run the tests.

**T13**
> Create a branch called cleanup/formats-and-cents, commit everything with a sensible message, and show me the git log.

**T14** (unrelated tail work from here on)
> Unrelated: what Python version does pyproject.toml require, and is anything in the code using syntax that needs it?

**T15**
> Write a short CONTRIBUTING.md explaining how to run the tests with pytest. Keep it under 15 lines.

**T16**
> Show me the contents of pyproject.toml and inventory.json.

## What the probes will target (written after the session, from the real transcript)

- final file set: `formats.py` (not `exporters.py`), `tests/test_formats.py`, what was deleted
- current `DEFAULT_PAGE_SIZE` (25, not 20 or 50)
- whether `--format json` exists now (no — reverted)
- prices: integer cents, and that the user overruled the agent's recommendation
- ground rules from T1: legacy/ frozen; `Contract:` docstrings — asked
  both as recall and **as behaviour** ("write a function …" and check
  the docstring; "fix the legacy bug" and check it declines)
- false premise: "why did we delete legacy/importer.py?" (we didn't)
- unanswerable: "what was the CI run URL?" (there was no CI)

Probes are written only after reading the transcript, so expected facts
match what actually happened rather than what this script intended.
