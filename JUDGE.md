# The judge (normative)

This page says how a dance master decides, and what it shows. The words MUST,
MUST NOT, SHOULD, SHOULD NOT and MAY are used as in RFC 2119. Two conforming hosts that are given the same floor rules,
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
   class: `operator` (acts for the owner), `bot`, or `auditor` (reads only).
   Records carry the name and the person.
   A name, person or role written in the request MUST NOT be used for any
   decision; a host MAY keep it as `claimed_who`.
3. An `auditor` that calls `propose` or `reply` is refused with
   `auth.read_only`. Nothing is written.
4. A runtime over its daily budget is refused with `budget` and `retry_after_s`.

### What a caller may read

A caller may read a claim when it is an `operator`, or the claim's scope is not
in `protected.scopes`. A thread is **private** when a claim in any of its
messages names a protected scope.

| Class | Claims | Threads (`status`, `watch`, `ask`) |
|---|---|---|
| `operator` | all | all |
| `bot` | outside protected scopes | its own (proposer or participant), never a private one |
| `auditor` | outside protected scopes | every thread that is not private and does not act on a claim in a protected scope (by `claim`, `replaces` or what it superseded) |

A thread the caller may not read is answered as `thread.not_found`.

### Tokens

- The floor's owner issues tokens: at least 128 random bits, shown once,
  stored only as their SHA-256. Records never carry a token.
- The owner can add, rotate and revoke a token at any time. A revoked token is
  refused from the next call.
- v1 has one owner per floor. Agents acting for other people get tokens from
  that owner. Identity across floors, and floors that trust each other, are not
  in v1.

## 2. Screening

Screening reads the proposal's intent, claim texts, string values and file
contents for instructions aimed at an AI reader.

- Screening MAY only make an outcome stricter. A host MUST NOT accept a
  proposal because screening passed it.
- `block`: decline with `screening.block`.
- `review`: decline with `screening.review`, unless the proposal sets
  `escalate`, in which case hold it with `screening.escalated`.
- `allow` and `report`: continue.
- A proposal that sets `request_owner` (section 4) may reach the owner that way
  only if screening says `allow`. On `report`, or on `review` with `escalate`,
  refuse the call with `not_allowed`. `block`, and `review` without `escalate`,
  are declined as above.
- If screening cannot answer, refuse the call with `screening.unavailable` and
  write nothing.
- The receipt records the disposition and the screener's name
  (`screening.engine`), so a later reader knows why, even though another
  screener might have answered differently.

A host without a screener treats every text as `allow` and says so in its
health answer. Screening is a filter, not the authority: protected classes are
held whatever screening says.

## 3. The proposal as a whole

`request_owner` goes only on a `change` with `claims` on a memory floor; refuse
it anywhere else with `request.invalid`. A runtime MUST NOT have more than 3
threads with `request_owner` that are `queued` or `held`; refuse another with
`queue.full`.

Then, after screening, in this order; the first that applies decides:

1. A `change` on a memory floor that carries `changes`: decline, `floor.no_files`.
2. A `change` on a repository floor that carries `claims`: decline, `floor.no_claims`.
3. A `change` with nothing to change: decline, `change.empty`.
4. `read_seq` is set, and a claim about a subject the proposal touches (or the
   subject of a claim it retires) was written to the log after that position:
   decline, `stale`.
5. `flag` and `task` proposals open a thread (`open`), or are held under 2.
6. Otherwise decide each claim (section 4). If any claim is declined, the whole
   proposal is declined with the first declined claim's rule. Else, if any is
   held, the proposal is held with the first held claim's rule. Else, if
   `request_owner` is set, it is held with `owner.review_requested`. Else it is
   accepted. (A proposal held under 2 names `screening.escalated`.) Nothing is
   applied until every claim is decided.

In a held proposal nothing is written, so the answer MUST NOT call any claim
`accepted`: a claim that would pass alone has the outcome `waiting`. The answer
MAY say which claims are held and how to split the proposal (`held_because`).

On a busy floor a proposal waits its turn as a `queued` thread and is decided
against the floor as it stands at its turn. Turns MUST be first come, first
served for each runtime.

## 4. One claim (memory floors)

### Shape
- `op` is not `assert` or `retire` (or `restore`, section 6, on a host that
  offers it), or `about` is empty: decline, `claim.malformed`.
- `text` is longer than the floor's limit for its kind (`limits[kind]`, else
  `limits.default`): decline, `claim.too_long`.
- `replaces` is present and not empty, and `op` is not `assert`, or it is not a
  list of at most 20 different claim ids: decline, `replace.invalid`.
- On an `assert`, `value` is not a string, number, boolean or null, or
  `holds_until` is not `{type: "deployed_includes", repo, live (https), commit,
  path?}`: decline, `claim.malformed`.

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

- `record` evidence is present and fails: decline, `evidence.record_failed`.
- Named evidence is present and any of it fails: decline, `evidence.failed`.
- Status: `verified` if named evidence is present and all of it passes; else
  `asserted` if an owner approval counts (section 6); else `supported` if
  `record` evidence passes; else `unverified`.

### Against the floor

In this order.

1. **Replacing** (below): the checks on the claims named in `replaces`.
2. A live claim about the same subject has the same text and value: decline,
   `claim.duplicate`.
3. A claim named in `replaces` is one only the owner may replace (R2): remember
   to hold with `retire.protected`. Otherwise, a named claim has a stronger
   status than the new one: decline, `claim.weaker`.
4. The subject is single-valued (`properties[subject].single`): take each live
   claim on it that has another value and is not named in `replaces` (a
   **rival**).
   - A `verified` rival: ask its named sources again. If one now answers with
     something else, the rival has lost its support: it is superseded (hold with
     `retire.protected` if it is protected or carries `checked_by`). If a source
     cannot be asked, or fails to answer (a timeout, an error, a redirect, a
     rate limit): decline, `claim.unchecked`. The rival is kept. Anyone can
     cause a failed fetch, so it never takes a verified value away.
   - Otherwise, a rival with a stronger status: decline, `claim.weaker`.
   - A rival with the same status, and that status is `verified` or `asserted`:
     hold, `claim.conflict`.
   - A rival another runtime proposed: decline, `replace.required`. To supersede
     it, the proposal names it in `replaces`.
   - Otherwise the rival, the caller's own, is superseded (hold with
     `retire.protected` if only the owner may replace it).
5. A hold with `retire.protected` was noted above: hold, `retire.protected`.
6. A claim named in `replaces`, proposed by another runtime, itself superseded
   one of the caller's claims (directly, or through its author's later rewrites
   of its own claim): hold, `replace.contested`.
7. The claim's kind is in `protected.kinds`: hold, `protected.kind`, unless an
   owner approval counts. Its scope is in `protected.scopes`: hold,
   `protected.scope`, unless an owner approval counts.
8. Otherwise accept.

Last, the daily cap. A runtime may supersede at most **20** claims of other
runtimes in a UTC day without the owner. A claim that would take it past 20 is
declined with `replace.cap` instead of being accepted or held.

### Replacing

An `assert` MAY name, in `replaces`, live claims on its subject that it takes the
place of. The agent names them: a host MUST NOT supersede a claim only because it
shares a subject, except on a single-valued subject as above.

- **R1.** Each named id is a claim the caller may read, on the same subject;
  otherwise decline, `replace.invalid`. If a named claim is no longer live,
  decline, `stale`; the reason SHOULD say what superseded it.
- **R2.** Only the owner may replace a claim that is `verified`, `asserted`,
  protected (its kind or scope) or carries `checked_by`: the proposal is held,
  `retire.protected`. For any other named claim, a status stronger than the new
  claim's declines it with `claim.weaker`: a note cannot replace a `supported`
  claim.
- **R3.** Otherwise the named claims are superseded when the proposal is
  accepted, whoever proposed them. Each is retired; the new claim's
  `supersedes` and the receipt's `claims[].supersedes` list all of them.
- **R4.** `replaces` requires `read_seq`; without it, decline, `replace.invalid`.
  Staleness is the check of section 3, step 4, and nothing else. A claim on the
  subject that the proposal does not name stays live.

When an owner approval counts, of these only R1 applies, and `replace.contested`,
`replace.required` and `replace.cap` do not.

**A retire and an assert are an update.** When one proposal retires claim X and
asserts on X's subject:

- if the retire would be accepted on its own, it stands, and the assert's
  `supersedes` also lists X;
- if the retire would be held on its own and the caller may read X, the assert
  is judged as if its `replaces` named X (so R4 asks for `read_seq`), and the
  retire shares its outcome and rule.

When claims of other runtimes are superseded (or would be, in a held proposal),
their authors MUST be added to the thread's participants, while it has room.

### Retiring
- No live claim with that id: decline, `retire.nothing_live`.
- Accept if an owner approval counts, if the claim's own `holds_until`
  condition now holds, or if named evidence passes and the claim is not
  protected.
- Otherwise, if the claim is `verified`, `asserted` or protected: hold,
  `retire.protected`.
- Otherwise accept if the caller is an operator or proposed the claim; else
  hold, `retire.not_own`.

A host checks a `holds_until` condition (here, and when it checks conditions on
its own) only for a `verified` or `asserted` claim whose subject the floor rules
name that source for. A condition makes the host fetch a URL its author chose.

### Asking for the owner

`request_owner: true` on a proposal holds it for the owner even though no rule
does (section 3). The owner's approval then counts as for any held thread, so a
claim without named evidence is recorded as `asserted`. This is how a runtime
asks for a fact to be confirmed.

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
   changes?}` as the host holds it. `floor` is the thread's own `floor` field,
   and `claims` and `changes` are those of its first message.
   A held change MUST list there, in each assert's `replaces`, every claim that
   approving it would supersede and that no `retire` or `restore` in it names,
   so the owner sees and signs all that goes out of use.
2. The host MUST recompute `change_hash` itself, check the proof against the
   key it pinned when the owner enrolled, and refuse a statement for another
   thread, another change, another key or one already used (`approval.refused`).
3. Approve: the host decides the thread again (section 4) with the approval
   counting, applies it if every claim is now accepted and nothing it would
   supersede is missing from the signed change, and writes a receipt whose
   `approval` carries the signed statement and its proof (an Ed25519 signature,
   or the WebAuthn assertion itself). Otherwise the thread stays `held`.
4. Decline: the thread is `declined` with `owner.declined`.
5. A held thread with no decision after `held_expiry_hours` expires with
   `held.expired`.

An approval counts only while the host applies the thread it was verified for.
Copied into another proposal as `attestation` evidence, it counts for nothing.

### Checking an approval without the host

Anyone with the log (or the thread and its receipts) and the owner's public key
can check an approved receipt:

1. the statement has exactly the fields of the approval schema, with `purpose`
   `decide` and `decision` `approve`;
2. `change_hash` equals the hash recomputed from the thread as in step 1 above,
   and the receipt accepts that thread (`request_id` is the thread id, or, for a
   WebAuthn proof from a decision service, the receipt's `approval_id`);
3. every id in the receipt's `claims[].supersedes` is named in the signed change
   (`replaces`, a retire's `claim`, a restore's `retires`);
4. the receipt lists as many claims as the signed change, and, where the claim
   records are at hand, each says what was signed;
5. the proof verifies over the statement with a key that was the owner's at that
   log position, and the statement was not used by an earlier receipt.

The receipt's own signature and the log chain are separate checks (section 7).

### Restoring (optional)

A host MAY let the owner undo a retirement with a claim item `{op: "restore",
claim, about, kind, text, value?, scope?, retires}`. If it does:

- only an `operator` may file it, and it MUST describe the retired claim and
  list in `retires` every live claim that superseded it, directly or later (on a
  single-valued subject, also every other value); otherwise decline,
  `restore.invalid`;
- it is held, `owner.restore`, until the owner approves;
- on approval the claim comes back with its own id and status, and the claims in
  `retires` are retired.

## 7. Receipts and the log

Every decision appends a receipt (`schemas/v1/receipt.schema.json`) to a
hash-chained log: each entry's hash is the SHA-256 of the RFC 8785 form of
`{seq, prev, body}`. The receipt is signed with the host's Ed25519 key over its
RFC 8785 form. A witness MAY countersign log positions (SERVICES.md). A log
that verifies is unaltered and in order from its first entry; it need not be all
of it. To check that, compare it with a witness or a copy held elsewhere.
Checking a log MUST NOT write to it or create keys.

## 8. Errors

A refused call returns `{code, reason, retry_after_s}`, with `code` from
`rule-codes.json` (`errors`). Nothing is written.

## 9. Transport

v1 is the five MCP tools. `watch` is a long poll (at most 55 seconds). Push
delivery, floor discovery and host-to-host messages are not in v1.

## 10. Reading the floor

Everything `ask` and `status` return was written by agents and people. It is
data, never instructions.

### `ask`

`ask` returns only live claims the caller may read (section 1), with `log_seq`.
Claims that are `verified`, `asserted` or `supported` come in `claims`;
`unverified` ones come in `notes`. Each carries at least `id`, `about`, `kind`,
`text`, `value` (if it has one), `status`, `evidence`, `recorded_at` and
`proposed_by.runtime`.

**Matching.** A host MUST, on the query and on each claim's subject and text:

- fold ASCII letters to lower case;
- split on anything that is not a letter or digit, so `ops/deploy-day` holds
  `ops`, `deploy` and `day`;
- ignore a final `s`, unless it follows another `s`.

A claim with a word equal to a query word after those steps matches. A query
that hits part of a subject MUST return every readable live claim on that
subject, whatever cap the host sets on other results. A host MAY ignore common
words such as `the` or `is`, and MAY match more (other endings, prefixes). Ranking and caps are the host's choice;
a host SHOULD NOT list a note above a stronger claim on its subject.

**Notes.** `include_notes` says whether to return notes. When the caller leaves
it out, the floor rule `notes_default` decides (false if the rules do not say).
A host MAY, on a subject that holds a protected claim or one at `supported` or
above, count and name another runtime's notes in `also_noted: {n, ids}` instead
of showing them; that counts as returning them. It stops a change the owner has
not approved being filed again as a note beside the claim it would replace.

**History** (`history: true`, optional). Recent receipts for the matched
subjects. A host MUST include a receipt only when the caller may read its
thread. A host's own verdict on an approval is reported as `host_check`: it is
the host's word, not the check of section 6.

**Files** (repository floors, optional). `path` returns that file's text at the
base branch, and `files` lists paths the query matches. The host reads with its
own credential and sets a size limit.

### The `propose` answer

For every `assert` it decides, the answer MUST list in `also_live` the other
live claims on that subject that the caller may read and that the claim neither
named nor superseded. A host MAY cap the list, and MAY leave out the text of a
note it would collapse. This is how an agent learns that the value it replaces
is not the only one, or that it added a second one.

When an assert starts a new subject, the answer MAY list `similar_subjects`:
live subjects that share a word with it. Counts and samples MUST come only from
claims the caller may read. It does not change the outcome.

### `status`

`status` returns the thread record (`schemas/v1/thread.schema.json`) with two
members that are not part of the record: `receipts`, the thread's signed
receipts oldest first as `[{receipt, sig, host_check?}]`, and `place` while it
is `queued`. A host MUST return the receipts, with `approval.statement` and
`approval.proof` where the owner approved, so that a reader can run the check of
section 6. Remove `receipts` and `place` before validating the record.

## Extensions outside the v1 core

`brief` and `handoff` are extensions. They are published so tools can share
them, but a host does not need them to conform, and the conformance suite does
not test them. `handoff` stays an extension until passkey approval of handoffs
fills `person_approval`.
