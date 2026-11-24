# marketing-ops — Marketing Ops (campaign & growth)

A LeafMesh deployment that runs marketing operations end-to-end:
brief → audience + competitor intel → strategy → copy + visuals →
compliance → human approval → publish → performance + attribution. A
peer-to-peer team of governed agents (Rule 1) — the Manager hovers
above: it raises hard or repeated errors to the CMO and alerts on
contract violations; it does not route the work.

## Story — one brief, end to end

**Priya**, a product marketing manager, drops a launch brief into the
intake form: *"Pro Tier 2.0 — mid-market SaaS engineering teams,
$68K, goals: awareness + demo signups."* The form posts to the
`new_brief` entry point.

`campaign_strategist_agent` picks it up, **normalises** the raw form
into a canonical `CampaignBrief` (mints `campaign_id`, fills defaults),
and — seeing no market-intelligence yet — routes to
`market_intelligence_agent`. The analyst returns ranked audience
segments, persona fit scores, an addressable-reach estimate, exclusion
signals for safety, and a competitor snapshot; no imminent threat, so
it hands back to the strategist, who now builds the strategy: KPIs,
channel mix, budget allocation, a 4-week timeline, and flags the
campaign for legal review because it makes a comparative claim.

The plan spends $68K — over the brand's $50K ceiling — so the
strategist's spend floor sends it to `cmo_human` before any creative
work starts. The CMO signs off the budget ('approve'), and the
strategist picks the same brief back up.

The strategist fans out to `copywriter_agent` (three A/B/C variants
per channel) and `visual_briefer_agent` (per-channel creative briefs +
DALL·E prompts) in parallel. Both feed `compliance_reviewer_agent`,
which scores brand safety, catches the comparative claim, sets
`requires_legal_review = true`, and — because the verdict is about to
cross a **human step** — its Python micro-module stashes the reviewed
campaign context keyed by session. The flow routes to
`legal_reviewer_human`. Legal confirms the claim is defensible and
approves; routing passes to `marketing_manager_human`, who gives the
final sign-off to publish.

Only now does `publisher_agent` run. It reads the approved channel mix
and budgets **from the pre-gate stash only** (never from LLM context),
dispatches to Meta / IG / LinkedIn / Email, tags every impression for
attribution, and hands off to `marketing_analytics_agent`, whose n8n
connector reads KPI status and multi-touch attribution from Priya's
analytics platform (GA4 / Amplitude / Looker). Every terminus lands in
`marketing_audit_logger_agent`, a hash-chained WORM record. Priya
never touched a spreadsheet, and nothing went live without a brand,
legal, and budget sign-off.

## Why it works in an organization

Marketing is a serial bottleneck: a brief waits on an analyst, the
analyst on a strategist, copy on review, review on legal, legal on the
CMO — each handoff an email and a delay. This mesh collapses the
**routine** path (normalise, segment, strategise, draft, score) into
one governed pass that runs in minutes, while keeping a human on every
**judgment** step that matters: regulated-claim review, campaign
approval, budget escalation, crisis response.

The ROI is twofold. **Throughput**: junior analyst, copywriter, and
coordination time is automated, so the team ships more campaigns
without more headcount. **Risk avoidance**: no campaign goes live
without a compliance gate and a human approval; regulated/comparative
claims force legal; crises always land on the CMO desk; budgets over
$50K escalate; and every decision is in a tamper-evident audit log —
which is exactly what brand and legal teams need to sign off on
delegating any of this to automation in the first place. The
enterprise state of record (metrics, attribution, the posting
calendar, sentiment history) stays in the systems the org already
owns — the mesh orchestrates, it does not become a second database.

## Configuration

Three tiers, grounded in `env` + the team's configuration.

### Tier 1 — Boot (required to start at all)

| Var | Required | What it does |
|---|---|---|
| `LEAFMESH_LICENSE_KEY` | first start | Not kept in `.env`: `create-leafmesh --start` (or `--load`) asks for it once at the first start to sign this environment in (leafmesh 2.4.538+) |
| `LEAFMESH_ENV_TOKEN` | **required** | Per-environment telemetry token (dev/staging/prod) |
| `OPENAI_API_KEY` | **required** | Primary LLM provider — every `gpt-4o-mini` agent |
| `ANTHROPIC_API_KEY` | optional | `claude-sonnet-4-6` powers `social_media_agent`; also the BuiltIn Summarizer narration |

### Tier 2 — Host prerequisites & escalation adapters

| Var | Required | What it does |
|---|---|---|
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_PASSWORD` | optional | Session/auto-storage; defaults to `localhost:6379` no-auth (bring your own Redis, or let `create-leafmesh --start .` start one) |
| *(vault connection `escalation_webhook`)* | optional | PagerDuty-style webhook escalation target (manager escalation block): create vault connection `escalation_webhook` (an "Add custom" record on the Infrastructure page, service type 'Outbound webhook'), then uncomment the webhook target (in Studio's raw YAML editor — see *Changing the configuration*) |
| `SLACK_MARKETING_CHANNEL` | optional | Slack channel id for the manager's Slack escalation target — shipped commented in the configuration |
| *(Slack credentials)* | optional | **Not plug-and-play** — the bot token / signing secret go in the vault (Infrastructure → Messaging → Slack), never `.env`; the Slack target needs a Slack channel adapter (Slack connected on a human seat) before you uncomment it |

### Tier 3 — Connectors (wire to your systems; all optional)

| Var | Required | What it does |
|---|---|---|
| *(vault connection `analytics_n8n`)* | optional | n8n workflow fronting GA4 / Amplitude / Looker — `marketing_analytics_agent` (its `connector_config` already picks `connection: analytics_n8n`; the webhook URL is the record's base URL) |
| *(vault connection `map_n8n`)* | optional | n8n workflow fronting Marketo / HubSpot — `campaign_orchestrator_agent` weekly sweep (picks `connection: map_n8n`) |
| *(vault connections `cdp_mcp` / `intel_mcp`)* | optional | CDP + competitive-intel MCP servers for `market_intelligence_agent` — create them, then uncomment its `mcp:` block (in Studio's raw YAML editor). The day-0 intel tools check whether these records exist, only to word an empty answer; nothing in `.env` switches them |
| (social-listening) | optional | No env var — Brandwatch / Sprout / Talkwalker push rollups into the `brand_mention_ingest` / `brand_sentiment_sweep` entry points |
| (social scheduler) | optional | No env var — `social_media_agent` drafts variants + proposes slots; Hootsuite / Buffer / Sprout Social owns the calendar |

Until a Tier-3 connector is wired, its agent returns the declared
yields shape with type defaults (lenient yields enforcement), so
downstream conditions always see a known shape — the mesh runs, that
path just produces empty results.

## YAML-first — read the department in one place

The agency's configuration (in Studio, or `leafmesh config export`) IS the marketing department. Narrative judgment
(strategy, segmentation, copy tone, briefings) lives in the agent
prompts. The **deterministic floors and self-reliant context-pulls live
in Python** — and only there, because the LLM must not be able to waive
them. Enterprise state lives in YOUR systems, not template SQLite.

**Self-reliant agents — `@pre_compose` pulls their own context:**

- `campaign_strategist_agent.py` — `@pre_compose` pulls the brief +
  audience segments + past-campaign performance + competitor signals +
  the brand spend ceiling; `@compose` ships market_intelligence /
  copywriter / visual_briefer each the payload it needs; `@chain
  enforce_spend_floor` forces `requires_cmo_escalation` when total
  budget exceeds the brand's $50K ceiling.
- `market_intelligence_agent.py` — `@pre_compose` pulls segments +
  performance + competitor signals; `@chain enforce_threat_floor`
  force-merges any high/critical/severe competitor into `threat_alerts`
  so the crisis fast-path fires even if the LLM under-reports.
- `copywriter_agent.py` — `@pre_compose` pulls brand voice + tone rules
  + the banned-claim lexicon so it drafts in-voice; `@chain
  flag_banned_in_copy` forces `has_protected_claims` on any banned-term
  slip.

**Deterministic floors the LLM can't waive (`@chain`):**

- `compliance_reviewer_agent.py` — `@pre_compose` pulls the
  banned-claim / legal-trigger lexicon; `@chain enforce_compliance_floor`
  scans the actual copy: a banned-claim hit forces
  `approved_for_publish=false`, a legal-trigger / regulated-industry hit
  forces `requires_legal_review=true` — THEN stashes the reviewed
  campaign payload keyed by session before the human step.
- `brand_guardian_agent.py` — `@chain enforce_crisis_floor`: crisis mode
  forces `requires_cmo_action=true` (a crisis ALWAYS reaches the CMO);
  the severe-negative-spike rule is recomputed from the rollups, not
  trusted to the LLM; regulatory/data-breach forces legal into the route.

**Actuators / sinks (Python required):**

- `publisher_agent.py` — outward, paid actuator behind the human step.
  FAILS CLOSED: reads the approved campaign payload from the pre-gate
  session stash only, never from LLM context.
- `marketing_audit_logger_agent.py` — hash-chained WORM audit terminus.

**Dev context store** (`agency/_shared/store.py`) — seeded with four
briefs that walk every route (a $68K launch over the $50K CMO ceiling
with a comparative claim; an $18K webinar series that goes straight
through; a $42K fintech launch that needs legal; a partner brief with no
market or budget), brand guidelines + the banned-claim / legal-trigger
lexicon, audience segments, past-campaign performance, and competitor
signals, so the FULL chain runs end-to-end with **no connectors set**.
In production, swap the store read calls for connector calls — the shape
the mesh reads is the contract.

```
  entry points (brief, launch, competitor signal, crisis, ingest, cron)
                          │
                          ▼
          campaign_strategist_agent (LLM + @pre_compose context-pull
                 │  + @compose + @chain spend floor)
                 │  budget > $50K → cmo_human (spend escalation)
                 │  needs_market_intelligence?
                 ▼
          market_intelligence_agent (LLM + @pre_compose + threat floor)
                 │            │ threat_alerts != []
                 │            ▼
                 │      brand_guardian_agent ──▶ cmo / legal / manager
                 ▼
       copywriter_agent + visual_briefer_agent (fan-out)
                 │ (wait_for both)
                 ▼    (a copy-only revise waits for the copy alone)
          compliance_reviewer_agent (LLM gate + pre-gate stash)
             │ clean                  │ requires_legal_review
             ▼                        ▼
     marketing_manager_human    legal_reviewer_human
             │ approve                │ approve → manager
             ▼
        publisher_agent (fail-closed actuator)
             │
             ▼
     marketing_analytics_agent (n8n → GA4/Amplitude/Looker)
             │
             ▼
     marketing_audit_logger_agent (WORM terminus)
```

Parallel citizens: `campaign_orchestrator_agent` (weekly MAP sweep —
cron commented until the connector is wired), `social_media_agent`
(schedule + triage modes), `aeo_geo_optimiser_agent` (AI-answer-engine
content audit — 3 parallel copies, `scaling.copies.count: 3`, each claiming a
disjoint batch of pages with the atomic `claim_audit_batch` tool). 2.4.484's
`scaling.copies.mode: auto` with `claim_tool: claim_audit_batch` could replace
this manual split — an owner decision, not made in this template.

## The team

Role = the human job title each agent stands in for.

| Agent | Role | Responsibilities | Can perform |
|---|---|---|---|
| `campaign_strategist_agent` | Campaign strategist | `@pre_compose` pulls brief + segments + past performance + competitor signals; normalises into `CampaignBrief`; builds strategy/KPIs/channel mix/budget/timeline; `@chain` spend floor forces CMO escalation over $50K | → cmo (budget > $50K), → market_intelligence (fresh brief), → copywriter + visual_briefer (intel ready) |
| `market_intelligence_agent` | Market intelligence analyst | `@pre_compose` pulls segments + performance + competitor signals; audience + persona + reach + exclusions AND competitor landscape; `@chain` threat floor force-merges high-threat competitors into `threat_alerts` | → campaign_strategist; → brand_guardian when `threat_alerts` non-empty |
| `copywriter_agent` | Copywriter | `@pre_compose` pulls brand voice + banned-claim lexicon; drafts 3 A/B/C variants per channel; `@chain` banned-term self-check forces `has_protected_claims` | → compliance_reviewer |
| `visual_briefer_agent` | Art director / creative briefer | Builds per-channel visual briefs + DALL·E prompts; runs an audience-representation check when people imagery is involved | → compliance_reviewer |
| `compliance_reviewer_agent` | Brand & compliance reviewer | `@pre_compose` pulls the banned-claim/legal-trigger lexicon; `@chain` scans copy — banned claim blocks publish, legal-trigger forces legal review (LLM can't waive) — then stashes the reviewed context pre-gate | → marketing_manager (clean), → legal_reviewer (`requires_legal_review`) |
| `publisher_agent` | Publishing / ad-ops operator | Fail-closed multi-channel dispatch (Meta/IG/LinkedIn/Email); spends budget only from the approved pre-gate stash; publishes a campaign once (a second approval is blocked — no double spend); tags impressions for attribution | → marketing_analytics (published), → audit (always) |
| `marketing_analytics_agent` | Marketing analytics lead | Reads KPI status, multi-touch attribution, email-engagement benchmarks from your analytics platform via n8n | → marketing_manager (`requires_manager_review`), → audit |
| `campaign_orchestrator_agent` | Campaign operations coordinator | Weekly sweep of live campaigns + spend pacing from your MAP via n8n; flags campaigns needing review | → marketing_analytics |
| `brand_guardian_agent` | Brand & PR crisis lead | Judges brand-sentiment rollups + drafts crisis response + holding statement; `@chain` crisis floor forces CMO on every crisis, recomputes the severe-spike rule, forces legal on regulatory/data-breach | → cmo (`requires_cmo_action`), → legal (regulatory/data-breach), → marketing_manager (campaign-tied signal below CMO floor) |
| `social_media_agent` | Social media manager | Drafts per-platform native variants + proposes posting slots (schedule mode); classifies + triages replies (triage mode) | → copywriter (rewrite needed), → brand_guardian (crisis-grade replies), → audit (proposals for your scheduler / clean triage) |
| `aeo_geo_optimiser_agent` | AEO/GEO content optimiser | Scores pages for AI-answer-engine pickup against a full rubric; recommends issue-specific rewrites | → copywriter (rewrites needed), → audit |
| `marketing_manager_human` | Marketing manager | Final campaign approval (8-hour window), pause decisions on a live campaign, performance reviews | → publisher (approve), → copywriter (revise), → audit (hold); `answer` → only the agent that asked; no answer in 8h → default `hold` → audit, nothing published |
| `legal_reviewer_human` | Legal counsel | Reviews regulated claims, comparative copy, disclaimers (24-hour window — one business day) | → coordinator → marketing manager (approve), → copywriter (revise), → audit (hold); `answer` → only the agent that asked; no answer in 24h → default `hold` → audit, nothing published |
| `cmo_human` | Chief Marketing Officer | Budgets over the $50K ceiling, brand crises, severe sentiment spikes; receives the Manager's error alerts (8-hour window) | → campaign_strategist (approve / revise), → audit (hold); `answer` → only the agent that asked; no answer in 8h → default `hold` → audit, nothing approved |
| `marketing_audit_logger_agent` | Compliance / audit recorder | Writes the hash-chained WORM record at every flow terminus | (terminus) |

## Quick start

```bash
# First, in .env (create-leafmesh wrote it): fill in keys.

# With Docker — starts Redis, loads the team into it once, starts the agency:
create-leafmesh --start .

# Without Docker — your own Redis (REDIS_* in .env):
pip install -r requirements.txt
create-leafmesh --load .                 # loads the team into that Redis (only if it is empty)
python main.py                           # API at http://127.0.0.1:18820/docs
```

API calls (from `/docs`, curl or a script) need your organisation's API key in the `X-API-Key` header: make one in Studio → API Keys → Generate Key, then `export LEAFCRAFT_API_KEY=<the key>` for the examples below. The agency itself runs without it.

Trigger a synthetic brief:

```bash
curl -X POST http://127.0.0.1:18820/api/mesh/request \
  -H "X-API-Key: $LEAFCRAFT_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "entry_point": "new_brief",
    "data": {
      "payload": {
        "campaign_id": "camp-2026-demo-001",
        "brief_source": "form",
        "product_or_topic": "Pro Tier 2.0 launch",
        "target_market": "Mid-market SaaS engineering teams",
        "objectives": ["awareness", "demo_signups"],
        "budget_cents": 6800000
      }
    }
  }'
```

Any human step the brief reaches (marketing manager, legal reviewer, CMO) lands
in **Studio → Inbox** — answer it there.

## Entry points (Rule 1)

| Entry point | Source | Target |
|---|---|---|
| `new_brief` | Form / email / Asana brief | campaign_strategist |
| `product_launch` | Product-team launch trigger | campaign_strategist |
| `competitor_move` | Competitor pricing/launch signal | market_intelligence |
| `quarterly_planning` | Planning cadence | campaign_strategist |
| `crisis_response` | Brand / PR crisis signal | brand_guardian |
| `email_campaign_ingest` / `email_post_send_analysis` | Your analytics platform (mode=ingest / report) | marketing_analytics |
| `brand_mention_ingest` / `brand_sentiment_sweep` | Your social-listening platform rollups | brand_guardian |
| `weekly_performance` | Weekly sweep (MAP connector) | campaign_orchestrator |
| `schedule_social_posts` / `triage_social_replies` | Social campaign / engagement | social_media |
| `aeo_geo_content_audit` | Content feed (pages) | aeo_geo_optimiser |
| `manual_action` + `direct_call_*` | Team-initiated / ad-hoc | various |

## Wiring the connectors

1. **Analytics** — build an n8n workflow fronting GA4 / Amplitude /
   Looker that returns JSON in `marketing_analytics_agent`'s declared
   yields shape; create the vault connection `analytics_n8n`
   (Infrastructure → Integrations → n8n) with the workflow's webhook URL as its
   base URL. The address is entered only in the vault — never in the config.
2. **MAP sweep** — build an n8n workflow fronting Marketo / HubSpot
   that returns `campaign_orchestrator_agent`'s yields shape; create the
   vault connection `map_n8n` the same way, then uncomment its
   `wake_up: "0 9 * * 1"` cron — in Studio's raw YAML editor (applies live, no restart).
3. **Social listening** — point Brandwatch / Sprout / Talkwalker
   webhooks at the `brand_mention_ingest` / `brand_sentiment_sweep`
   entry points with the rollup fields in the payload.
4. **Slack escalation** — add the Slack credentials as a vault connection
   (Infrastructure → Messaging → Slack), connect Slack on a human seat so a
   Slack channel adapter exists, set `SLACK_MARKETING_CHANNEL`, then
   uncomment the manager's Slack escalation target (shipped commented).

Missing yields are no problem: lenient yields enforcement fills any
absent key with its type default, so downstream conditions always see
a known shape.

## Trust mechanisms

- **No unreviewed publish, ever** — every campaign passes the
  compliance gate and a human approval before `publisher_agent` runs
- **Fail-closed publishing** — the publisher reads the approved
  payload from the pre-gate stash only; no stash → nothing goes live
- **Deterministic compliance floor** — `@chain` scans the actual copy
  against the brand's banned-claim lexicon (any hit blocks publish) and
  the legal-trigger / regulated-industry terms (any hit forces legal
  review); the LLM may raise a flag but can never lower one below this
  floor
- **Deterministic spend floor** — `@chain` recomputes total budget from
  the channel allocation; over the brand's $50K ceiling it forces CMO
  escalation before any creative spend (the LLM can't waive it)
- **Default-deny review** — compliance approves only with zero flagged
  claims, no protected-attribute risk, and brand-safety score ≥ 0.6;
  any high/critical/severe claim forces legal review
- **Replies are typed, then read** — the Inbox has no buttons. The
  reviewer types a reply and a small reply reader (`gpt-4o-mini`) turns
  it into a `verdict`: `approve`, `revise` or `hold`, or `answer` when
  they answered an agent's question (it goes back to only that agent).
  Anything that is not a clear decision reads as `hold`.
- **Silence never publishes** — when a review nobody answers in time
  (manager 8h, legal 24h, CMO 8h) runs out, the seat's
  `fallback_response` (`verdict: hold`, `held_for_review`) goes through
  its routes like any reply and is recorded in the audit log. Nothing is
  published or approved, and nobody is chased automatically.
- **Publish once** — the publisher refuses a campaign the ledger already
  shows as live, so a repeated approval never doubles the spend
- **Crisis always lands on the CMO desk** — `requires_cmo_action` is
  forced true in crisis mode; regulatory / data-breach also routes to
  legal; a campaign-tied signal below the CMO floor routes to the
  marketing manager so the live campaign can be paused
- **Hash-chained WORM audit** — every flow terminus writes a SHA-256
  chained record to `logs/marketing_audit.jsonl`
- **Narration over hidden code** — soft hints ("angry replies →
  crisis path") are declared on the agents as `narration:` blocks the
  Manager reads when it judges each hand-off — visible in YAML, not buried
  in Python. The routes themselves are `can_call` conditions.

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
leafmesh config check
```

Test coverage:
- Config-shape invariants (multi-entry, conditional wires, connector
  agents are integration+connector_config with no module, pure-YAML vs
  module-backed LLM roles, prompts carry every yields key, HITL
  fallbacks default-deny)
- Agent-logic floors (the depth-bar gates): compliance banned-claim →
  publish blocked + legal-trigger → legal review; strategist spend floor
  → CMO escalation over $50K; market-intel threat floor; brand-guardian
  crisis-pause floor (crisis → CMO, regulatory → legal, spike recompute);
  copywriter banned-term self-check; publisher fail-closed + stash bridge
  + publish-once guard; every human reply reaches exactly one route

## Changing the configuration

The agency's configuration lives in its store (Redis), not in a file: this project ships no configuration file. `create-leafmesh --start` loads the team's configuration into the store once, while the store is still empty (`leafmesh config import --if-empty`). `main.py` reads it from the store at start (`LeafMesh.from_store()`). A later start never replaces it, so what you change in Studio is kept.

To change it:

- **Studio** — its settings pages, or the raw YAML editor.
- **CLI** — `leafmesh config export > config.yaml`, edit it, then `leafmesh config import config.yaml` (it is checked before it is saved). `leafmesh config check`, `versions` and `rollback` check, list and restore versions.
- **API** — `PUT /api/yaml/raw` with an `X-API-Key` header and the body `{"yaml_content": "<the whole YAML>", "save_to_disk": true}`, or `PATCH /api/yaml/config` with `{"updates": {...}, "save_to_disk": true}`. Despite its name, `save_to_disk: true` saves the change to the store as a new version; without it the change is held only in memory and lost on restart.

Each save is a new version and applies live on every pod — no restart. (A few settings, such as brokers, make the agency reload itself in place within seconds.)

## Changing a running project (Docker)

What reaches a project that is already running (leafmesh 2.4.497). The
image holds the Python code (no configuration file); `.env` is passed in
when the container is created; the store (Redis) keeps the configuration
and the data on its own volume.

| You change | When it applies |
|---|---|
| An agent in Studio (prompt, model, tools, routes, human seats, schedules, …) | At once, no restart |
| A human seat's `channels` (Slack, email, …) | The agency reloads itself in place within seconds |
| Add or delete an agent in Studio | At once, including routes and schedules |
| A connection in the vault (model keys, MCP, webhooks, connectors, Slack, email) | At once. An agent switched off for a missing connection or address switches back on by itself |
| Anything in `.env` (agency name, store, ports, model keys) | After `docker compose up -d` (the container is recreated) |
| Python code (`agency/*.py`: programmatic agents, tools, `@pre_compose`) | After a rebuild: `docker compose up -d --build` |
| The team's starting configuration | Loaded once by `create-leafmesh --start` into an empty store; after that, change it in Studio |
| Several app containers on one store | A Studio save reaches every one within about 15 seconds |

- Keep model keys in the vault. A key there wins over the same key in
  `.env` (the log warns), and a change applies at once. From 2.4.497 that
  holds for every value the vault holds (endpoints, organisation / project
  ids, cloud identities); the `.env` value returns when the record goes.
- Code the image does not have: an agent marked pure Python
  (`integration: python`) is switched off until its function is in the image;
  any other programmatic agent stays on, and each call to code it does not
  have fails. Rebuild the image with the code first.
- A new Redis volume is an empty store, so `create-leafmesh --start` loads
  the team again as version 1.
- **If the agency refuses to start after an upgrade** (a new leafmesh pin,
  then a rebuild: "Configuration has N error(s) in the stored
  configuration"), repair the stored configuration with the agency stopped:

  ```bash
  docker compose run --rm customer-success leafmesh config check      # each problem, with its line
  docker compose run --rm customer-success leafmesh config versions   # kept versions: which pass, which is in use
  docker compose run --rm customer-success leafmesh config rollback   # back to the newest version that passes (saved as a new version)
  ```

  Or `leafmesh config export > config.yaml`, fix it by hand, then
  `leafmesh config import config.yaml` (it is checked before it is saved).

## Where the data store is set

From leafmesh 2.4.482 the store (Redis or Postgres) is set **only in `.env`** — never in the agency's configuration. A `persistence:` block in the YAML is ignored with a warning on leafmesh 2.4.482–2.4.485; from 2.4.486 the agency refuses to start if that block differs from `.env`, and names each `.env` line to add. The project's `.env` sets the store explicitly (`LEAFMESH_STORE`, `LEAFMESH_AGENCY_NAME`, `REDIS_*`).

- Redis (default): `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD`, `REDIS_DB`; optional `REDIS_DEFAULT_TTL`, `REDIS_SESSION_TTL`, `REDIS_SSL*`, `REDIS_CLUSTER_NODES`.
- Postgres instead: `LEAFMESH_STORE=postgres` plus `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (optional `POSTGRES_SSLMODE`).
- Or the whole server in one value: `REDIS_URL=redis://user:pw@host:6379/0` (`rediss://` turns TLS on) or `DATABASE_URL=postgresql://user:pw@host:5432/db`. The single names fill in what the URL leaves out.
- With Docker Compose the app reaches Redis as `redis` (the service name); compose sets that for you.
- Check it in Studio → **Infrastructure → Datastores**: it shows whether the store is reachable (never the address or password).

## This mesh's sign-in (leafmesh 2.4.497; licence never kept since 2.4.538)

From leafmesh 2.4.497 each mesh signs in to LeafCraft with its own key, not
a key shared by every install.

- **First start.** `create-leafmesh --start` (or `--load`) asks for your
  LeafCraft licence key once (not shown) and signs this environment in: the
  mesh makes a key pair and registers it with that key and
  `LEAFMESH_ENV_TOKEN` from `.env` (copy the environment token from Studio —
  a placeholder such as `development` is refused). The licence key is never
  saved, in `.env` or anywhere else, and later starts don't ask. If your
  organisation turned on "require approval", the first start stops and says
  so: approve it in Studio → **Keys › Mesh access**, then start again.
  Organisation admins get an email for every new registration.
- **Where the key lives.** In the vault, in the store, encrypted with
  `LEAFMESH_VAULT_KEY`: it survives rebuilds and every copy of the app shares
  it. A new Redis volume, or a new vault key, makes a new key pair that
  registers again — revoke the old one in Studio.
- **Check or change it** (in Docker: `docker compose run --rm customer-success leafmesh auth status`):
  - `leafmesh auth status` — credential id, key fingerprint, registration and
    mode, never a key; `--check` signs in now and reports the tokens.
  - `leafmesh auth register` — register now.
  - `leafmesh auth rotate` — a new key pair: once it is active the mesh
    switches to it and revokes the old one. A revoked or expired key is never
    revived; rotate instead.
- **Lost the environment token?** From 5 Dec 2026 Studio shows the licence
  key and environment token only once, when they are made (then only a hint).
  Rotate the environment token in Studio and put the new one in `.env`.
  Rotating it changes where the agency's data is kept in the store, so do it
  before the agency holds data.
- **An existing project whose `.env` says `LEAFMESH_ENV_TOKEN=development`.**
  2.4.497 needs the real token. The token also names where the agency's data
  sits in the store, so with the real token the agency starts on an empty
  store (vault, sessions, board) — the old data stays under the old name. Set
  the real token before you put data in the agency, or contact us to move it.

## Your vault key — back it up

`create-leafmesh` put a `LEAFMESH_VAULT_KEY` in your `.env` when it made this project. It is the master key that encrypts every connection and credential you store in the vault (in Redis / Postgres).

- **Back it up like a master password.** Lose it and every stored connection has to be entered again.
- **Never change or regenerate it** for an existing project — a new key locks the existing vault. To change it, use `leafmesh vault rotate-key`.
- Every copy of the app (every replica) must get the **same** value. Docker Compose passes it in from `.env` as an environment variable.
- Never commit `.env` (it is already in `.gitignore`).
