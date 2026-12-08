---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)', 'Claude Sonnet 5 (copilot)']
description: Add a REST or AppSync call (response type, mapping, service method).
---

Run the `qatalyst-new-api-call` skill for the call described in the argument: add the response type or
GraphQL operation, map it to the domain model, expose it on the service protocol as a publisher, then
hand off to `qatalyst-test-writer` for a mocked test.
