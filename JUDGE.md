# The judge (normative)

This page says how a dance master decides. The words MUST, MUST NOT and MAY are
used as in RFC 2119. Two conforming hosts that are given the same floor rules,
the same log, the same proposal, the same screening result and the same answers
from the network sources the rules name MUST reach the same outcome, the same
claim statuses and the same rule codes. Reason texts are free.

The rule and error codes are listed in [`rule-codes.json`](rule-codes.json).
The floor rules follow [`schemas/v1/floor.schema.json`](schemas/v1/floor.schema.json).
The conformance suite in `conformance/` tests this page.

## 1. Who is calling

1. Every call carries a runtime token. The host looks it up by its SHA-256 in
   its registry. Unknown: refuse with `auth.unknown_token`. Frozen: refuse with
   `runtime.frozen`.
2. The registry entry gives the runtime's name, the person it acts for and its
   class: `operator` (acts for the owner) or `bot`. Records carry these values.
   A name, person or role written in the request MUST NOT be used for any
   decision; a host MAY keep it as `claimed_who`.
3. A runtime over its daily budget is refused with `budget` and `retry_after_s`.

### Tokens

- The floor's owner issues tokens: at least 128 random bits, shown once,
  stored only as their SHA-256. Records never carry a token.
- The owner can add, rotate and revoke a token at any time. A revoked token is
  refused from the next call.
- v1 has one owner per floor. Agents acting for other people get tokens from
  that owner. Identity across floors, and floors that trust each other, are not
  in v1.

## 2. Screening

Screening reads the proposal's intent, claim texts and file contents for
instructions aimed at an AI reader.

- Screening MAY only make an outcome stricter. A host MUST NOT accept a
  proposal because screening passed it.
- `block`: decline with `screening.block`.
- `review`: decline with `screening.review`, unless the proposal sets
  `escalate`, in which case hold it with `screening.escalated`.
- `allow` and `report`: continue.
- If screening cannot answer, refuse the call with `screening.unavailable` and
  write nothing.
- The receipt records the disposition and the screener's name
  (`screening.engine`), so a later reader knows why, even though another
  screener might have answered differently.

A host without a screener treats every text as `allow` and says so in its
health answer. Screening is a filter, not the authority: protected classes are
held whatever screening says.

## 3. The proposal as a whole

In this order; the first that applies decides:

1. A `change` on a memory floor that carries `changes`: decline, `floor.no_files`.
2. A `change` on a repository floor that carries `claims`: decline, `floor.no_claims`.
3. A `change` with nothing to change: decline, `change.empty`.
4. `read_seq` is set, and a claim about a subject the proposal touches (or the
   subject of a claim it retires) was written to the log after that position:
   decline, `stale`.
5. `flag` and `task` proposals open a thread (`open`), or are held under 2.
6. Otherwise decide each claim (section 4). If any claim is declined, the whole
   proposal is declined with the first declined claim's rule. Else, if any is
   held, the proposal is held with the first held claim's rule. Else it is
   accepted. Nothing is applied until every claim is decided.

On a busy floor a proposal waits its turn as a `queued` thread and is decided
against the floor as it stands at its turn. Turns MUST be first come, first
served for each runtime.

## 4. One claim (memory floors)

### Shape
- `op` is not `assert` or `retire`, or `about` is empty: decline, `claim.malformed`.
- `text` is longer than the floor's limit for its kind (`limits[kind]`, else
  `limits.default`): decline, `claim.too_long`.

### Evidence and status
Only evidence from a source the floor rules name for the claim's subject
(`properties[subject].evidence`, matched on the fields listed for each type)
counts. Evidence from any other source is ignored, not failed.

| Type | Normative in v1 | The host checks |
|---|---|---|
| `probe` | yes | GET `get` (named exactly in the rules) through an egress guard that refuses private, loopback, link-local and carrier-grade NAT addresses and redirects; the JSON value at `path` equals `equals`, compared as strings. |
| `deployed_includes` | yes | Read the live commit at `live`/`path` (named in the rules); `commit` is an ancestor of it in the host's own clone of `repo`. |
| `record` | yes | The `quote` appears word for word in a message (or message `seq`) of a thread on this floor whose state is `accepted`, `accepted_modified` or `done`. |
| `attestation` | yes | An owner approval the host itself verified for the thread it is applying now (section 6). Otherwise it counts for nothing. |
| `url`, `git`, `run` | no | Host-specific in v1. Two hosts need not agree. |

Then:

- Named evidence is present and any of it fails: decline, `evidence.failed`.
- `record` evidence is present and fails: decline, `evidence.record_failed`.
- Status: `verified` if named evidence is present and all of it passes; else
  `asserted` if an owner approval counts (section 6); else `supported` if
  `record` evidence passes; else `unverified`.

### Against the floor
- A live claim about the same subject has the same text and value: decline,
  `claim.duplicate`.
- The subject is single-valued (`properties[subject].single`) and holds a live
  claim with another value:
  - a `verified` rival whose own evidence no longer passes is superseded;
  - a rival with a stronger status: decline, `claim.weaker`;
  - a rival with the same status, and that status is `verified` or `asserted`:
    hold, `claim.conflict`;
  - otherwise the rival is superseded.
- The claim's kind is in `protected.kinds`: hold, `protected.kind`, unless an
  owner approval counts. Its scope is in `protected.scopes`: hold,
  `protected.scope`, unless an owner approval counts.
- Otherwise accept.

### Retiring
- No live claim with that id: decline, `retire.nothing_live`.
- Accept if an owner approval counts, if the claim's own `holds_until`
  condition now holds, or if named evidence passes and the claim is not
  protected.
- Otherwise, if the claim is `verified`, `asserted` or protected: hold,
  `retire.protected`.
- Otherwise accept if the caller is an operator or proposed the claim; else
  hold, `retire.not_own`.

## 5. Repository floors

A `change` carries `changes` (whole-file `put` or `delete`). Paths are
relative, use `/`, and have no empty, `.`, `..` or `.git` parts. A change
touching a path that matches `protected.paths` is held with `protected.path`
until the owner approves. Otherwise the host, holding the only write
credential, opens a pull request; the thread is `open` while it is open,
`accepted` when merged (the receipt names the merge commit in `applied_rev`),
`declined` with `owner.declined` when closed unmerged, and `needs_info` when
changes are requested or required checks fail. A change the repository cannot
take (deleting a file that is not on the base branch, writing onto a folder) is
declined with `repository.refused`; one that leaves every file as it was, with
`change.empty`. Withdrawing the thread closes its pull request. Agents never
hold a credential that can push: give write access only to the host's account,
and restrict the default branch and the `dance/*` branches to it.

## 6. The owner's decision

1. The owner signs an approval statement (`schemas/v1/approval.schema.json`)
   naming the held thread (`request_id`), the decision, and `change_hash`: the
   SHA-256 of the RFC 8785 form of `{floor, thread, intent, proposer, claims,
   changes?}` as the host holds it.
2. The host MUST recompute `change_hash` itself, check the proof against the
   key it pinned when the owner enrolled, and refuse a statement for another
   thread, another change, another key or one already used (`approval.refused`).
3. Approve: the host decides the thread again (section 4) with the approval
   counting, applies it if every claim is now accepted, and writes a receipt
   whose `approval` carries the signed statement and its proof. Anyone with
   the owner's public key can check it without trusting the host.
4. Decline: the thread is `declined` with `owner.declined`.
5. A held thread with no decision after `held_expiry_hours` expires with
   `held.expired`.

An approval counts only while the host applies the thread it was verified for.
Copied into another proposal as `attestation` evidence, it counts for nothing.

## 7. Receipts and the log

Every decision appends a receipt (`schemas/v1/receipt.schema.json`) to a
hash-chained log: each entry's hash is the SHA-256 of the RFC 8785 form of
`{seq, prev, body}`. The receipt is signed with the host's Ed25519 key over its
RFC 8785 form. A witness MAY countersign log positions (SERVICES.md).

## 8. Errors

A refused call returns `{code, reason, retry_after_s}`, with `code` from
`rule-codes.json` (`errors`). Nothing is written.

## 9. Transport

v1 is the five MCP tools. `watch` is a long poll (at most 55 seconds). Push
delivery, floor discovery and host-to-host messages are not in v1.

## Extensions outside the v1 core

`brief` and `handoff` are extensions. They are published so tools can share
them, but a host does not need them to conform, and the conformance suite does
not test them. `handoff` stays an extension until passkey approval of handoffs
fills `person_approval`.
