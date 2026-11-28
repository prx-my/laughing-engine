# Flagsmith (and Vercel) — what's set up and what works

Everything here was done by CLI and API during the spike, without the dashboard.

## IDs

| Thing | Value |
|---|---|
| Organisation | `qwerty` (42406) |
| Project | `signup-demo` (56986) |
| Environment | `Production`, client key `9vYGwPin8QkJ4osy8JrMbm` (public by design) |
| Warehouse | managed Flagsmith warehouse, already connected |
| Flag | `signup_form` (308335), default `control` |
| Variation | `short`, key `short` (38718) |
| Metric | `Signups completed` (1787) = occurrence of `signup_completed` |
| Spike experiment | `Shorter signup form` (1738) — **completed**, `short` now serves 100% |
| Team API key | `laughing-engine-team` (admin) in the git-ignored `.env` as `FLAGSMITH_API_KEY`. Revoke in Organisation settings → API keys |

Before the demo: create a fresh experiment (the flag serves `short` to everyone right now).

## Calls that work

CLI v2.0.0 at `%USERPROFILE%\.local\bin\flagsmith.exe` (not on PATH). `ENV` = the client key above.

```text
flag        flagsmith feature create signup_form --value control --enabled
variation   flagsmith feature variant add signup_form --value short --key short --weight 0
metric      POST api/v1/environments/ENV/experiment-metrics/
            {"name","aggregation":"occurrence","direction":"up","definition":{"version":1,"event":"signup_completed"}}
experiment  POST api/v1/environments/ENV/experiments/
            {"feature":ID,"name","hypothesis","metrics":[{"metric":ID,"expected_direction":"increase"}],
             "experiment_rollout":{"enabled":true,"rollout_percentage":100,
               "feature_state_value":{"type":"string","value":"control"},
               "multivariate_feature_state_values":[{"multivariate_feature_option":VARIATION_ID,"percentage_allocation":50}]}}
start       POST api/v1/environments/ENV/experiments/ID/start/          (locks the flag)
results     POST …/experiments/ID/results/refresh/   (once per 5 min)   then GET …/results/
end         POST …/experiments/ID/complete/  {"rollout_decision":"variant","rollout_variant":VARIATION_ID}
```

Run API calls as `flagsmith api <path> --method POST --input -` with the JSON on stdin.

## Where Flagsmith's docs are wrong or thin

- **Experiment body:** `feature_state_value` must be `{"type":"string","value":...}`. The guide's `"unicode"` / `string_value` shape returns 400.
- **JS package:** experiments need **`@flagsmith/flagsmith`** (12.6.0). The older `flagsmith` package has no `getExperimentFlag` / `trackEvent`.
- **Ending by API:** not documented; `complete/` above works. Other `rollout_decision` values (control / nothing) untested.
- **Every variation needs a `--key`**, or exposures aren't recorded.

## Results

Shape: `results.payload.metrics[].variants.<key>.{n,sum}` and `.inference.<key>.{lift, ci_low, ci_high, chance_to_win}`, plus `srm_p_value` and hourly timeseries. Events showed up within seconds.
Spike run: 600 visitors → control 28/301 (9.3%), short 63/299 (21.1%) → `chance_to_win 0.996`. Too obvious for a demo; use closer rates.
"Collecting data" until each variation has ≥ 50 identities and ≥ 5 conversions.

## SDK gotchas

- JS: `init({ environmentID, identity, enableEvents: true })`, `getExperimentFlag(name).variant`, `trackEvent(name)`, `flushEvents()`.
- An exposure is only recorded while the experiment is **running**; otherwise the SDK skips silently. Start the experiment before sending traffic.
- Events accept the client key, so the simulator needs no secret.
- Never serve one identity two variations (it gets quarantined).

## Vercel

- Project `signup-demo`, repo https://github.com/Medhansh-741/signup-demo, live at https://signup-demo-phi.vercel.app.
- Git connected: every pushed branch builds (~11 s). Preview protection is off for this project only.
- Branch URL is predictable: `https://signup-demo-git-<branch with / as ->-medhansh541-4428s-projects.vercel.app` (`exp/run-1` → `…-git-exp-run-1-…`).
- `NEXT_PUBLIC_FLAGSMITH_ENVIRONMENT_ID` is set for all environments.
