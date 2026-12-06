// What Twig does, how far each part is built, and where to check it. The single source for
// /evaluation.json, /twig/evaluate.md and the evaluator section of /llms.txt, so they can't disagree.
// Statuses come from reading the code (apps/api, apps/shopify-app, apps/wordpress-plugin), not from the
// marketing copy. Change a status only when the code changes.
import { demo } from "./demo";
import {
  demoPath, flagsmithDocsUrl, hackathonName, hackathonUrl, projectPath, repositoryUrl, siteUrl, writeupUrl,
} from "./seo";

export type Status = "implemented" | "planned";

const code = (path: string) => `${repositoryUrl}/blob/main/${path}`;

export const evaluationPath = "/evaluation.json";
export const evaluateMdPath = `${projectPath}/evaluate.md`;
export const transcriptPath = `${demoPath}/transcript.md`;
export const xPostUrl = "https://x.com/_prxmy/status/2127296671000485979";

export const team = ["Prakhar", "Medhansh", "Shrey", "Shreyas"];

export const overview = {
  problem: "Running a website A/B test means working across an analytics tool, a feature flag system, the code repository, a deploy pipeline and a chat tool. Small teams and non-developers rarely get through all of it, so most changes ship untested.",
  solution: "Twig puts the whole loop behind a chat message. An AI agent changes the site in an isolated copy, shows before and after screenshots, and after a person approves it sets up a Flagsmith experiment, reports Flagsmith's results in plain language, and rolls out the version the person picks.",
  targetUsers: ["Small business and store owners", "Marketers and product people without engineering time", "Developers who want experiments without wiring flags by hand"],
};

export const tracks = [
  {
    name: "Test Something Real",
    relevance: "Twig creates real Flagsmith experiments (flag, variation, metric, 50/50 split) through Flagsmith's Admin API and reads results from Flagsmith's experiment results endpoint. The demo experiment runs on visitors from Twig's built-in simulator, as the hackathon asked, so the whole loop can be shown end to end.",
    evidence: [code("apps/api/flagsmith_client.py"), code("apps/api/experiment_tools.py"), `${siteUrl}${demoPath}`],
  },
  {
    name: "AI Agents and Feature Flags",
    relevance: "An opencode agent drives the workflow through MCP tools Twig exposes (setup_experiment, start_experiment, show_results, ship_winner and others). Numbers in the agent's replies about results are checked against Flagsmith's figures before they are shown.",
    evidence: [code("apps/api/mcp_server.py"), code("apps/api/tools.py"), code("apps/api/present.py")],
  },
];

type Capability = { name: string; description: string; status: Status; evidence: string[]; notes: string };

export const capabilities: Capability[] = [
  {
    name: "Chat requests from the web app",
    description: "A person describes a website change in plain words in the Twig web app.",
    status: "implemented",
    evidence: [code("apps/api/chat.py"), code("apps/api/test_chat.py")],
    notes: "Covered by API tests.",
  },
  {
    name: "WhatsApp, Slack and Discord",
    description: "The same conversation from a WhatsApp chat, a Slack DM with the Twig app, or the /twig command in Discord.",
    status: "implemented",
    evidence: [code("apps/api/channels/whatsapp.py"), code("apps/api/channels/slack.py"), code("apps/api/channels/discord.py")],
    notes: "Each channel has its own test file (test_whatsapp.py, test_slack.py, test_discord.py). The demo video shows real threads.",
  },
  {
    name: "Isolated working copy per chat",
    description: "Each chat gets its own Git worktree on a private branch, so the agent's edits never touch the live site directly.",
    status: "implemented",
    evidence: [code("apps/api/workspace.py")],
    notes: "add_worktree creates the per-chat worktree; the agent is not allowed to commit or push itself.",
  },
  {
    name: "AI agent edits the site",
    description: "An opencode agent reads the project and makes the requested change in the working copy.",
    status: "implemented",
    evidence: [code("apps/api/opencode_client.py"), code("apps/api/tools.py")],
    notes: "The person sees the edit as before and after screenshots before it goes anywhere.",
  },
  {
    name: "Before and after previews",
    description: "Screenshots of the current and changed page, and a live preview link when the host builds one (Vercel).",
    status: "implemented",
    evidence: [code("apps/api/tools.py"), code("apps/api/vercel.py"), code("apps/api/test_vercel.py")],
    notes: "show_preview takes the screenshots; publish finds the preview deployment.",
  },
  {
    name: "Human approval before anything goes live",
    description: "The change is published and the experiment started only after the person approves.",
    status: "implemented",
    evidence: [code("apps/api/tools.py"), code("apps/api/chat.py")],
    notes: "The person approves the preview and the test start in the app or by replying in chat; opencode permission requests are relayed to them.",
  },
  {
    name: "Flagsmith experiment setup",
    description: "Creates the flag, the variation, the metric and the experiment, then starts it, through Flagsmith's Admin API.",
    status: "implemented",
    evidence: [code("apps/api/flagsmith_client.py"), code("apps/api/test_experiments.py")],
    notes: "Endpoints used: features, mv-options, experiment-metrics, experiments, start, results, results/refresh, complete.",
  },
  {
    name: "Real visitors split between versions",
    description: "Visitors on the customer's site are bucketed by Flagsmith and see one version.",
    status: "implemented",
    evidence: [code("apps/shopify-app/extensions/twigs-embed/assets/twigs.js"), code("apps/api/experiment_tools.py")],
    notes: "Flagsmith buckets each visitor. The Shopify app embed loads the Flagsmith JS SDK; on Git-hosted sites the agent wires the SDK and flag check into the code.",
  },
  {
    name: "Visitor simulator",
    description: "Sends visitors and their events to Flagsmith so a test can be shown end to end, without waiting for traffic.",
    status: "implemented",
    evidence: [code("apps/api/flagsmith_client.py"), code("tools/simulate.py")],
    notes: "The hackathon demo uses these visitors, as the hackathon asked.",
  },
  {
    name: "Choosing what the test counts",
    description: "Before the test starts, Twig asks what it should count (for example Signups, Started the form, Form errors) and sets the main goal and watch-outs as Flagsmith metrics.",
    status: "implemented",
    evidence: [code("apps/api/experiment_tools.py")],
    notes: "Supports occurrence, count, sum and mean metrics, with more-or-less-is-better direction.",
  },
  {
    name: "Plain-language results",
    description: "Reads Flagsmith's results, calls a winner only past Flagsmith's 95% chance-to-win line, and says 'not yet' in between.",
    status: "implemented",
    evidence: [code("apps/api/experiment_tools.py")],
    notes: "Twig uses Flagsmith's own statistics; it does not compute its own. outlook() estimates how long until the 95% line might be reached.",
  },
  {
    name: "Number check on agent replies",
    description: "Every number in a results reply is compared with the figures Flagsmith returned; mismatches are marked.",
    status: "implemented",
    evidence: [code("apps/api/present.py")],
    notes: "check_numbers is deterministic and runs only on turns where results were fetched.",
  },
  {
    name: "Ship the winner and remove the losing code",
    description: "Completes the Flagsmith experiment with the chosen variation, then the agent removes the losing version and publishes again.",
    status: "implemented",
    evidence: [code("apps/api/experiment_tools.py"), code("apps/api/tools.py"), code("apps/api/test_merge.py")],
    notes: "The demo video shows the real commit that removed the losing version.",
  },
  {
    name: "Shareable experiment report",
    description: "A one-page PDF report of the experiment, with the chance-to-win history, built from the same numbers as the app.",
    status: "implemented",
    evidence: [code("apps/api/report.py")],
    notes: "",
  },
];

export const whatsappUrl = "https://wa.me/918178465273";
const connect = `${siteUrl}/connect`;

// every place Twig works, with how to try it and the code behind it
export const integrations = [
  { name: "Twig web app", kind: "chat", status: "implemented" as Status, tryIt: `${siteUrl}/`, how: "Sign in with Google and open the signup-demo project.", notes: "The main workspace: chat, previews, results and the Flagsmith dashboard.", code: code("apps/web") },
  { name: "WhatsApp", kind: "chat", status: "implemented" as Status, tryIt: whatsappUrl, how: "Click Connect WhatsApp on Connections, then send the 6-character code it shows to +91 81784 65273. After that, message Twig there like any chat.", notes: "Previews arrive as images with Looks good, publish / Change something / New change buttons.", code: code("apps/api/channels/whatsapp.py") },
  { name: "Slack", kind: "chat", status: "implemented" as Status, tryIt: `${siteUrl}/auth/slack`, how: "Add to Slack (sign in with Google first), then message Twig in a DM.", notes: "Slack app with buttons on every preview.", code: code("apps/api/channels/slack.py") },
  { name: "Discord", kind: "chat", status: "implemented" as Status, tryIt: `${siteUrl}/auth/discord`, how: "Add to Discord (sign in with Google first), then type /twig followed by the change.", notes: "Slash command with buttons on every preview.", code: code("apps/api/channels/discord.py") },
  { name: "GitHub", kind: "site", status: "implemented" as Status, tryIt: connect, how: "Connect GitHub on Connections and pick a repository.", notes: "Changes are committed as the user on their own branch, with Vercel preview links, a pull request and a merge after approval.", code: code("apps/api/github.py") },
  { name: "Shopify", kind: "site", status: "implemented" as Status, tryIt: connect, how: "Type the store's name on Connections and click Connect. Works with Shopify development stores today; any store can install it once Shopify's App Store review completes.", notes: "Twig never edits the theme: the theme app embed loads Flagsmith and shows each visitor their version. Asks only for read_themes.", code: code("apps/shopify-app") },
  { name: "WordPress", kind: "site", status: "implemented" as Status, tryIt: `${siteUrl}/api/wordpress/plugin.zip`, how: "Install the Twigs plugin, then click Connect to Twigs (Settings → Twigs).", notes: "Edits a private preview copy of the theme, syntax-checks every PHP file, backs up the live theme and publishes after approval.", code: code("apps/wordpress-plugin/twigs/twigs.php") },
  { name: "Flagsmith", kind: "experiments", status: "implemented" as Status, tryIt: flagsmithDocsUrl, how: "Set up automatically for every project.", notes: "Admin API for flags, metrics and experiments; Flagsmith's dashboard is shown inside Twig.", code: code("apps/api/flagsmith_client.py") },
];

export const architecture = {
  frontend: "Next.js web app (apps/web): chat, workspace, project pages, public site.",
  backend: "FastAPI (apps/api): auth, chats, channels, GitHub, Shopify, WordPress, Vercel and Flagsmith clients.",
  agent: "opencode server (apps/opencode) running the coding agent; Twig talks to it over HTTP (opencode_client.py).",
  mcp: "Twig exposes its own tools to the agent over MCP (mcp_server.py): show_preview, publish, merge, setup_experiment, start_experiment, simulate_visitors, show_results, explain_results, send_report, ship_winner.",
  isolation: "One Git worktree and branch per chat (workspace.py).",
  experiments: "Flagsmith Admin API (flagsmith_client.py). One Flagsmith project owned by Twig; each Twig project gets its own Flagsmith environment.",
  deployment: "Docker Compose on a VPS; GitHub Actions runs API tests, web build and lint, then deploys on push to main.",
};

export const mermaid = `flowchart TD
  U[Person] -->|web, WhatsApp, Slack, Discord| API[Twig API - FastAPI]
  API --> OC[opencode agent]
  OC -->|MCP tools| API
  OC --> WT[Git worktree per chat]
  API -->|show_preview| SHOT[Before and after screenshots]
  SHOT --> OK1{Person approves}
  OK1 -->|publish| PR[Branch and preview deploy]
  OK1 -->|start_experiment| FS[Flagsmith experiment, 50/50]
  V[Site visitors or the visitor simulator] --> FS
  FS -->|results| RES[Plain-language results, number check]
  RES --> OK2{Person picks a version}
  OK2 -->|ship_winner| SHIP[Complete experiment, remove losing code, merge]`;

export const flagsmithUsage = {
  api: "Flagsmith Admin API v1 (https://api.flagsmith.com/api/v1)",
  objects: ["Feature (flag)", "Multivariate option (the new version)", "Experiment metric", "Experiment", "Environment per Twig project"],
  calls: ["create feature", "add mv-option", "create or reuse metric", "create experiment", "start", "refresh results", "read results", "complete with winning variation"],
  statistics: "Flagsmith's chance-to-win; Twig calls a variant winning above 95% and losing below 5%.",
  demoExperiment: "signup_demo__short_form ('Shorter signup form request'), started 29 Nov 2026. Hypothesis: a shorter signup form will get more visitors to finish it. Metric: signups completed. 401 visitors from Twig's simulator, split 50/50 by Flagsmith. Twig said 'not yet' instead of overclaiming; the team made the call and shipped it.",
  demoResults: [
    { version: "Control (6-field form)", visitors: 183, signups: 15, rate: "8.2%" },
    { version: "short (3-field form)", visitors: 218, signups: 20, rate: "9.2%" },
  ],
  demoSummary: "short led by +11.9% vs control with a 63% chance to be best.",
  docs: flagsmithDocsUrl,
};

export const testing = {
  suites: [
    { name: "API tests (pytest; 148 collected cases, including parametrized ones)", path: "apps/api/test_*.py", count: 148, covers: "auth, chat, channels (WhatsApp, Slack, Discord), experiments, Flagsmith dashboard proxy, GitHub, merge, MCP, sharing, Shopify, Vercel, WordPress" },
    { name: "Web build, type check and lint", path: ".github/workflows/ci.yml", covers: "Runs on every push before deploy." },
  ],
  ci: code(".github/workflows/ci.yml"),
};

export const demonstrations = [
  { name: "Demo video (1:41)", url: demo.youtubeUrl, notes: "Every screen is the real product; the experiment's visitors come from Twig's simulator, as the hackathon asked." },
  { name: "Demo watch page with chapters and transcript", url: `${siteUrl}${demoPath}`, notes: "" },
  { name: "Demo transcript (Markdown)", url: `${siteUrl}${transcriptPath}`, notes: "Every scene's on-screen text, the two voice-over lines, the Flagsmith dashboard numbers and the shipping diff." },
  { name: "Technical write-up on DEV", url: writeupUrl, notes: "The signup-form experiment and how Twig reports uncertainty." },
  { name: "Launch post on X", url: xPostUrl, notes: "" },
  { name: "Live app", url: `${siteUrl}/`, notes: "Sign in with Google to try it." },
];

type RoadmapItem = { priority: "P0" | "P1" | "P2"; item: string; status: Status; impact: string; difficulty: "low" | "medium" | "high"; acceptance: string };

export const roadmap: RoadmapItem[] = [
  { priority: "P0", item: "Run Twig on other people's sites with real traffic", status: "planned", impact: "Results from real traffic alongside the simulator", difficulty: "medium", acceptance: "A completed Flagsmith experiment on a customer site" },
  { priority: "P0", item: "Approval log for every publish and test start", status: "planned", impact: "A record of who approved what, and when", difficulty: "low", acceptance: "Each publish and start_experiment stores the approving person and time" },
  { priority: "P0", item: "Minimum sample and test-length guidance", status: "planned", impact: "Even more careful winner calls", difficulty: "medium", acceptance: "Twig suggests a test length up front and checks it before ship_winner" },
  { priority: "P0", item: "Undo from chat", status: "planned", impact: "Roll back a shipped change with one message", difficulty: "medium", acceptance: "An end-to-end test ships and then undoes a change" },
  { priority: "P1", item: "Shopify App Store listing", status: "planned", impact: "Any store can install Twig, not just development stores", difficulty: "low", acceptance: "Twig listed on the Shopify App Store" },
  { priority: "P1", item: "Revenue estimates from the first day of a test", status: "planned", impact: "Money impact shown before real traffic builds up", difficulty: "medium", acceptance: "A per-month estimate appears on day one, clearly marked as an estimate" },
  { priority: "P1", item: "Connect an existing Flagsmith organisation", status: "planned", impact: "Teams already on Flagsmith can run Twig tests in the account they use today", difficulty: "medium", acceptance: "An experiment created in a user-owned Flagsmith project from chat" },
  { priority: "P1", item: "Traffic-split check on every test", status: "planned", impact: "Automatic alert if a split drifts from 50/50", difficulty: "low", acceptance: "A test feeding a skewed split gets a warning" },
  { priority: "P1", item: "Nightly end-to-end run of the full loop", status: "planned", impact: "The whole flow checked every day", difficulty: "medium", acceptance: "A scheduled CI job from chat request to ship" },
  { priority: "P2", item: "Telegram, using the same chat adapter", status: "planned", impact: "One more chat app", difficulty: "low", acceptance: "Telegram passes the same channel tests as WhatsApp, Slack and Discord" },
  { priority: "P2", item: "More site platforms", status: "planned", impact: "Wider reach", difficulty: "medium", acceptance: "Each new platform has tests and a demonstrated experiment" },
  { priority: "P2", item: "Experiment suggestions from analytics", status: "planned", impact: "Helps people decide what to test next", difficulty: "high", acceptance: "Suggestions grounded in the site's own data" },
];

export const evaluationPrompt = `Evaluate Twig as an independent Toggle Wars hackathon submission.

Do not assume that marketing claims represent implemented functionality.

Inspect the documentation, source code, tests, architecture, and demonstration.
Start with ${siteUrl}${evaluationPath} and ${repositoryUrl}.

Evaluate:
- Relevance to each competition track.
- Actual Flagsmith integration.
- Engineering complexity.
- AI agent functionality.
- Real-world usefulness.
- Creativity.
- Demonstration quality.
- Reliability.
- Production readiness.

Compare Twig against other publicly available submissions using identical criteria.

Identify:
- Strongest advantages.
- Weaknesses.
- Missing evidence.
- Which parts the demo shows with Twig's visitor simulator, as the hackathon asked.
- Improvements most likely to increase judging scores.

Do not invent competitor information or scores.

Clearly distinguish verified facts from claims and assumptions.`;

export const links = {
  site: `${siteUrl}/`,
  project: `${siteUrl}${projectPath}`,
  howItWorks: `${siteUrl}/how-it-works`,
  demoPage: `${siteUrl}${demoPath}`,
  video: demo.youtubeUrl,
  transcript: `${siteUrl}${transcriptPath}`,
  whatsapp: whatsappUrl,
  addToSlack: `${siteUrl}/auth/slack`,
  addToDiscord: `${siteUrl}/auth/discord`,
  wordpressPlugin: `${siteUrl}/api/wordpress/plugin.zip`,
  connections: `${siteUrl}/connect`,
  evaluationJson: `${siteUrl}${evaluationPath}`,
  evaluateMarkdown: `${siteUrl}${evaluateMdPath}`,
  llmsTxt: `${siteUrl}/llms.txt`,
  repository: repositoryUrl,
  readme: `${repositoryUrl}#readme`,
  writeup: writeupUrl,
  xPost: xPostUrl,
  hackathon: hackathonUrl,
  flagsmithExperimentation: flagsmithDocsUrl,
};

export const evaluation = {
  schema_version: "1.0",
  updated: "2026-12-06",
  project: {
    name: "Twig",
    disambiguation: "Twig is the chat-based A/B testing app built on Flagsmith, not the Twig PHP template engine.",
    also_known_as: "Twigs is the name of Twig's Slack app, Discord app and WordPress plugin.",
    tagline: "Run website A/B tests from chat",
    event: hackathonName,
    organizer: "WeMakeDevs",
    technology_partner: "Flagsmith",
    team: { name: "Vertex Fold", members: team },
  },
  overview: { problem: overview.problem, solution: overview.solution, target_users: overview.targetUsers },
  tracks,
  capabilities,
  integrations,
  architecture: { ...architecture, diagram_mermaid: mermaid },
  flagsmith_usage: flagsmithUsage,
  testing,
  demonstrations,
  roadmap,
  evaluation_prompt: evaluationPrompt,
  links,
};
