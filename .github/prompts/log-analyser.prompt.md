---
mode: agent
agent: qatalyst-log-analyser
model: ['Claude Sonnet 5.5 (copilot)']
description: Analyse a bug attachment using the evidence-specific analyser.
---

Run `qatalyst-log-analyser` for the supplied ticket ID. Its initial routing
step delegates Crashlytics/crash exports to `qatalyst-crashlytics-analyser`;
only ordinary Logcat uses the timestamp/trim/digest loop. Preserve the crash
disposition and never promise Planning readiness for a non-FIX_APP result.
If no ticket ID is supplied, ask using the existing ticket selection rule.
