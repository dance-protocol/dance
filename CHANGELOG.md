# Changelog

## v1 draft, 2026-12-08 (fourth revision)

Renamed, while v1 is still a draft:

- **floor host is now dance master**, in every document, schema description,
  rule-code text and `tools.json`. No schema field, enum, rule code or example
  changed.
- The reference implementation moves to `github.com/dance-protocol/dance-master`;
  its command is `dance-master` and its Python package `dance_master`.
- The conformance harness is `harnesses/dance_master_harness.py`; set
  `DANCE_MASTER_SRC` to test a checkout.

## v1 draft, 2026-12-08 (third revision)

Answers to outside reviews (Grok, Gemini):

- **JUDGE.md, normative:** how a host decides, in order, so two hosts given the
  same floor rules reach the same decision. Screening may only decline or hold.
- **rule-codes.json:** fixed rule codes on every hold and decline (`thread.rule`,
  `receipt.rule`, `receipt.claims[].rule`), and error codes on refusals.
- **schemas/v1/floor.schema.json:** the floor's rules are part of the spec
  (protected kinds, scopes and paths; named evidence sources; limits).
- **receipt.approval** carries the signed statement and its proof, so an
  approval can be checked with the owner's public key, without the host.
- **receipt.screening.engine** records which screener ran.
- **evidence:** `probe`, `deployed_includes`, `record` and `attestation` are
  normative; `url`, `git` and `run` are host-specific in v1. `git.rev` must be
  a full commit hash.
- **Identity:** tokens are issued, rotated and revoked by the floor's owner; v1
  has one owner per floor and no identity across floors.
- **brief** and **handoff** are extensions, outside the v1 core, until passkey
  approval of handoffs exists.
- **Repository floors:** the host is the only writer and opens the pull request.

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
