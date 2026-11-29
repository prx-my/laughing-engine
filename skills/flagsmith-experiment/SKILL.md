---
name: flagsmith-experiment
description: Run a Flagsmith A/B test end to end with the flagsmith CLI, from a one-line hypothesis ("a shorter signup form gets more signups") to a shipped winner. Use when someone asks to test, experiment on, or A/B a change behind a Flagsmith flag, read an experiment's results, or ship/roll back its winner.
---

# Flagsmith experiment

hypothesis → plan → **approval** → flag + variation + metric + experiment → start → results → **approval** → ship winner (or control).

Everything goes through the `flagsmith` CLI (`npm i -g @flagsmith/cli`, then `flagsmith login`). Verbs where the CLI has them; `flagsmith api <path>` for the experimentation endpoints it has no verb for. All paths are under `api/v1/`.

## Rules

1. **Dry run until approved.** Before any write, show the plan (flag, variation key, metric event, split, environment) and the exact commands. Run nothing that writes until the person says yes in this conversation. A yes covers that plan only.
2. **Shipping is a second approval.** `complete/` changes what every visitor sees. Show the result in plain words and ask again.
3. **Refuse** if the flag already has an experiment that is not completed, if the environment name contains `prod` and the person has not named it themselves, or if a step would delete anything. This skill never deletes.
4. **Small output.** Use the CLI's `--jq` (or `| jq`) to cut every read down to the fields below; never print a full API response.
5. Stop at the first error and show it. Do not retry writes.

`P` = project id, `ENV` = environment **key**, `F` = feature id, `V` = variation id, `M` = metric id, `X` = experiment id.

## 1. Read the ground

```bash
flagsmith api "api/v1/environments/?project=$P" | jq -c '.results[]|{name,api_key}'
flagsmith api "api/v1/projects/$P/features/?search=$FLAG" | jq -c '.results[]|{id,name,type}'
flagsmith api "api/v1/environments/$ENV/experiments/" | jq -c '.results[]|{id,name,feature,status}'
```

Rule 3 applies to the last line. Then write the plan (rule 1) and wait.

## 2. Build it (after approval)

```bash
flagsmith feature create $FLAG --value control --enabled          # prints "✓ Created feature NAME (ID)": F is the ID
flagsmith feature variant add $FLAG --value $KEY --key $KEY --weight 0   # every variation needs a key, or exposures are not recorded

echo '{"name":"'$EVENT'","aggregation":"occurrence","direction":"up","definition":{"version":1,"event":"'$EVENT'"}}' \
 | flagsmith api "api/v1/environments/$ENV/experiment-metrics/" -X POST --input - | jq .id

echo '{"feature":F,"name":"...","hypothesis":"...","metrics":[{"metric":M,"expected_direction":"increase"}],
 "experiment_rollout":{"enabled":true,"rollout_percentage":100,
  "feature_state_value":{"type":"string","value":"control"},
  "multivariate_feature_state_values":[{"multivariate_feature_option":V,"percentage_allocation":50}]}}' \
 | flagsmith api "api/v1/environments/$ENV/experiments/" -X POST --input - | jq .id

flagsmith api "api/v1/environments/$ENV/experiments/$X/start/" -X POST | jq -c '{id,status}'
```

`feature_state_value` must be `{"type":"string","value":...}`; the docs' `unicode`/`string_value` shape returns 400. Starting locks the flag.

Tell the person how to wire the site: `@flagsmith/flagsmith` (not the old `flagsmith` package), `init({environmentID, identity, enableEvents: true})`, `getExperimentFlag(FLAG).variant` to pick the version, `trackEvent(EVENT)` on success. Exposures count only while the experiment is running.

## 3. Results

```bash
flagsmith api "api/v1/environments/$ENV/experiments/$X/results/refresh/" -X POST   # at most once per 5 min; 429 says how long to wait
flagsmith api "api/v1/environments/$ENV/experiments/$X/results/" \
 | jq -c '.payload.metrics[0]|{v:(.variants|map_values({n,sum})),i:.inference,srm:.srm_p_value}'
```

Say it in plain words:
- Fewer than 50 visitors or 5 conversions per version → "too early".
- `chance_to_win` above 0.95 → the new version is clearly better; below 0.05 → clearly worse; otherwise "no clear difference yet". It already follows the metric's direction.
- `srm_p_value` below 0.01 → the split is lopsided; don't trust the result.

Give both rates and the lift range. No statistics vocabulary.

## 4. Ship (after the second approval)

```bash
echo '{"rollout_decision":"variant","rollout_variant":V}' \
 | flagsmith api "api/v1/environments/$ENV/experiments/$X/complete/" -X POST --input - | jq -c '{id,status}'
# keep the current version instead:
echo '{"rollout_decision":"control"}' | flagsmith api "api/v1/environments/$ENV/experiments/$X/complete/" -X POST --input - | jq -c '{id,status}'
```

Confirm with `flagsmith evaluate $FLAG --identity <any-id> --json` that visitors now get the shipped version.
