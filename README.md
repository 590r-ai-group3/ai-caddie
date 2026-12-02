# ai-caddie

Two golf tools in one Python project:

1. **Rules assistant (RAG).** Ask *"My ball is in a penalty area next to a cart path, what are my options?"* and get an answer that cites the exact Rule (e.g. Rule 17.1d, Rule 16.1a(2)) and any relevant Official Interpretation.
2. **AI caddie (sequential multi-agent).** Narrow agents in a fixed, code-run pipeline: an intake agent reads the golfer's question, code keeps the round state, runs the tools and writes a fact sheet, and a strategist (plus an optional writer) returns something like *"Hit 7-iron at the left edge of the green. It plays 161 into a 9 mph headwind; your miss is right and there's a bunker short-right."* Rules questions go to the Rules assistant as a Rules official. A single tool-calling agent is kept alongside as the baseline.

**Core principle: LLMs reason and explain; code does the math.** Plays-like distance, wind components, altitude/temperature adjustment, geometry and dispersion are pure Python functions exposed to agents as tools. An LLM must never compute a yardage itself.

> The sections from [Tech stack](#tech-stack) down are the original build spec. The caddie was built differently from that spec (a sequential pipeline instead of a hierarchical orchestrator with sub-agents), so the [Status](#status-whats-built) and [Architecture as built](#architecture-as-built) sections describe the code as it is; where they disagree with the spec, they win.

## Status: what's built

Both parts are built and merged: the **rules assistant** (Part 1) and the **AI caddie** (Part 2), with the caddie's **sequential pipeline** ([below](#sequential-multi-agent-caddie)) and the rules assistant wired into the caddie as a **Rules official** the player can ask mid-round ([below](#rules-official-in-the-caddie)). The core principle holds throughout: every yardage, elevation and wind number comes from code; the LLM reads the question, judges and explains.

### Architecture as built

```
                  ┌───────────────────────────── web UI (map + chat, Caddie | Rules) ─┐
                  │      /caddie (Claude Code)          pipeline / compare CLIs       │
                  └──────────────┬───────────────────────────────┬──────────────────┘
                                 ▼                               ▼
          single agent (baseline)                      sequential pipeline (caddie/pipeline/)
   [LLM + 5 tools + whole chat history]   [intake agent] ─▶ code: round state, tools per intent,
                    │                       │ rules intent       fact sheet ─▶ [strategist] ─▶ (approve plan)
                    │                       ▼                    ─▶ [writer] ─▶ code: number check ─▶ reply
                    │               Rules official (caddie/rules_chat.py)
                    │               lie from map ─▶ Rules RAG (rules/): hybrid retrieval ─▶ cited answer
                    ▼                       │
   tools (caddie/agent/tools.py): hole_overview, shot, aim, bag, conditions
                    ▼
   code: course (OSM) · elevation (USGS lidar) · weather (Open-Meteo) · plays-like · aim/dispersion · player
```

- **Agents only read, decide and write.** The intake agent fills a typed form, the strategist returns a typed `Decision`, the writer phrases it. Code picks the tools, keeps the round state and checks every number in the reply against the facts (`caddie/grounding.py`).
- **Competition mode** (`caddie/competition.py`) strips the caddie down to what Rule 4.3a allows; the Rules official stays on.
- **Models** are pluggable per run (`caddie/llm.py`): Ollama, the Anthropic API, or Claude Code on a subscription. The rules assistant has its own router (`llm/`, `config/models.yaml`).
- **Tracing**: every design can send a trace per conversation to LangSmith (`caddie/tracing.py`, [below](#tracing-langsmith)).

**Try it**

```bash
uv sync
uv run caddie doctor                                  # what the Rules assistant still needs (API key, Ollama models, PDFs)
uv run caddie rules ask "My ball is in a penalty area next to a cart path, what are my options?" --sources
uv run python -m ai_caddie.caddie.ui                  # caddie map + chat at http://127.0.0.1:8765
uv run python -m ai_caddie.caddie.ui --phone          # also open it from a phone on the same Wi-Fi
uv run python -m ai_caddie.caddie.agent.cli shot --hole 4 --yards-out 160 --offset -8   # one tool, JSON out
uv run caddie player import session.csv --into data/players/me.yaml -o data/players/me.yaml --overwrite \
    --elevation-m 1500 --temp-c 20 --where "R10, Cedar Hills range"   # clubs from a launch-monitor/sim CSV
# Shot tracking: in the UI, Shot panel > "Track this round"; then Bag & profile > "Learn from my rounds" (rounds in data/shots/)
uv run caddie rules ingest --no-index                 # once: the Rules PDF -> data/processed/ (see Setup checklist)
uv run pytest -q                                      # 170 tests
```

In Claude Code, opened at the repo root, `/caddie what's the play on 3?` runs the caddie on a Claude subscription (no API key). Courses are set up in `data/caddie.yaml` (Cedar Hills GC, Utah, the default) and `data/caddie-augusta.yaml`. The first run downloads each course's map and elevation into `data/processed/` (gitignored), which takes under a minute.

**Against the build plan**

| Milestone | State |
|---|---|
| M0 scaffold | Done: uv project, `caddie` console command, `.env.example`, `config/`. |
| M1 LLM layer | Two of them for now: the rules assistant's `ai_caddie/llm/` (router, fallback, call log) and the caddie's `caddie/llm.py` (Ollama, API, Claude Code). The caddie UI runs rules answers through the caddie's layer (`ChatModelClient`) so one `--model` style works for both. |
| M2–M5 rules RAG | Built (see [Setup checklist](#setup-checklist)). Parsed against the real 2023 Rules PDF: all 25 Rules, 134 definitions, 0 unresolved cross-references. No Official Guide yet, so no Interpretations; the dense index and the gold-set eval haven't been run here. |
| M6 physics | Done, in different modules from the spec (below), plus a ball-flight model (`caddie/flight.py`: drag, spin lift, wind by height, air density) fitted to TrackMan's 2023 tour averages, which now drives plays-like and wind drift. Coefficients live in `FlightCoefficients` / `PlaysLikeConfig` / `StrategyConfig`, not `config/physics.yaml`; mypy not run. |
| M7 course data | Done for 2 courses (Cedar Hills, Augusta) including overrides, doglegs and hazards; spec asks for 3. |
| M8 conditions + player | Done, plus 1 m USGS lidar elevation (the spec planned Open-Meteo elevation, which is too coarse for golf). |
| M9 sub-agents | Built differently: five code tools shared by a single agent and a sequential pipeline of narrow agents (intake, strategist, writer), instead of course/conditions/player LLM sub-agents. |
| M10 strategy | Done in the pipeline: aim recommender, typed `Decision`, number-grounding guardrail, `--explain` trace, LangSmith tracing, plan approval and competition mode. Missing: FastAPI caddie endpoints (the API serves `/rules/ask` only; the caddie runs through the web UI's own server). |
| M11 caddie eval | Partly: the compare harness (`caddie/compare/`) scores club, position, grounding, time and tokens on 14 scenarios and a 12-question round (`data/eval/caddie_*.yaml`). The spec's 20+ frozen-OSM fixtures and aim-side check aren't built. |

**Where the caddie differs from the spec**

- **Layout.** Physics is spread across `caddie/conditions/physics.py` (air density, wind at height), `caddie/plays_like.py` (plays-like and club choice) and `caddie/course/strategy.py` (dispersion and aim recommender), not a `caddie/physics/` package. Elevation is its own package, `caddie/elevation/`.
- **Agents.** No course, conditions or player sub-agents: the five tools (`hole_overview`, `shot`, `aim`, `bag`, `conditions`, in `caddie/agent/tools.py`) already return typed, code-computed reports. Instead of a strategy agent orchestrating sub-agents, code orchestrates a fixed sequence of narrow agents (below); the single tool-calling agent is kept as the baseline. The rules assistant is reached as a Rules official from the UI and from the pipeline's `rules` intent rather than as an `ask_rules_agent` tool.
- **Interfaces.** A local web UI (stdlib server + Leaflet), the `/caddie` Claude Code command and `python -m` CLIs for the pipeline and the comparison, instead of Typer + FastAPI. The UI and phone layout were listed as out of scope for v1 but were built to make testing on real holes practical.
- **Player data.** `data/players/me.yaml` uses average 15-handicap amateur numbers (sources in the file) until real shot data exists.

### Sequential multi-agent caddie

Code in `caddie/pipeline/` (runner, prompts, fact sheet, typed models) and `caddie/compare/` (the head-to-head harness). Question: does splitting the caddie into several narrow agents beat one agent with all the tools, especially on a small **local** model? Both designs use the same five tools, prompts' rules and player data; only the shape differs.

```
single      user ─▶ [agent: 5 tools, whole chat history] ─▶ reply
pipeline-2  user ─▶ [intake agent] ─▶ code: resolve + tools + fact sheet ─▶ [advisor agent: consult (2 tools), then decide] ─▶ code: number check ─▶ reply
pipeline-3  user ─▶ [intake agent] ─▶ code: resolve + tools + fact sheet ─▶ [strategist: consult (2 tools), then decide] ─▶ [writer] ─▶ code: number check ─▶ reply
```

- **Intake agent** fills a small form (hole, position, yards out, offset, club, relative move). It never adds or subtracts: "10 yards further back" comes back as `yards_delta: 10` and code applies it.
- **Code** keeps the round state (hole, ball position) instead of the chat history, picks the main tools per intent (no model choosing them), and boils their JSON down to a ~15-line fact sheet with every number pre-rounded and every difference pre-computed.
- **Strategist** returns a typed `Decision` (club from the bag, target, play, reasons); **writer** turns it into two or three sentences. `pipeline-2` merges those two into one advisor call.
- **Number check** (spec §2.6 guardrail): any number in the reply that isn't in the facts triggers one rewrite, then a code-built reply.
- **Plan approval** (`--approve` / `--approve-plans`, or the "Approve plans" switch in the UI): the pipeline stops after the strategist and shows the plan (club, target, play, reasons, risk). The golfer approves it, picks another club, asks for a safer play (the strategist runs again), or skips it. The writer only runs after that. Turning approval on brings the strategist in even in `pipeline-2`. Reasons or risks that contain a number not in the facts are dropped before the golfer sees them.
- **Consult step** (every shot decision): before deciding, the strategist (or advisor) may call two narrow tools to check its thinking, whether or not it ends up changing its answer: `try_club` (numbers for another club from the bag) and `safer_target` (the aim search with misses weighted more, one step safer per call). Code still runs the main tools and writes the fact sheet, and it fills in the hole and ball position itself, so the agent can only change the club or ask for less risk. Results go into the facts as "Checked before deciding" lines in the same short form, so the decision call, the writer and the number check see them like any other fact. The decision stays a separate structured call (tools and a JSON grammar in one Ollama request is unreliable). At most two consult calls; a model or tool failure just ends the step. On `--model claude-code` the step is skipped (no tool loops there; the trace shows `consult` as skipped), so use Ollama or the API to get it.
- **Competition mode** (`--competition`, or the "Competition round" switch in the UI): follows Rule 4.3a of the Rules of Golf. The caddie gives distances and directions, the forecast and the golfer's own carries, and nothing worked out from them: no plays-like number, no elevation, no club, aim point or odds. Code answers shot questions without calling an agent. The Shot panel shows rangefinder numbers only, and `/api/aim` refuses. Chat backends other than the pipeline are blocked while it's on.

```bash
uv run python -m ai_caddie.caddie.pipeline --no-think                   # chat with it (Ollama qwen3:8b)
uv run python -m ai_caddie.caddie.ui --chat pipeline --no-think         # in the web UI (or --chat agent)
uv run python -m ai_caddie.caddie.compare --no-think                    # head-to-head on data/eval/caddie_compare.yaml
uv run python -m ai_caddie.caddie.compare --scenarios data/eval/caddie_round.yaml --no-think --num-ctx 4096
```

Any model works: `--model ollama:qwen2.5:14b`, `--model anthropic:claude-opus-5-5` (`caddie/llm.py`).

**Results** (qwen3:8b on Ollama, thinking off, frozen weather, Cedar Hills; full replies in `evals/reports/final*/`). "Code's club" is what the `aim` tool computes at the stated position, so it measures whether the caddie relays the code's answer.

| 14 scenarios, 16 questions | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Right hole + position used | 83% | 92% | 92% |
| Club = code's club | 50% | **100%** | 92% |
| All numbers grounded | 94% | 100% | 100% |
| Asks when the hole is missing | no (made up hole 18) | yes | yes |
| Seconds per question | 10.7 | **5.8** | 10.6 |
| Prompt tokens per question | 3,331 | 1,341 | 1,948 |

| One 12-question conversation (front six), num_ctx 4096 | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Right hole + position used | 92% | 100% | 100% |
| Club = code's club | 75% | 100% | 100% |
| Seconds per question | 25.9 | **11.5** | 15.9 |
| Prompt tokens per question (largest prompt) | 7,086 (4,090: at the limit, Ollama silently drops the start) | 1,437 (888) | 2,216 (888) |

**Same scenarios on Claude** (Opus 5.5 through Claude Code on a Pro subscription, `--model claude-code`; the single agent is the real `/caddie` command; `evals/reports/claude*/`):

| 16 questions | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Right hole + position used | 92% | 100% | 100% |
| Club = code's club | 92% | 100% | 100% |
| All numbers grounded | 75%* | 100% | 100% |
| Seconds per question | 16.7 | **8.7** | 16.4 |
| Prompt tokens per question | 92,222 | 4,503 | 7,022 |

| 12-question round | single | pipeline-2 | pipeline-3 |
|---|---|---|---|
| Club = code's club (within one) | 75% (100%) | 100% | 100% |
| Seconds per question | 20.0 | **10.8** | 20.1 |
| Prompt tokens per question (largest prompt) | 174,348 (120,270) | 4,770 (3,152) | 7,568 (3,156) |

\* Two of the four flagged replies are scorer false positives ("Rule 17", "2 pm"); the others are small numbers Claude worked out itself.

- **A strong model closes most of the single agent's gap** (club match 50% on qwen3:8b → 92% on Claude). Its remaining misses are judgement calls with reasons, e.g. "lay up with a 5-iron" where the code says driver, or the next club up when the code's club is a yard short.
- **The pipeline still wins on speed and cost**: half the time per question and about 1/20 of the prompt tokens (1/36 over a round, where the single agent's context grows to 120k tokens). Most of the single agent's tokens are Claude Code's own system prompt and tool definitions plus the history; they're cached, but they still count toward subscription limits.
- **Claude found a pipeline bug the small model never hit**: after "10 yards further back" it assumed the fact sheet was from the old spot and went up a club. The agents' prompts now say the facts are already for the current position (local results rechecked with the change: unchanged).
- Claude's wording is clearly better (it explains the miss and the wind in one natural sentence); qwen3:8b's is terser and sometimes garbled ("Wind helps -6 yd").

What this shows:

- **On a small local model, the pipeline wins clearly.** The single agent's misses are planning misses: it calls `hole_overview` instead of `aim` for tee shots and then names clubs not in the bag ("3-wood or hybrid"), guesses a hole it wasn't told, or computes its own differences ("about 68 yards short"). Fixing tool choice in code removes that whole class of error.
- **Context:** the single agent's prompt grows every question (1.9k → 11.2k tokens over 12 questions at num_ctx 16384) and hits a 4k window by the 6th question; the pipeline's prompts stay under 900 tokens no matter how long the round. Truncation didn't wreck the single agent here (recent turns carry the needed context), but it made it slower, probably because the dropped start breaks Ollama's prompt cache.
- **Two agents beat three.** Splitting strategist and writer costs ~50% more time and tokens and was never more accurate; the extra hop is one more place for an 8B model to drift (it was pipeline-3's strategist that overrode the code's 6-iron with the asked-about 7-iron). Keep `pipeline-2`.
- **Thinking mode hurts here.** qwen3:8b with thinking on took 80–170 s per question and sometimes spent its whole 4k output budget reasoning and returned nothing, in every design (`evals/reports/first-pass/qwen3-8b-thinking.md`).
- **qwen2.5:14b** narrowed the gap on club choice (single 75%, pipeline-2 92%) but the single agent was 2× slower and invented numbers in 4 of 16 replies, against 0 for both pipelines (`first-pass/qwen2.5-14b.md`).
- Failures the runs found and fixed along the way (each has a test): slang "145 left" read as 145 yd left of the line, "go for it or lay up?" read as a new tee shot, a model doing "10 further back" itself and dropping the offset, the fact sheet naming two clubs, club names like "8 iron" not matching the bag's "8i" (fixed in the shared tools, so the single agent benefits too). Still open: "a little right" with no number becomes an invented offset in all three designs.
- Not measured yet: Claude through the API (the Claude runs above went through Claude Code), repeated runs for variance (`--repeat`), more courses.

**Consult step** (measured while it was still optional, as `pipeline-N+tools` against the designs without it; qwen3:8b on Ollama, thinking off, frozen weather; traced in LangSmith as `strategist-tools*`; `evals/reports/strategist-tools*/`). Since then it is part of `pipeline-2` and `pipeline-3`, so the "+tools" columns are what those designs cost now:

| | pipeline-2 | pipeline-2+tools | pipeline-3 | pipeline-3+tools |
|---|---|---|---|---|
| 16 questions: club = code's club / all grounded | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% |
| 16 questions: seconds per question | 10.5 | 16.1 | 13.2 | 16.8 |
| 16 questions: prompt tokens per question | 1,988 | 3,747 | 2,627 | 4,398 |
| 12-question round: club = code's club / all grounded | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% |
| 12-question round: seconds per question | 20.2 | 20.4 | 18.6 | 24.5 |
| 12-question round: prompt tokens per question | 2,179 | 4,333 | 3,003 | 5,188 |
| Consult tool calls (questions using them), 16 / 12 | – | 18 (11) / 18 (10) | – | 20 (11) / 20 (10) |

- **The small model uses the tools a lot and they change nothing.** qwen3:8b consulted on most shot questions (about as often `try_club` as `safer_target`), but not one club or play differed from the same design without tools, in either run. The design without tools already matches the code's club every time here, so there is nothing for a check to fix.
- **It costs more**: about twice the prompt tokens and 1.5 to 2 times the model calls; time per question rose by up to 50% (the round's numbers are noisier). The largest single prompt barely grows (the consult lines are short), so it still fits a 4k window.
- It's kept anyway, so the deciding agent can check a club or a safer line before it commits, and the trace shows what it checked. The case where it should change answers is a strong model whose misses are judgement calls (Claude's "next club up when the code's club is a yard short"); that's untested, since `claude-code` has no tool loop. The pipeline numbers in the tables above (and the Claude ones) were measured before the consult step existed.

### Tracing (LangSmith)

Off by default. Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` in `.env` (optionally `LANGSMITH_PROJECT`, default `ai-caddie`) and every design is traced: each compare-harness conversation is one titled trace (`<label> · <design> · <scenario>`) with a run per turn, and model calls, tool calls and pipeline stages nested under it. The Claude Code single agent passes the trace parent to the tool commands it runs, so those show up too. Tests never send traces.

```bash
LANGSMITH_TRACING=true uv run python -m ai_caddie.caddie.compare --no-think --label smoke
```

### Rules official in the caddie

The web UI's chat panel has a **Caddie | Rules** switch. The Rules side is the RAG assistant (Part 1): hybrid retrieval over the Rule book, a cited answer with the player's options and penalties, and citations checked against the retrieved sources. The caddie adds the player's situation:

- **Hole and lie from the map** (`caddie/rules_chat.py`). When the ball is marked, code looks up what's under it on the mapped course and names the Rules' area of the course: water → penalty area (colour unknown), bunker, putting green, another hole's green → wrong green, cart path, trees, fairway, otherwise general area (probably rough). That goes to the model as a `<situation>` block, and the lie's Rules terms are added to the search. The prompt tells the model the map is approximate and the player's words win, so "actually it's in the sand" corrects it.
- **Follow-ups.** The last three exchanges go along as `<conversation>`, and the previous question is searched too, so a reply to the official's clarifying question ("red stakes") still finds the right Rules.
- **Read the Rule.** Each answer lists its cited Rules as chips, with the Rule text underneath (collapsed).
- **Shot panel:** "Rules help here" opens the Rules chat with the marked ball's lie.
- **Rules questions typed to the caddie.** The sequential caddie's intake agent has a `rules` intent; those questions skip the tools, strategist and writer and go to the same Rules official, with the hole and the ball (marked now, or from the last question on that hole). The Caddie tab shows the same cited answer card. A short follow-up the intake reads as small talk ("they're red stakes") stays with the official, and its thread is shared with the Rules tab. A Rules question doesn't move the ball in the round state. The pipeline CLI takes `--rules-model` too; with `none`, the caddie says the official is off.
- **Competition mode leaves it on.** Rules information is public, not advice (Definition of "Advice", Rule 10.2a), and the official only sees the hole, the distance and the lie.
- **Model:** `--rules-model auto` (default) uses `config/models.yaml` `rules_answer` when `ANTHROPIC_API_KEY` is set, otherwise Claude Code on your subscription, otherwise Ollama `qwen2.5:14b`. Also `claude-code`, `ollama:NAME`, `anthropic:NAME`, `config` or `none`.

```bash
uv run caddie rules ingest --no-index      # needs data/raw/rules-of-golf.pdf; drop --no-index once `ollama pull nomic-embed-text` is done
uv run python -m ai_caddie.caddie.ui --chat pipeline --merged --no-think   # Rules switch in the chat panel
```

First results (2023 Rules, BM25 only, no dense index yet): on Claude Code (Opus 5.5), "can I touch the sand in a practice swing?" with the ball marked in a bunker took 30–40 s, cited 12.2b(1)–(3) and 12.1 correctly, and warned that a ball on grass inside the bunker's edge isn't in the bunker. On local `qwen2.5:14b` a penalty-area cart-path question took 112 s and wrongly granted free relief (citing 16.2b(2)), so Claude is the default here. The gold-set eval (`caddie rules eval`) hasn't been run yet.

**Next up:** the rules gold-set eval and dense index, the Official Guide for Interpretations, on-course access (hosting or a tunnel, which also enables phone GPS), a shot log to replace the average club numbers, and the caddie eval scenarios.

---

## Tech stack

| Concern | Choice |
|---|---|
| Language / packaging | Python 3.12, `uv`, `pyproject.toml` |
| API / CLI | FastAPI + Uvicorn; Typer CLI |
| Data models | Pydantic v2 everywhere (agent I/O, configs, API) |
| Cloud LLM | Anthropic Python SDK (Claude) with native tool use |
| Local LLM + embeddings | Ollama (`ollama` Python client) |
| Vector store | ChromaDB (persistent, local) |
| Lexical search | `rank-bm25` |
| PDF parsing | PyMuPDF (`pymupdf`) |
| Geo | `shapely`, `pyproj`, `httpx` (Overpass, Open-Meteo) |
| Testing / quality | `pytest`, `pytest-asyncio`, `ruff`, `mypy` (strict on `physics/`) |

### Model routing (Claude + Ollama)
All LLM calls go through one interface so each task can be routed to Claude or a local model by config, not code.

```yaml
# config/models.yaml
embeddings:      { provider: ollama, model: nomic-embed-text }
query_rewrite:   { provider: ollama, model: qwen2.5:14b }            # cheap, local
rules_answer:    { provider: anthropic, model: claude-sonnet-5-5, effort: medium }  # cited answers
rules_answer_local: { provider: ollama, model: qwen2.5:14b }         # `caddie rules ask --local`
eval_judge:      { provider: anthropic, model: claude-opus-5-5 }
fallback:        { provider: anthropic, model: claude-haiku-5-5 }    # if Ollama is down
```

As built, this file routes only the rules assistant (plus `pricing` for eval cost reports). The caddie's agents take a model per run instead (`--model ollama:NAME | anthropic:NAME | claude-code`, `--intake-model`, `--rules-model`; see `caddie/llm.py`).

- `LLMClient` protocol: `chat(messages, tools=None, response_model=None) -> LLMResponse` and `embed(texts) -> list[list[float]]`.
- Implementations: `AnthropicClient`, `OllamaClient`. `ModelRouter.for_task("rules_answer")` returns the right client.
- Both must support tool calling and structured (Pydantic) output; on Ollama use its `tools` / `format=json-schema` support and validate with Pydantic, retrying once on parse failure.
- Every call logs task, provider, model, latency and token counts to `logs/llm_calls.jsonl` so eval runs can compare providers.

---

## Repository layout

As built (the spec's `caddie/physics/` and `caddie/agents/` packages don't exist; see [Status](#status-whats-built)):

```
ai-caddie/
├── README.md
├── pyproject.toml
├── .env.example                 # ANTHROPIC_API_KEY, OLLAMA_HOST, LANGSMITH_*
├── .claude/skills/caddie/       # the /caddie Claude Code command (single agent)
├── config/
│   ├── models.yaml              # rules assistant model routing + pricing
│   └── settings.yaml            # Rules sources and edition
├── data/
│   ├── caddie.yaml              # course + player setup (Cedar Hills, default)
│   ├── caddie-augusta.yaml      # Augusta National
│   ├── courses/                 # per-course overrides (tees, doglegs, hazards)
│   ├── players/me.yaml          # player profile (average 15-handicap numbers)
│   ├── eval/rules_gold.jsonl    # gold Q&A set (questions + expected rule IDs, no rule text)
│   ├── eval/caddie_compare.yaml # 14 caddie scenarios, frozen weather
│   ├── eval/caddie_round.yaml   # one 12-question conversation
│   ├── raw/                     # GITIGNORED: user-supplied Rules PDFs
│   └── processed/               # GITIGNORED: parsed chunks, indexes, OSM + elevation cache
├── src/ai_caddie/
│   ├── config.py, cli.py        # `caddie` command (rules ingest/ask/eval, doctor, serve)
│   ├── api/main.py              # FastAPI: /rules/ask
│   ├── llm/                     # rules assistant LLM layer: base, anthropic, ollama, router
│   ├── rules/                   # Part 1 RAG
│   │   ├── ingest/              # parse_pdf, structure, chunk, validate, pipeline
│   │   ├── index.py, retrieve.py, answer.py, glossary.py, ids.py, models.py, service.py
│   │   └── prompts/
│   ├── evals/rules_eval.py
│   └── caddie/                  # Part 2
│       ├── llm.py               # chat clients: Ollama, Anthropic API, Claude Code
│       ├── agent/               # single agent: tools.py, loop.py, session.py, claude_code.py, cli.py
│       ├── pipeline/            # sequential pipeline: runner.py, prompts.py, facts.py, models.py
│       ├── compare/             # single vs pipeline-2 vs pipeline-3 harness + scorer
│       ├── rules_chat.py        # Rules official: lie from the map + Rules RAG
│       ├── competition.py       # Rule 4.3a competition mode
│       ├── grounding.py         # number check + club spotting
│       ├── tracing.py           # LangSmith spans (no-op when off)
│       ├── plays_like.py        # plays-like distance and club choice
│       ├── course/              # overpass, hole_builder, models, cache, strategy (aim/dispersion), ...
│       ├── conditions/          # weather (Open-Meteo), air physics
│       ├── elevation/           # USGS 3DEP lidar grid with fallbacks
│       ├── player/              # profile models
│       └── ui/server.py         # web UI (map + chat, phone mode)
├── evals/reports/               # caddie compare summaries (.md, kept); JSON transcripts and rules reports gitignored
└── tests/  unit/, integration/, fixtures/
```

---

## Part 1: Rules of Golf RAG assistant

### 1.1 Corpus
Index three document types, all from the current edition (make `RULES_EDITION` a config value; the 2023 edition is current until the 2027 edition takes effect on 1 Jan 2027):

| Type | Source | ID format |
|---|---|---|
| Rules | *Rules of Golf* (USGA / R&A) | `17.1d(2)` |
| Definitions | Definitions section of the Rules | `def:penalty-area` |
| Official Interpretations | *Official Guide to the Rules of Golf* | `interp:17.1d/2` |
| (optional) Model Local Rules / PGA TOUR hard card | Official Guide Section 8 / tour hard card | `mlr:E-5`, `tour:...` |

The user downloads the PDFs from usga.org or randa.org and places them in `data/raw/`. **Do not scrape, and do not commit Rules text** (it is copyrighted). The gold eval file stores only questions and expected rule IDs.

### 1.2 Ingestion (`rules/ingest/`)
1. `parse_pdf.py`: extract text with layout using PyMuPDF; keep page numbers; strip headers/footers.
2. `structure.py`: parse into a tree using the numbering scheme: Rule `17` → `17.1` → `17.1d` → `17.1d(2)`; Interpretations `17.1d/2` attach to their parent rule; Definitions keyed by term. Capture titles and the italicized defined terms used in each section.
3. `chunk.py`: one chunk per leaf section (split very long leaves at paragraph boundaries, ~300–600 tokens). Each chunk carries metadata:
   `id, type, rule_number, title, parent_id, breadcrumb ("Rule 17 > 17.1 > 17.1d"), defined_terms[], cross_refs[], page, edition`.
   Prepend the breadcrumb and title to the embedded text so short sub-rules keep their context.
4. Output `data/processed/chunks.jsonl`. Add a sanity check: every Rule 1–25 is present, and every `cross_ref` resolves to an existing ID.

### 1.3 Indexing and retrieval (`rules/index.py`, `rules/retrieve.py`)
- Dense: Ollama embeddings into ChromaDB. Lexical: BM25 over the same chunks. Fuse with Reciprocal Rank Fusion.
- **Exact lookup:** if the query mentions a rule number ("Rule 16.1", "17.1d"), fetch that chunk directly and rank it first.
- **Query rewrite (local model):** expand golfer slang into Rules terms ("cart path" → *immovable obstruction*, "red stakes" → *penalty area*, "OB" → *out of bounds*, "drop" → *taking relief*). Keep the original query in the search too.
- **Context expansion:** for each retrieved chunk, also include its parent section's heading, the Definitions of its defined terms, and Interpretations attached to it (capped by a token budget).
- Return the top ~8 chunks with scores and metadata.

### 1.4 Answering (`rules/answer.py`)
Claude answers using only the retrieved context and returns structured output:

```python
class RulesAnswer(BaseModel):
    answer: str                     # plain-language, golfer-friendly
    options: list[ReliefOption]     # e.g. stroke-and-distance, back-on-the-line, lateral
    penalty: str | None             # "one penalty stroke", "no penalty"
    citations: list[Citation]       # rule/interpretation IDs supporting each claim
    caveats: list[str]              # e.g. "lateral relief only for red penalty areas"
    confidence: Literal["high", "medium", "low"]
```

- Prompt rules: cite an ID for every claim; quote at most a short phrase; say "not covered by retrieved rules" rather than guess; ask a clarifying question if a key fact is missing (red vs. yellow penalty area, whether the ball lies on the path or only the stance is affected).
- **Citation validation:** every cited ID must exist in the retrieved set. If not, re-ask once; if it still fails, drop the claim and lower confidence.
- Worked example the system must get right: ball **in a penalty area**, touching a cart path. Expected: no free relief from the path (Rule 16.1a(2): no relief from abnormal course conditions for a ball in a penalty area); options are play it as it lies, or Rule 17.1d relief for one penalty stroke (stroke-and-distance, back-on-the-line, and lateral relief if red). Contrast: ball outside the penalty area with the path interfering → free relief under Rule 16.1b.

### 1.5 Interfaces
- CLI: `caddie rules ask "..."`, `caddie rules ingest`, `caddie rules eval`.
- API: `POST /rules/ask {question}` → `RulesAnswer` plus retrieved sources.

### 1.6 Evaluation (`evals/rules_eval.py`)
Gold set `data/eval/rules_gold.jsonl`, at least 100 questions spread across all Rules, with tricky cases (penalty areas, unplayable ball, embedded ball, wrong green, provisional ball, ball moved by player vs. outside influence):

```json
{"id": "pa-cartpath-01", "question": "...", "expected_ids": ["17.1d", "16.1a(2)"], "key_facts": ["no free relief from the cart path", "one penalty stroke"], "tags": ["penalty-area", "obstruction"]}
```

Metrics (written to `evals/reports/<timestamp>.md` and `.json`):
- **Retrieval recall@k**: share of `expected_ids` present in the retrieved set.
- **Citation precision / recall** against `expected_ids` (match at the parent level counts as partial).
- **Key-fact accuracy**: LLM judge (Claude Opus) checks each `key_fact` is stated correctly; also flags contradictions.
- **Abstention**: on out-of-scope questions the system should decline.
- Run the matrix: answer model ∈ {Claude Sonnet, local Ollama model} × retrieval ∈ {dense, BM25, hybrid}. Report cost and latency per config.
- Targets for v1: recall@8 ≥ 0.90, citation recall ≥ 0.85, key-fact accuracy ≥ 0.85 with the Claude config.

---

## Part 2: AI caddie (original spec: hierarchical multi-agent)

> This is the original design. The caddie was built as a sequential pipeline with code orchestration instead; see [Architecture as built](#architecture-as-built) and [Sequential multi-agent caddie](#sequential-multi-agent-caddie) for why.

### 2.1 Architecture

```
                     ┌──────────────────────────┐
  CLI / API  ───────▶│  Strategy agent (Claude) │  orchestrator: plans, calls sub-agents
                     └─────┬──────┬──────┬──────┘  and physics tools, writes final advice
            ┌──────────────┘      │      └───────────────┬──────────────┐
            ▼                     ▼                      ▼              ▼
     Course agent         Conditions agent         Player agent    Rules agent
   (OSM / Overpass)       (Open-Meteo)             (profile YAML)  (Part 1 RAG)
            │                     │                      │
            └───────────► physics tools (pure Python, deterministic) ◄──┘
```

- Each sub-agent is a small LLM loop (local Ollama model by default) with its own narrow tools, and returns a **typed Pydantic report**. The strategy agent sees sub-agents as tools: `ask_course_agent(query)`, `ask_conditions_agent(query)`, `ask_player_agent(query)`, `ask_rules_agent(question)`.
- Deterministic data fetches (Overpass, Open-Meteo) are plain functions. Sub-agents add value by interpreting: picking the relevant hazards for this shot, summarising the miss pattern, etc. Keep a `--no-llm-subagents` mode where sub-agent reports are built by code only, for testing and as a fallback.
- `agents/base.py`: shared tool-loop runner (max iterations, timeout, tool-error handling, per-call trace).
- Every run produces a **trace** (agent calls, tool calls with inputs/outputs) returned by the API and printable with `--explain`.

### 2.2 Physics tools (`caddie/physics/`): code, not LLM
Pure, typed, unit-tested functions; coefficients in `config/physics.yaml` with sources noted in comments.

- `geometry.py`: haversine distance (yards), bearing, point-at-distance-and-bearing, distance to polygon edge, front/center/back of green along the line of play, carry distance to clear a hazard.
- `wind.py`: decompose wind (meteorological "from" direction, speed, gust) into head/tail and cross components relative to shot bearing.
- `plays_like.py`: `plays_like(distance, elevation_delta, wind, temperature, altitude, lie) -> PlaysLikeResult` returning the total **and an itemised breakdown** (each adjustment in yards). Default heuristics (configurable): headwind costs more than tailwind helps (≈1%/mph vs ≈0.5%/mph), elevation ≈1 yd per yd of rise/fall, altitude ≈+1% carry per 500 ft above sea level, temperature ≈1 yd per 10 °F from a 70 °F baseline per 150 yd, lie multipliers (rough, fairway bunker).
- `dispersion.py`: given a club and player dispersion (lateral and distance standard deviations plus bias), sample N shots (seeded) around an aim point, apply wind drift, and return probabilities of landing on green / in each hazard polygon / beyond the green. Used to compare candidate aim points.
- `recommend.py`: enumerate (club, aim point) candidates, score each with dispersion results and a simple penalty table (water > bunker > rough), return the ranked list. The strategy LLM explains and may override with stated reasons, but cannot invent numbers.

### 2.3 Course agent (`caddie/course/`)
- Find a course by name or coordinates (Nominatim for name search; generic User-Agent, respect the 1 req/s policy).
- Overpass query for features within the course boundary (`leisure=golf_course`): `golf=hole` (with `ref`, `par`, `handicap`), `golf=tee`, `golf=green`, `golf=fairway`, `golf=bunker`, `golf=water_hazard`, `golf=lateral_water_hazard`, `natural=water`, `golf=rough`, `golf=out_of_bounds`/course boundary, `golf=pin` if present.
- `hole_builder.py`: assign features to holes (by proximity to each `golf=hole` centreline), build a `Hole` model: tees, green polygon, hazards with type, distance from a given position (front/carry/back), side relative to the line of play.
- Cache raw Overpass responses and built holes in `data/processed/osm/`. Handle courses with incomplete mapping gracefully (report what's missing; allow manual overrides in YAML).
- Tools: `get_hole(course_id, hole_number)`, `hazards_in_play(hole, position, max_distance)`, `distances_to_green(hole, position, pin=None)`.

### 2.4 Conditions agent (`caddie/conditions/`)
- Open-Meteo forecast API (no key): current wind speed/direction/gusts at 10 m, temperature, humidity, surface pressure. Open-Meteo elevation API for altitude of ball and green.
- Returns `Conditions` with units normalised (mph, °F, ft) and the timestamp; cache for 10 minutes. Allow manual override (`--wind "12mph from 270"`).

### 2.5 Player agent (`caddie/player/`)
`data/players/example.yaml`:

```yaml
name: example
handicap: 12
clubs:
  7i: { carry: 155, total: 163, lateral_sd: 9, distance_sd: 7 }
  # ... driver through wedges
tendencies:
  typical_miss: right        # bias applied in dispersion
  miss_bias_yards: 6
  short_side_misses: frequent
```

Tools: `club_for_distance(plays_like)`, `dispersion_for(club)`, `tendencies()`. Later: update from a shot log (CSV).

### 2.6 Strategy agent (`caddie/agents/strategy_agent.py`)
Input (`ShotRequest`): course, hole, ball position (lat/lon, or "yards from center of green"), lie, optional pin location, player profile, optional condition overrides.

Flow: gather course + conditions + player reports (in parallel) → call `plays_like` → call `recommend` → optionally call the rules agent (lie in a penalty area, unplayable, etc.) → write the recommendation.

Output:
```python
class ShotRecommendation(BaseModel):
    club: str
    aim: str                      # "left edge of green", plus aim lat/lon
    target_distance: float        # plays-like yards, from physics tool
    plays_like_breakdown: dict[str, float]
    risks: list[str]              # "bunker short-right, 18% in play"
    reasoning: str
    alternatives: list[AltOption]
    rules_notes: list[Citation]
    trace_id: str
```

**Guardrail:** after generation, check that every number in `reasoning` / `risks` appears in tool outputs (within rounding). If not, regenerate with the offending numbers flagged.

### 2.7 Interfaces
- CLI: `caddie shot --course "Torrey Pines South" --hole 3 --lat .. --lon .. --lie fairway --player data/players/example.yaml --explain`
- API: `POST /caddie/shot` → `ShotRecommendation` + trace; `GET /courses/search?q=`; `GET /courses/{id}/holes/{n}`.

### 2.8 Evaluation (`evals/caddie_eval.py`)
- Physics: unit tests with hand-computed expectations and property tests (tailwind never increases plays-like; symmetry of crosswind).
- Scenarios: 20+ recorded fixtures (frozen OSM + weather JSON) with expected club (± one club) and aim side (must not favour the hazard side of the player's miss). Run with LLMs on and with `--no-llm-subagents`.
- Number-grounding rate (guardrail above) must be 100% on the scenario set.

---

## Build plan
Work one milestone at a time. Each milestone ends with passing `pytest`, `ruff check`, an updated README section if behaviour changed, and a commit.

| # | Milestone | Acceptance criteria |
|---|---|---|
| M0 | Scaffold: `uv` project, layout, config loading, `.env.example`, `.gitignore` (incl. `data/raw`, `data/processed`, `logs`), CI-able `pytest` | `uv run caddie --help` works; tests pass |
| M1 | LLM layer: `LLMClient`, Anthropic + Ollama clients, router, call logging | Integration test calls both providers (skipped if unavailable); structured output validated |
| M2 | Rules ingestion: parse → structure → chunk | `chunks.jsonl` has Rules 1–25, Definitions, Interpretations; all cross-refs resolve |
| M3 | Indexing + hybrid retrieval + rule-ID lookup + definition expansion | Retrieval tests on 10 seed questions hit expected IDs in top 8 |
| M4 | Cited answers + citation validation + CLI/API | Cart-path/penalty-area example answered correctly with 17.1d and 16.1a(2) cited |
| M5 | Rules eval harness + 100-question gold set + report | Report generated; v1 targets met with Claude config; local-model results reported |
| M6 | Physics package | 100% unit coverage on `physics/`; mypy strict clean |
| M7 | Course data: Overpass client, cache, hole builder | Builds holes for 3 well-mapped public courses; graceful degradation on sparse data |
| M8 | Conditions + player profile modules | Open-Meteo fetch + caching; profile validation |
| M9 | Agent framework + sub-agents + `--no-llm-subagents` mode | Each sub-agent returns valid typed reports on fixtures |
| M10 | Strategy agent, recommender, number-grounding guardrail, CLI/API, trace | End-to-end `caddie shot` returns a recommendation with breakdown and trace |
| M11 | Caddie eval scenarios | Scenario pass rate reported; 100% number grounding |

## Setup checklist

Run `uv run caddie doctor` at any point: it checks each item below and prints the fix for anything missing.

1. **Install dependencies:** `uv sync`
2. **Claude API key:** create one at console.anthropic.com → API Keys, then `cp .env.example .env` and set `ANTHROPIC_API_KEY`. (Or run `ant auth login`.) It's used for answers (`claude-sonnet-5-5`) and the eval judge (`claude-opus-5-5`).
3. **Ollama models:** `ollama pull nomic-embed-text` (embeddings; required). The query rewriter and `--local` answers use `qwen2.5:14b`; change these in `config/models.yaml`.
4. **Source documents** (copyrighted, so they're kept out of git). Download them from usga.org/rules or randa.org and save them in `data/raw/` as:
   - `rules-of-golf.pdf`: *The Rules of Golf* (full edition, with Definitions)
   - `official-guide.pdf`: *Official Guide to the Rules of Golf* (for the Interpretations)

   Other file names are fine if you update `rules.sources` in `config/settings.yaml`. Set `rules.edition` to match the edition (`2023`, or `2027` from 1 Jan 2027).
5. **Ingest and check parsing:** `uv run caddie rules ingest`. This should report Rules 1–25 present, about 70 definitions, the interpretations, and few unresolved cross-references. Spot-check with `uv run caddie rules inspect 17.1d` and `uv run caddie rules inspect`. The parser detects headings from numbering and bold text; if a PDF layout defeats it, export the document to text or Markdown (`# Rule 17`, `## 17.1 …`, `### d …`, `**Term**` for definitions) and point `config/settings.yaml` at that file instead.
6. **Try it:** `uv run caddie rules ask "My ball is in a penalty area next to a cart path, what are my options?" --sources`
7. **Review the gold set:** `data/eval/rules_gold.jsonl` has 120 questions with expected rule IDs and key facts, written from the 2023 Rules. Check the expected IDs against your edition, especially sub-rule letters. Fix any that are wrong before trusting the scores.
8. **Measure:**
   - `uv run caddie rules eval --retrieval dense,bm25,hybrid --retrieval-only`: free, retrieval only.
   - `uv run caddie rules eval --models rules_answer,rules_answer_local`: Claude vs. local model, judged by Claude Opus. This costs money; try `--limit 10` first.

   Reports go to `evals/reports/`.
9. **API:** `uv run caddie serve`, then `POST http://127.0.0.1:8000/rules/ask` with `{"question": "..."}` (docs at `/docs`).

Tests: `uv run pytest` (unit, offline), `uv run pytest -m integration` (live Ollama/Claude).

## Out of scope for v1
Live GPS, shot-log learning, putting/green-reading, multi-user accounts. (A web UI with a phone layout was originally out of scope too, but was built for testing on real holes.)
