# Changelog

## v1 draft, 2026-12-08 (fifth revision)

Fixes from trials with real agents: search missed what was on the floor, a bot
could not update another's ordinary fact, and the audit could not be done with
the tools a host ships.

Breaking:

- **`claim.supersedes` is an array** of claim ids (was one string).
- **`ask` returns unverified claims in `notes`**, no longer in `claims`.
- **`include_notes` has no fixed default.** A floor rule, `notes_default`,
  decides; it is false when the rules do not say.
- **`ask` matching is normative:** ASCII case folding, words split at anything
  that is not a letter or digit, a final `s` ignored, and a subject the query
  hits returned whole.
- **One-value subjects:** superseding another runtime's value now needs
  `replaces` (`replace.required`), and a verified value is no longer replaced
  because its source failed to answer (`claim.unchecked`).
- **A retire plus an assert on the same subject** is judged as an update: where
  the retire alone was held with `retire.not_own`, it now needs `read_seq` and
  follows the replacing rules.
- **A held proposal** reports claims that would pass as `waiting`, not
  `accepted`.
- **`holds_until`** is checked only for verified or asserted claims whose source
  the floor names.
- **`status`** returns `receipts` beside the thread record.

Added:

- **Replacing:** `replaces` on an assert, which requires `read_seq`; rule codes
  `replace.invalid`, `replace.contested`, `replace.cap`; `claims[].supersedes`
  on receipts.
- **`request_owner`** on a proposal (`owner.review_requested`).
- **`also_live`** in `propose` answers (MUST) and `similar_subjects` (MAY).
- **Class `auditor`**, which only reads (`auth.read_only`).
- **Checking an approval without the host**, step by step.
- **Restore** (optional): `op: restore`, `restore.invalid`, `owner.restore`.
- **Tools:** `value` and `holds_until` on claims, `history` and, on repository
  floors, `path` on `ask`. A retire no longer needs `kind` and `text`. The tool
  text no longer advises rephrasing text that screening flagged.
- **Conformance** checks for matching, replacing, the owner-review request,
  auditors, receipts in `status`, and the older retire, weaker and conflict
  rules.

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
