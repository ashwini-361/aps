# multipleAPIplan.md — multi-provider LLM access with automatic failover

> **Why this exists.** APS today resolves a *single* provider per run (`gemini` or `nim`,
> via `config/settings.resolved_provider()`). That's fragile for a hackathon: Gemini's free
> tier is **15 RPM / 1,500 req-day**, a single key can 429 mid-demo, a provider can have an
> outage, or a key can be invalid. The research fan-out alone fires `plan_subtopics` + 3
> sub-researchers concurrently — a burst that blows a 15-RPM cap instantly.
>
> **Goal:** never depend on one API. Configure a **priority chain of providers**; if the
> first is rate-limited, down, or keyless, **automatically fail over** to the next — across
> Gemini, NVIDIA NIM, Groq, Cerebras, SambaNova, Mistral, OpenRouter, OpenAI, local Ollama,
> and more — without touching the agents, the frozen contract, or the 244 tests.

---

## 0. The one insight that makes this cheap

**Most providers speak the OpenAI Chat Completions protocol.** A single
`langchain_openai.ChatOpenAI(base_url=..., api_key=..., model=...)` already powers our NIM
path — and the *exact same class* drives Groq, Cerebras, SambaNova, Mistral, DeepSeek,
Together, Fireworks, OpenRouter, GitHub Models, xAI, local Ollama/vLLM/LM Studio, **and even
Gemini** (Google ships an OpenAI-compatible endpoint). Only a couple of providers want a
native class (Gemini via `langchain-google-genai`, Anthropic via `langchain-anthropic`).

So multi-provider is mostly **data, not code**: a registry of `(base_url, env_var, default
model)` rows, one factory that builds a `ChatOpenAI` (or a native class) from a row, and a
thin **failover wrapper** around `.invoke()`/`.bind_tools()`. The agents keep calling
`get_chat_model()` and never know the difference.

---

## 1. Goals & non-goals

**Goals**
- A **provider chain** (ordered, e.g. `groq,gemini,nim,cerebras`) resolved from config.
- **Automatic failover** on transient/quota/auth errors (429, 5xx, timeout, 401) → next provider.
- **Key rotation** within a provider (multiple keys → round-robin to multiply free quota).
- **Per-provider rate limiting** (each has its own RPM) extending `infra/llm.py`.
- **Tool-calling preserved** — every bound model still does function-calling; our W2 schema
  guard already keeps tool schemas broadly compatible.
- **Zero change** to agents, `state/models.py` (frozen), and the 244-test suite (offline/hermetic).

**Non-goals (deferred)**
- Cross-provider response caching / semantic dedup.
- Cost-optimal routing by token price (we route by availability + priority, not a bandit).
- A hosted gateway — we build the chain *in-process* (no extra service to run for the demo).

---

## 2. Current state (what we extend, not replace)

| Piece | Today | Becomes |
|---|---|---|
| `settings.model_provider` | `"gemini"` \| `"nim"` | still works; superseded by `provider_chain` |
| `resolved_provider()` | picks one provider from keys | `resolved_provider_chain()` → ordered list of *available* providers |
| `gemini_key()` / `nvidia_key()` | per-provider key getters | generalized `provider_keys(name)` (supports key rotation) |
| `get_chat_model()` | builds one model, raises if no key | builds a **FailoverChatModel** over the chain |
| `infra/llm.acquire_llm()` | one global RPM bucket | per-provider RPM buckets |
| `describe_runtime()` | one provider line | the resolved chain + per-provider key presence |

Backward compatibility is explicit: `APS_MODEL_PROVIDER=gemini` (or `nim`) still pins a
single provider; the new `APS_PROVIDER_CHAIN` overrides it when set.

---

## 3. Provider catalog (researched, June 2026)

All rows below are **OpenAI-compatible unless noted** (→ one `ChatOpenAI` class). Tool-calling
("tools") is the gate that matters for APS — verify per model with the smoke test (§8).

| Provider | `APS_*` env var(s) | Base URL | Default free/cheap model (tools) | Free tier (approx) | Class |
|---|---|---|---|---|---|
| **Gemini** | `GEMINI_API_KEY` / `GOOGLE_API_KEY` | native *(or* `…/v1beta/openai/`*)* | `gemini-2.0-flash` ✅ | 15 RPM · 1M TPM · 1,500 RPD | `langchain-google-genai` *(or ChatOpenAI)* |
| **NVIDIA NIM** | `NVIDIA_API_KEY` | `https://integrate.api.nvidia.com/v1` | `nvidia/nvidia-nemotron-nano-9b-v2` ✅ | free dev endpoint, ~40 RPM | ChatOpenAI |
| **Groq** | `GROQ_API_KEY` | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` ✅ | 30 RPM · 1,000 RPD · very fast | ChatOpenAI |
| **Cerebras** | `CEREBRAS_API_KEY` | `https://api.cerebras.ai/v1` | `llama-3.3-70b` ✅ | **1M tokens/day** · fastest | ChatOpenAI |
| **SambaNova** | `SAMBANOVA_API_KEY` | `https://api.sambanova.ai/v1` | `Meta-Llama-3.3-70B-Instruct` ✅ | $5 credit, no card | ChatOpenAI |
| **Mistral** | `MISTRAL_API_KEY` | `https://api.mistral.ai/v1` | `mistral-small-latest` ✅ | 1B tokens/mo · **2 RPM** (low) | ChatOpenAI *(or langchain-mistralai)* |
| **OpenRouter** | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` | `…:free` models w/ `tools` ✅ | rotating free models | ChatOpenAI |
| **GitHub Models** | `GITHUB_MODELS_TOKEN` | `https://models.inference.ai.azure.com` | `gpt-4o-mini` ✅ | free, low rate | ChatOpenAI |
| **DeepSeek** | `DEEPSEEK_API_KEY` | `https://api.deepseek.com/v1` | `deepseek-chat` ✅ | cheap (paid) | ChatOpenAI |
| **Together** | `TOGETHER_API_KEY` | `https://api.together.xyz/v1` | `…Llama-3.3-70B-Instruct-Turbo` ✅ | $ credits | ChatOpenAI |
| **xAI (Grok)** | `XAI_API_KEY` | `https://api.x.ai/v1` | `grok-2-latest` ✅ | paid/trial | ChatOpenAI |
| **OpenAI** | `OPENAI_API_KEY` | `https://api.openai.com/v1` | `gpt-4o-mini` ✅ | paid (cheap) | ChatOpenAI |
| **Anthropic** | `ANTHROPIC_API_KEY` | native | `claude-3-5-haiku-latest` ✅ | paid | `langchain-anthropic` |
| **Ollama (local)** | *(none)* | `http://localhost:11434/v1` | `llama3.1` / `qwen2.5` ✅ | free, local, no key | ChatOpenAI |

> ⚠️ **Tool-calling is per-model, not per-provider.** Some free OpenRouter/community models
> ignore `tools`. The §8 smoke + the W2 schema guard catch this; the registry marks a
> `tools: true/false/"verify"` flag per default model.

**Recommended default chain for this project (free, fast, tool-capable):**
`groq → cerebras → gemini → nim → openrouter`
(Groq/Cerebras are fast and generous; Gemini/NIM are the proven current paths; OpenRouter is
the catch-all.) Override with `APS_PROVIDER_CHAIN`.

---

## 4. Architecture

```
agents ── get_chat_model() ──► FailoverChatModel(chain=[ProviderRuntime, ...])
                                   │  .bind_tools(tools)  → binds tools to EACH provider lazily
                                   │  .invoke(messages)   → try p0; on quota/transient/auth → p1 → …
                                   ▼
                 ProviderRuntime = ProviderSpec + resolved key(s) + per-provider RPM bucket
                                   │
              build via registry:  OpenAI-compat → ChatOpenAI(base_url, key, model)
                                   native        → ChatGoogleGenerativeAI / ChatAnthropic
```

### 4.1 `config/providers.py` — the registry (new, data only, no secrets)
```python
@dataclass(frozen=True)
class ProviderSpec:
    name: str
    kind: str                 # "openai" | "gemini" | "anthropic"
    base_url: str | None      # for openai-compat providers
    env_keys: tuple[str, ...] # accepted env var names (first found wins; *_2,_3 rotate)
    default_model: str
    compression_model: str | None = None
    rpm: int = 30             # provider's free-tier RPM (drives the limiter)
    tools: str = "true"       # "true" | "verify" | "false"

REGISTRY: dict[str, ProviderSpec] = { "gemini": ..., "nim": ..., "groq": ..., ... }
DEFAULT_CHAIN = ("groq", "cerebras", "gemini", "nim", "openrouter")
```
> The registry stays in version control; **only keys** come from env. A user enables a
> provider purely by setting its key — no code change.

### 4.2 Key resolution + rotation
```python
def provider_keys(name) -> list[str]:
    # GROQ_API_KEY, GROQ_API_KEY_2, GROQ_API_KEY_3 … → rotate to multiply free quota
```
Per-provider round-robin over its keys (deterministic offset per process; not random — keeps
runs reproducible). A keyless provider (Ollama) is "available" iff its endpoint is reachable.

### 4.3 Chain resolution
```python
def resolved_provider_chain() -> list[str]:
    # APS_PROVIDER_CHAIN="groq,gemini,nim"  (explicit, ordered)  — highest priority
    # else APS_MODEL_PROVIDER=<one>          (back-compat single)
    # else DEFAULT_CHAIN, filtered to providers that have a key (or are local)
```

### 4.4 `FailoverChatModel` (the heart) — `config/failover.py`
A thin LangChain-compatible wrapper that holds the ordered runtimes and forwards `bind_tools`
and `invoke`/`ainvoke`:
- `.bind_tools(tools)` → returns a new FailoverChatModel where each runtime is pre-bound.
- `.invoke(messages)`:
  1. for each runtime in order: `acquire_llm(provider)` (throttle), then `runtime.invoke()`.
  2. on **retryable** error (429 / 5xx / timeout / connection / auth-401) → log
     `llm_provider_failover`, advance to the next runtime.
  3. on **success** → return; emit a `provider_used` signal (for the event trace / metrics).
  4. all exhausted → raise the last error (the orchestrator's research guard then degrades —
     honest, never silent).
- Retryability is classified centrally (reuse `infra/http`'s transient set + HTTP-status
  parsing). A *content* error (bad prompt) is **not** retried across providers.

### 4.5 Per-provider rate limiting (extend `infra/llm.py`)
`acquire_llm(provider)` keys the existing token-bucket `RateLimiter` by provider name with
that provider's `rpm` (already thread-safe; the fan-out runs in a ThreadPool). Replaces the
single global `llm_rpm` bucket.

### 4.6 Tool-calling compatibility
- Our **W2 guard** (`test_research_loop.py`) already asserts every model-bound tool has a flat
  schema → broadly accepted across providers.
- The registry's `tools` flag and the §8 smoke catch models that silently ignore `tools`.
- `FailoverChatModel` treats "model returned text but should have called a tool" as a soft
  signal only at the agent layer (unchanged); the loop already terminates cleanly on no calls.

---

## 5. Config schema (additions)

`settings.py` (new fields, all optional, all back-compatible):
```python
provider_chain: str = ""          # "groq,gemini,nim"  (overrides model_provider when set)
# per-provider model overrides (optional): APS_GROQ_MODEL, APS_CEREBRAS_MODEL, …
# per-provider rpm overrides (optional):   APS_GROQ_RPM, …
failover_enabled: bool = True
```
`.env.example` gains a commented block per provider (key var + signup URL). The existing
`APS_MODEL_PROVIDER` and `GEMINI/NVIDIA` keys keep working untouched.

---

## 6. Backward compatibility & safety

- `get_chat_model()` keeps its signature (`temperature`, `role`) and still **raises** when the
  whole chain is keyless — so the orchestrator's existing degrade-to-stub path is unchanged.
- `APS_MODEL_PROVIDER=gemini|nim` still pins one provider (chain of length 1) → today's
  behavior is a strict subset.
- **Hermetic tests:** under `pytest`, `.env` is not loaded (already true) and the default
  chain resolves to **empty** without keys → `get_chat_model()` raises → research degrades to
  the stub, exactly as now. The 244 tests don't change.
- **No secret logging:** `describe_runtime()` prints provider + key=present/MISSING only.

---

## 7. Implementation phases (each its own PR, green in isolation)

| Phase | Deliverable | Risk |
|---|---|---|
| **P1** | `config/providers.py` registry + `provider_keys` + `resolved_provider_chain`; unit tests (resolution, rotation, no live calls) | none — pure data/logic |
| **P2** | `config/failover.py` `FailoverChatModel`; `get_chat_model()` returns it; **mock-based failover tests** (fake runtimes: first 429s → second succeeds) | medium — wrapper correctness |
| **P3** | per-provider rate limiting in `infra/llm.py`; `describe_runtime()` shows the chain | low |
| **P4** | native providers (Anthropic) + Gemini-via-OpenAI option; OpenRouter/Groq/Cerebras rows verified | low |
| **P5** | `provider_used` / `llm_provider_failover` events + Prometheus counters (`aps_llm_calls_total{provider}`, `aps_llm_failover_total`) | low |
| **P6** | `scripts/live_providers_smoke.py` (per-provider tool-calling smoke), README + `.env.example` provider table, MEMO note | none |

> Keep the existing **244 tests green at every phase**; new tests are mock/offline. Live
> provider smokes are `@pytest.mark.live` (never in CI), one real call each with a key.

---

## 8. Testing strategy

- **Resolution tests (offline):** chain parsing, key rotation order, availability filtering,
  back-compat (`APS_MODEL_PROVIDER` still pins one).
- **Failover tests (offline, mocked):** a `FailoverChatModel` over fake runtimes where #1
  raises a 429/timeout and #2 returns a scripted `AIMessage` with `tool_calls` → assert it
  advanced, bound tools survived, and `provider_used` == #2. Also: all-fail → raises.
- **Schema-compat guard (existing, extended):** the W2 retrieval-tool schema check already
  guarantees Gemini-safe (≈ universally-safe) tool schemas.
- **Live smoke (`scripts/live_providers_smoke.py`, key-gated):** for each provider with a key,
  run one tool-selecting research turn and assert ≥1 tool call + evidence; print a
  provider×tools support matrix for the MEMO.

---

## 9. Definition of done

- [ ] `APS_PROVIDER_CHAIN="groq,gemini,nim"` runs a full pipeline; killing the first key
      (or hitting its 429) transparently continues on the next — visible as a
      `llm_provider_failover` event.
- [ ] ≥6 providers usable by just setting a key (Gemini, NIM, Groq, Cerebras, SambaNova,
      Mistral, OpenRouter, Ollama-local) — no code change to enable.
- [ ] Key rotation (`*_API_KEY`, `*_API_KEY_2`) multiplies free quota.
- [ ] Per-provider RPM limiting prevents the fan-out burst from 429-ing the head provider.
- [ ] Back-compat: `APS_MODEL_PROVIDER=gemini|nim` unchanged; **244 tests still green**;
      tree `ruff`-clean.
- [ ] README + `.env.example` document every provider (key → base URL → signup); MEMO shows
      the live provider×tool-calling matrix.

---

## 10. Risks & mitigations

| Risk | Mitigation |
|---|---|
| A free model silently ignores `tools` (no function-calling) | registry `tools:"verify"` flag + §8 live smoke; prefer known-good models (Groq llama-3.3, Gemini flash, NIM nemotron) at chain head |
| Different providers, slightly different tool-schema strictness | W2 guard keeps schemas flat (Gemini-strict = the strictest, so others pass) |
| Failover masks a real bug (e.g., a genuine prompt error) | only **transport/quota/auth** errors fail over; content/4xx-validation errors raise immediately |
| Quota burns silently across providers | per-provider Prometheus counters + the failover event in the trace |
| Key leakage in logs | keys never logged; only present/MISSING; `.env` git-ignored |
| Extra dependency weight | OpenAI-compat needs only `langchain-openai` (already used); native classes are optional installs, guarded like today |

---

# Part 2 — Adaptive routing & portable context (the efficiency layer)

> **Your idea:** give it *all* the keys; keep the *same context* while swapping keys mid-run
> ("DNA / memory transfer"); pick the *best-fit* key per task (a decision tree) so quota is
> saved and one run does more. **Yes — this is the right instinct and it's very doable.** It
> upgrades the failover chain (Part 1) from a dumb fallback into a **smart load-balancer that
> treats many free tiers as one big pool.** Here is the concrete engineering, kept transparent
> and deterministic (a readable decision tree, not a black-box) so runs stay reproducible.

## 11. Portable conversation context ("memory transfer")
In engineering terms the agent's working state is **already provider-agnostic**: a
`list[BaseMessage]` (system / human / AI-with-`tool_calls` / tool results) **plus the
out-of-band `Evidence` the loop holds**. Any provider can *continue* that exact state, so
switching providers mid-loop is just handing the same history to a different runtime — no
restart, no lost context. The "DNA" is the messages + evidence.

The shim that makes it robust:
- **Tool-call ID normalization** — providers differ on `tool_call_id` format/echo;
  `normalize_history(messages, target_spec)` rewrites IDs so provider **B** accepts a
  tool exchange provider **A** started.
- **System-prompt handling** — some providers fold `system`→first user message; normalize.
- **Context-window guard** — check the target model's window before handoff; oldest turns
  compress if needed (we already keep raw tool output *out* of the messages, so the tail stays
  small — this is mostly free).
- **Switch only between turns** — the loop drains structured Evidence after each turn, so a
  half-finished tool batch is never split across providers.

```python
@dataclass
class AgentContext:                 # the portable unit (the "DNA")
    messages: list[BaseMessage]     # provider-agnostic working state
    evidence: list[Evidence]        # out-of-band, provider-independent
    budget: TokenBudget
    def handoff(self, target: ProviderRuntime) -> list[BaseMessage]:
        return normalize_history(self.messages, target.spec)
```

## 12. Capability matrix (what each provider is good at)
A static, in-repo 0–3 scoring on the axes that matter; the live smoke (§8) corrects any cell
reality disagrees with:
```
provider      tools  reasoning  speed  context  cost(↑=cheaper)
groq            3        2         3       2         3
cerebras        3        2         3       2         3
gemini          3        3         2       3         3
nim             3        2         2       2         3
mistral         2        2         2       2         3
openrouter*     2        2         2       2         2     (*model-dependent)
ollama-local    2        1         1       1         3
```

## 13. Task profiles (each call-site declares needs, not a provider)
```python
PLAN        = TaskProfile(needs_tools=False, complexity="high", latency="low",  critical=True)
RESEARCH    = TaskProfile(needs_tools=True,  complexity="med",  latency="med",  critical=True)
COMPRESSION = TaskProfile(needs_tools=False, complexity="low",  context="long", critical=False)
```
(Debate/Score/Explain are deterministic today → **0 LLM cost**; profiles matter for the real
LLM call sites: `plan_subtopics`, the research loop, and compression.)

## 14. The router — the decision tree, made concrete
`route(profile) -> ordered list[ProviderRuntime]` — a transparent, **deterministic** policy
(no randomness ⇒ reproducible runs and tests):
```
1. ELIGIBLE = providers that (a) have a key / are reachable AND
              (b) meet HARD reqs (needs_tools ⇒ tools≥2; context="long" ⇒ context≥3).
2. SCORE(p) =  w_fit   · capability_match(p, profile)
             + w_quota · remaining_headroom(p)        # quota-aware → spares the scarce ones
             + w_speed · speed(p) · profile.latency_weight
             − w_break · is_cooling_down(p)           # circuit-breaker penalty
3. RETURN ELIGIBLE sorted by SCORE desc → that's the failover order FOR THIS task.
```
Readable decision-tree view:
```
needs_tools? ─yes─► tool pool, pick max(remaining_quota × speed)      Groq ▸ Cerebras ▸ Gemini ▸ NIM
             └no──► complexity low?  ─► cheapest/fastest (save big-model quota)   Cerebras ▸ Groq
                          high?       ─► strongest reasoning with quota left      Gemini ▸ llama-70b
context = long? ──► long-context pool (Gemini)                        (override)
all cooling down? ► widen to paid (OpenAI/Anthropic) if keys, else degrade honestly
```
"Good-fit key per task" = `route()` puts the best fit first; **failover (Part 1) covers it if
that one still errors** — the two compose cleanly.

## 15. Quota ledger + circuit breaker (so it actually saves quota)
- **Ledger** — a thread-safe per-`(provider, key)` counter of calls/tokens over the rolling
  minute + day windows (the fan-out is threaded → reuse the `RateLimiter` lock).
- `remaining_headroom(p)` reads the ledger vs the provider's known RPM/RPD, so the router
  **prefers providers with room → automatically spreads load to maximize total free quota.**
- **Circuit breaker** — on a 429/5xx, bench the provider for a cooldown (e.g. 60s) so the
  router routes *around* it instead of hammering it; auto-restores after the window.

## 16. Parallel diversification — the biggest single win
The research fan-out already runs N sub-researchers in a ThreadPool. Assign each a **different
provider** from the routed pool (round-robin):
```
sub-researcher #1 → Groq      ┐
sub-researcher #2 → Cerebras  ├─ truly parallel, each on its OWN rpm budget
sub-researcher #3 → Gemini    ┘   ⇒ ~3× effective throughput, no single-provider 429
```
This is exactly "one run does more": three free quotas combine into one fast, resilient run —
and if a unit's provider dies, *its own* failover chain covers it.

## 17. Worked example (one real run)
```
plan_subtopics    → Gemini    (high reasoning, 1 call, cheap)
research unit A   → Groq       ┐ parallel · 3 providers · 3 quotas · ~3× RPM
research unit B   → Cerebras   │
research unit C   → NIM        ┘
compression (×N)  → Cerebras  (cheap/fast, no tools needed)  ← spares Gemini quota
debate / score / explain      = deterministic → 0 LLM cost
— Groq 429s on unit A → router+failover continues unit A on Gemini, context preserved —
Net: one run touched 4 providers, exhausted none, survived a 429 invisibly.
```

## 18. Tests (deterministic, offline)
- **Routing**: given a fake capability matrix + ledger, `route(profile)` returns the expected
  order (tools-required excludes no-tool providers; low-complexity prefers cheap; a cooled-down
  provider sinks). Pure function → trivial asserts.
- **Context portability**: `normalize_history` rewrites tool_call_ids; a history started on a
  fake provider A is accepted by a fake provider B (mocked).
- **Diversification**: 3 fan-out units over a 3-provider pool get 3 distinct providers.
- **Ledger/breaker**: headroom drops with calls; a 429 benches then restores.
- All offline/deterministic; the 244 hermetic tests stay green; live behavior via §8 smoke.

## 19. Honest scoping (high-ROI vs gold-plating)
Powerful, but it can over-engineer. ROI order for the hackathon:
1. **Portable context + failover (Part 1)** — essential; mostly free (messages already portable).
2. **Parallel diversification (§16)** — *highest* ROI: ~3× throughput + resilience, ≈½ day on the existing fan-out.
3. **Simple rule-based router (§14: tools-vs-not + cheapest-for-compression)** — high ROI, deterministic, ≈½ day.
4. **Quota ledger + circuit breaker (§15)** — medium; great for a long demo, skippable for a 3-min one.
5. **Full weighted fit-score tuning** — gold-plating; ship the rules first, tune only if time remains.

> Keep the policy **transparent and deterministic** — a judge should be able to read *why* a
> provider was chosen, and tests must be reproducible.

## Phases (append to §7)
| Phase | Deliverable |
|---|---|
| **P7** | `AgentContext` + `normalize_history` (portable context) + tests |
| **P8** | capability matrix + `TaskProfile`s + deterministic `route()` + tests |
| **P9** | quota ledger + circuit breaker; `get_chat_model(profile=…)` consults the router |
| **P10** | **parallel diversification** in the research fan-out (round-robin providers per unit) |
| **P11** | router/diversification observability (events + per-provider counters), live smoke, docs |

## DoD additions
- [ ] One run provably uses **≥3 providers concurrently** (fan-out diversification), visible in the trace.
- [ ] A mid-loop **429 switches provider without losing context** (continues the same message history).
- [ ] `route(profile)` is deterministic + unit-tested; tool-requiring tasks **never** get a no-tool model.
- [ ] The quota ledger spreads load (a near-exhausted provider sinks in the order); **244 tests still green**.

---

## Appendix — provider quick reference (set a key to enable)

```
GEMINI_API_KEY        https://aistudio.google.com/apikey            (15 RPM, 1500/day free)
NVIDIA_API_KEY        https://build.nvidia.com                       (free dev endpoint)
GROQ_API_KEY          https://console.groq.com/keys                  (30 RPM, 1000/day, fast)
CEREBRAS_API_KEY      https://cloud.cerebras.ai                      (1M tokens/day, fastest)
SAMBANOVA_API_KEY     https://cloud.sambanova.ai                     ($5 credit, no card)
MISTRAL_API_KEY       https://console.mistral.ai                     (1B tokens/mo, 2 RPM)
OPENROUTER_API_KEY    https://openrouter.ai/keys                     (rotating free models)
GITHUB_MODELS_TOKEN   https://github.com/marketplace/models          (free, low rate)
DEEPSEEK_API_KEY      https://platform.deepseek.com                  (cheap)
TOGETHER_API_KEY      https://api.together.ai                        ($ credit)
OPENAI_API_KEY        https://platform.openai.com                    (paid, gpt-4o-mini cheap)
ANTHROPIC_API_KEY     https://console.anthropic.com                  (paid)
(Ollama local)        https://ollama.com  →  ollama serve            (free, no key)
```

### Sources (research, June 2026)
- Free LLM API tiers (Groq/Cerebras/SambaNova/Mistral/GitHub Models): https://wetheflywheel.com/en/ai-model-access/free-llm-api-tiers-2026/ · https://tokenmix.ai/blog/free-llm-apis-2026-every-provider-free-tier-tested
- OpenAI-compatible aggregation across 12 providers (proves the single-endpoint approach): https://medium.com/open-intelligence/freellmapi-the-unified-openai-compatible-gateway-for-free-llm-providers-eb12b08e7189
- OpenRouter free + tool-calling models: https://openrouter.ai/collections/free-models · https://openrouter.ai/collections/tool-calling-models · https://openrouter.ai/docs/guides/features/tool-calling
- Gemini free-tier rate limits (15 RPM / 1M TPM / 1,500 RPD): https://ai.google.dev/gemini-api/docs/rate-limits · https://tokenmix.ai/blog/gemini-api-free-tier-limits
