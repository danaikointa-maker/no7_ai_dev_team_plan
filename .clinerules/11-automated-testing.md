# Automated testing and evidence

- Inspect installed tools, package manager, scripts and test isolation before
  installation or execution. Use the existing npm workspace and lockfile for JS;
  use the existing Python test environment for Python. The owner requested
  Playwright as a development dependency; record changes and scope, and avoid
  system-wide installs or running unreviewed package scripts.
- Tests use explicitly isolated test services, databases and synthetic accounts;
  never use existing Kanbo/production data, real workers or live credentials.
- Inspect Node, npm/pnpm/yarn, Python, pytest, Playwright, Chromium, ESLint,
  TypeScript and Vitest/Jest availability before setup. Configure relevant
  headless/headed suites for screenshots, video, traces, HTML reports and
  console/network/API assertions; report missing tools and skips honestly.
- Capture actual build, static, unit, integration, API and regression results;
  distinguish expected error cases from unexpected 4xx/5xx, console, network,
  runtime, DB, auth, stuck-loading, asset and realtime failures.
- Keep batch IDs sequential after the latest actual tracker batch. Record phase,
  tasks, files, outcomes, errors, timing, evidence and commit in `reports/batches/`.
  Reports/artifacts can contain credentials and private data: redact before sharing;
  never commit raw videos, traces, screenshots, logs, test results or secrets.