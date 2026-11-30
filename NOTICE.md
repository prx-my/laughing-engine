# Credits and third-party notices

Twig stands on two open-source projects. Twig's own code is under [LICENSE](LICENSE); the projects below are not. They keep their own licenses, reproduced in full here, and nothing in Twig's license limits the rights those licenses give you.

Twig is an independent project. It is not made, sponsored or endorsed by the opencode authors or by Flagsmith (Bullet Train Ltd).

## opencode

[opencode](https://opencode.ai) ([github.com/anomalyco/opencode](https://github.com/anomalyco/opencode)) is the AI coding agent at the heart of Twig. Our server runs `opencode serve` (`@opencode/cli` 2.3.0, installed in `deploy/Dockerfile`) on localhost behind a password. Every chat gets its own folder and git worktree, and opencode is the agent that reads the repo, writes the change and calls Twig's tools through our MCP server (`apps/api/opencode_client.py`, `apps/opencode/`). Twig is the harness around it: the chats, connectors, approvals and cards.

```
MIT License

Copyright (c) 2025 opencode

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Flagsmith

[Flagsmith](https://www.flagsmith.com) ([github.com/Flagsmith/flagsmith](https://github.com/Flagsmith/flagsmith)) is the open-source feature flag and experimentation platform Twig runs on. Every A/B test Twig runs is a Flagsmith experiment, and every number and verdict Twig shows comes from Flagsmith:

- **Flagsmith Admin API**: the agent creates the metric, the multivariate flag and the experiment, starts it, reads its results and completes it (`apps/api/flagsmith_client.py`).
- **Flagsmith's experiment results**: the visitors, conversions, change and confidence Twig shows are Flagsmith's numbers, and "too early" is Flagsmith's own data threshold. Twig only turns them into plain words (`apps/api/experiment_tools.py`).
- **Flagsmith dashboard**: the official build (`flagsmith/flagsmith-frontend` 2.295.2) is copied into our server image and served read-only, so anyone with a shared link sees the live experiment in Flagsmith's own UI (`apps/api/flagsmith_dashboard.py`).
- **Flagsmith Python SDK** (`flagsmith` 6.7.0, with `flagsmith-flag-engine`): used by the API server.
- **Flagsmith JavaScript SDK** (`@flagsmith/flagsmith`): what the agent wires into a customer's site to serve each version.
- **Flagsmith CLI**: a repo's `flagsmith.json` binding file picks the Flagsmith environment a project uses.

Thank you to Flagsmith for building it in the open and for running Toggle Wars.

```
Copyright (c) 2024 Bullet Train Ltd (https://www.flagsmith.com/) and individual contributors. All rights reserved.
(Flagsmith platform and dashboard)

Copyright (c) 2021 Bullet Train Ltd (https://www.flagsmith.com/) and individual contributors. All rights reserved.
(flagsmith-flag-engine)

Copyright 2022 Bullet Train Ltd. A UK company.
(Flagsmith Python SDK)

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
following conditions are met:

    1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

    2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

    3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

The Flagsmith JavaScript SDK (BSD-3-Clause) and the Flagsmith CLI (MIT) are not shipped in this repository; see their own repositories for their full terms.

## Other open-source parts

The Twig font in `apps/web/public` is under the SIL Open Font License 1.1 ([twig-font-OFL.txt](apps/web/public/twig-font-OFL.txt)). The npm and Python packages in `pnpm-lock.yaml` and `apps/api/uv.lock` keep their own licenses.
