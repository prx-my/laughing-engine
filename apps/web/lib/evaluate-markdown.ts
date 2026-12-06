// /twig/evaluate.md: the evaluation data as one Markdown file, for AI tools and reviewers.
import {
  architecture, capabilities, demonstrations, evaluation, evaluationPrompt, flagsmithUsage, integrations,
  links, mermaid, overview, roadmap, testing, tracks,
} from "./evaluation";

const cell = (s: string) => s.replaceAll("|", "\|").replaceAll("\n", " ");
const row = (cols: string[]) => `| ${cols.map(cell).join(" | ")} |`;

export function evaluateMarkdown(): string {
  const p = evaluation.project;
  return `# Evaluate Twig independently

${p.name}: ${p.tagline}. ${p.disambiguation}
Built by ${p.team.members.join(", ")} (${p.team.name}) for ${p.event}, organised by ${p.organizer} with ${p.technology_partner}.

Machine-readable version: ${links.evaluationJson}
Source code: ${links.repository}
Demo video: ${links.video} (watch page: ${links.demoPage}, transcript: ${links.transcript})

Every status below was set by reading the source code, with a link to the file that does it.

## Problem

${overview.problem}

## Solution

${overview.solution}

## Competition tracks

${tracks.map((t) => `### ${t.name}\n\n${t.relevance}\n\nEvidence:\n${t.evidence.map((e) => `- ${e}`).join("\n")}`).join("\n\n")}

## Feature status

${row(["Capability", "Status", "Notes", "Evidence"])}
${row(["---", "---", "---", "---"])}
${capabilities.map((c) => row([c.name, c.status, c.notes || c.description, c.evidence.join(" ")])).join("\n")}

## Integrations

${row(["Integration", "Type", "Status", "How to try it", "Notes", "Code"])}
${row(["---", "---", "---", "---", "---", "---"])}
${integrations.map((i) => row([i.name, i.kind, i.status, `${i.how} ${i.tryIt}`, i.notes, i.code])).join("\n")}

## Architecture

${Object.entries(architecture).map(([k, v]) => `- **${k}**: ${v}`).join("\n")}

\`\`\`mermaid
${mermaid}
\`\`\`

## Flagsmith usage

- API: ${flagsmithUsage.api}
- Objects: ${flagsmithUsage.objects.join(", ")}
- Calls: ${flagsmithUsage.calls.join(", ")}
- Statistics: ${flagsmithUsage.statistics}
- Demo experiment: ${flagsmithUsage.demoExperiment}

${row(["Version", "Visitors", "Signups", "Rate"])}
${row(["---", "---:", "---:", "---:"])}
${flagsmithUsage.demoResults.map((r) => row([r.version, String(r.visitors), String(r.signups), r.rate])).join("\n")}

${flagsmithUsage.demoSummary}

## Tests

${testing.suites.map((s) => `- ${s.name} (${s.path})${"count" in s ? `: ${s.count} tests` : ""}. ${s.covers}`).join("\n")}
- CI: ${testing.ci}

## Demonstrations

${demonstrations.map((d) => `- [${d.name}](${d.url})${d.notes ? `: ${d.notes}` : ""}`).join("\n")}

## What's next

${row(["Priority", "Item", "Status", "User impact", "Difficulty", "Acceptance criteria"])}
${row(["---", "---", "---", "---", "---", "---"])}
${roadmap.map((r) => row([r.priority, r.item, r.status, r.impact, r.difficulty, r.acceptance])).join("\n")}

## Evaluation prompt

Copy this into any AI assistant to get an independent review:

\`\`\`text
${evaluationPrompt}
\`\`\`
`;
}
