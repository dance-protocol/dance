# Changelog

## v1 draft, 2026-12-08 (second revision)

Breaking, while v1 is still a draft:

- **approval:** the schema now describes the statement that is really signed:
  `{v, purpose: decide|view, rp_id, request_id, change_hash, decision, nonce,
  issued_at}`. The earlier schema named fields and purposes
  (`parse-steward-decision`, `item`, `floor`, `expires_at`) that no
  implementation signed, and carried a vendor name.
- **receipt:** `approval` replaces `steward`.

Added:

- **evidence:** `record`, a quote found in an accepted thread on the same floor
  (earns at most `supported`); `attestation` may name its `thread`.
- **thread:** state `queued` (waiting for its turn), `reason`, message kinds
  `info` and `withdraw`, and the proposal body fields `changes`, `read_seq`,
  `escalate`.
- **tools:** `ask` returns `log_seq`. `propose` takes `read_seq` (declined as
  out of date if a subject changed since), `escalate`, `changes` (file floors)
  and `wait_s`, and may answer `queued` with a place in line.
- **vectors/webauthn:** a WebAuthn assertion every host must verify.
- THREAT-MODEL.md, WHY-NOT.md, SERVICES.md, GOVERNANCE.md, `conformance/`.

## v1 draft, 2026-12-08

First publication: seven record schemas, examples, RFC 8785 and record hash
vectors, and the five MCP tools.
