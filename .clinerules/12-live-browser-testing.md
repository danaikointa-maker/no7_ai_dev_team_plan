# Browser and live Windows verification

- After relevant builds/preliminary tests, run headless browser tests against an
  isolated test instance. Windows headed demo uses Chromium, 1600x900, one worker,
  500ms slow motion, screenshots/video/trace, and a ten-second final display;
  omit artificial waits headless. Collect console/network/API evidence.
- Test real supported login/project/interaction/persistence flows and refresh;
  use approved synthetic accounts only. Include 1920x1080, 1600x900, 1366x768,
  768x1024 and 390x844 visual checks where relevant; preserve existing UI identity.
- For changed screens capture before/after screenshots where safe and available;
  inspect layout, typography, spacing, navigation, forms, modal, scrolling and
  loading/error/empty states. Never automatically approve visual baseline changes.
- Live Windows execution requires actual Windows evidence; otherwise mark
  LIVE_BROWSER_PENDING. Missing WebGL is an environment blocker, not a pass.
  Simulation is never backend worker telemetry. URL load alone is not office pass.
- A remote runner must authenticate SSH, restrict requests to predefined suites,
  never accept arbitrary server-provided shell/paths/URLs, and protect artifacts.
  Use loopback port forwarding to explicitly isolated services, not production.
  No listener, scheduled task, tunnel or external service starts without reviewed
  configuration, isolation, lifecycle, authentication and operator approval.