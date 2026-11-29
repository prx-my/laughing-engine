# flagsmith-experiment (agent skill)

An agent skill that runs a Flagsmith A/B test end to end with the `flagsmith` CLI (v2.0.0): read the ground → plan → approval → flag + variation + metric + experiment → start → results → second approval → complete → `evaluate` to confirm. See [SKILL.md](SKILL.md).

## Demo run (29 Nov 2026)

Every command and its output is in [demo-run.log](demo-run.log). Run against a Development environment: flag `skill_demo__cta`, variation `try_free`, metric `cta_click`, experiment 3029 created → started → results read (no traffic yet) → completed with control → `flagsmith evaluate` confirms visitors get `control`.

## Token count

About **1,750 tokens** for the whole run: ~1,200 for SKILL.md (4,787 bytes) and ~550 for every CLI command and its output (2,200 bytes, see the log). Estimated at 4 bytes per token. Every read uses `--jq`, so no full API response reaches the model.
