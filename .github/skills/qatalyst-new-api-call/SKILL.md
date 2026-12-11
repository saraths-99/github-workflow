---
name: qatalyst-new-api-call
description: >
  Adds a REST or AppSync call: a response type, a mapping to the domain model and
  a service method returning a publisher, using the existing authenticated
  client, with a mocked test.
---

# qatalyst-new-api-call

Used by `qatalyst-developer` (directly, or via `qatalyst-new-feature`) for a task that adds or changes
a network call. Read `data-layer.instructions.md` first.

## REST

1. Find where the nearest endpoint lives and follow it:
   - locks and users: `ConsumerSdk/Interfaces/Rest`
   - garage door opener cloud calls: `ConsumerSdk/Havasu` (`GDOCloud` requesters over
     `Network<GDOResource>`), not the `GDOSDK` repo, which is the BLE side
   - sign-in: `AuthSDK`
   - the app's own calls (announcements only): `Kwikset/Common/AuthenticatedAPIWorker.swift`, with
     errors as `APIError`
2. Add the `Decodable` response type and map it to the domain model.
3. Add the method on the existing client, with its existing authentication — never a second HTTP
   client.

## AppSync

1. Add or extend the operation next to the existing ones (`ConsumerSdk/GraphQl`), using the generated
   types — don't hand-write a query string a generated operation already covers.
2. Map the result into the domain model.

## Both

- Expose it on the service protocol as an `AnyPublisher`, and add the method to that protocol's mocks.
- Hand off to `qatalyst-test-writer` for a mocked test covering a failure response, not only success.

## Done means

The test mocks the network layer (never a real endpoint), a failure reaches the caller as an error,
and nothing above the service sees the raw response type.
