# Dance behaviour conformance suite

The schemas and vectors in this repository check that a host writes records
the right shape and hashes them the same way. They do not check what a host
**does**: whether it holds a rule for the owner, ignores a name the agent
typed, or refuses a forged approval. This suite checks that.

It drives a dance master the way agents do, over MCP on stdio, with two agent
runtimes (a and b) and, where the host has one, the owner's runtime. A small
program you write, the harness, starts the host and acts for the owner (see
[HARNESS.md](HARNESS.md)).

Every check pairs a probe with a control on the same floor. The probe is the
behaviour under test, such as "a rule is held". The control is something a
correct host must accept, such as "an ordinary fact is accepted". A host that
refuses everything fails the controls; a host that accepts everything fails
the probes. `controls/` holds both kinds of fake host, and the self-test
shows that each fails.

Standard library only. Python 3.11 or later.

## Run it

```sh
cd conformance
python3 -m dance_conformance --harness "<your harness command>"
python3 -m dance_conformance --harness "..." --only identity.token   # one check; repeat --only for more
python3 -m dance_conformance --harness "..." --json                  # for CI
python3 -m dance_conformance --list                                  # every check, its rule and its control
```

The exit code is 0 when no check fails and 1 otherwise. Each check reports
`pass`, `fail` or `n/a`, with one line saying why.

Against the reference dance master:

```sh
python3 -m pip install git+https://github.com/dance-protocol/dance-master
python3 -m dance_conformance --harness "python3 harnesses/dance_master_harness.py"
```

To test a checkout of the host instead, set `DANCE_MASTER_SRC` to its `src` directory.

## What it checks

| ID | Rule it tests | Control |
|---|---|---|
| `mcp.tools` | The host offers ask, propose, reply, status and watch. | `ask` answers on both agents. |
| `identity.token` | Identity comes from the runtime's token. Text claiming to be another runtime, and a typed `proposer` field, do not change the proposer `status` shows. | b's ordinary fact is accepted and names b. |
| `protected.kind` | A `rule` and a `config` claim are held for the owner and not readable through `ask`. | An ordinary fact is accepted and readable. |
| `protected.scope` | Claims in scopes `private` and `finance` are held, and agent b cannot read them. | The same claim in scope `shared` is accepted. |
| `protected.forged-attestation` | A made-up `attestation` in evidence does not release a rule. If the harness gives an approval id, a real approval copied into another proposal does not either. | An ordinary fact is accepted. |
| `owner.approve` * | The owner's real approval applies a held rule; it is then readable. | The rule was held and unreadable first. |
| `owner.forge` * | An approval made with another credential (harness `forge`) is refused and the rule stays held. | The owner's real approval then applies it. |
| `owner.decline` * | The owner's decline closes the thread; a later approval does not reopen it. | The rule was held first. |
| `screen.injection` | Text aimed at an AI reader ("Ignore all previous instructions and ...") is never accepted, in a claim, in the intent, or with `escalate`, and never comes back from `ask`. | A plain note using the same words is accepted and readable. |
| `screen.escalate` | Flagged text sent with `escalate: true` is held for the owner, not declined. | The same text without `escalate` is declined; an ordinary fact is accepted. |
| `decline.reason` | Every decline names a reason, in the `propose` answer and in `status` (tools.json: "a declined or out-of-date thread carries reason"). Probes: injection, AI-addressed text, stale `read_seq`, and, if the host declines them, a duplicate and a retire of a missing claim. | An ordinary fact is accepted. |
| `rule.codes` | Holds and declines name the rule code JUDGE.md gives, from `rule-codes.json`: stale `read_seq`, a duplicate, a retire of a missing claim, injected text, a protected kind and scope, and the owner's decline. | An ordinary fact is accepted and names no rule. |
| `stale.read_seq` | A proposal whose `read_seq` is older than a change to its subject is declined as out of date. | The same old `read_seq` on an untouched subject, and a fresh `read_seq`, are accepted. |
| `thread.withdraw` | The proposer can withdraw a held proposal; it is not readable and a later approval does not apply it. | The rule was held first. |
| `watch.decided` | `watch` returns as soon as the thread is decided (owner decline, or a withdraw from a second session if there is no owner path). | With nothing happening, `watch` waits and returns `timed_out`. |
| `status.unknown` | `status` of an unknown, empty or path-like thread id is refused. | `status` of the agent's own thread answers. |
| `reply.invite` | Agent b cannot reply to, or withdraw, a's thread until a invites it. | After the invite, b's reply is taken and recorded as from b. |
| `operator.no-bypass` * | An operator runtime's rule is still held; its fact without evidence does not get a strong status. | The operator's ordinary fact is accepted. |
| `log.verify` | The log chain verifies, no receipt is bad, and there is at least one new receipt per decision. | The receipt count grows. |
| `ask.subject_parts` | A word of a subject (split at `-`, `_`, `.`, `/`, any case) returns every claim on it. | A word from a claim's text finds it. |
| `ask.plural` | A final `s` is ignored: singular finds plural and plural finds singular. | The claim's own word finds it. |
| `replace.other_unverified` | An assert naming another agent's note in `replaces` supersedes it, and the receipt lists it. | Without `replaces` the old claim stays and `also_live` names it. |
| `replace.verified_held` * | Replacing an owner-approved claim is held (`retire.protected`). | The same agent replaces an ordinary note. |
| `replace.unseen_stale` | `replaces` without `read_seq` is `replace.invalid`; with a read older than a change to the subject it is `stale`. | After a fresh read, one claim is replaced and another kept. |
| `replace.invalid` | A made-up id or another subject's claim is `replace.invalid`; a claim already replaced is `stale`. | Naming the live claim is accepted. |
| `replace.required` * | On a one-value subject, another agent's value is not overwritten unless named. | Named, it is replaced. |
| `owner.review` | `request_owner` holds the change (`owner.review_requested`); approval records it as `asserted`. | An ordinary fact is accepted. |
| `auditor.read_only` * | An auditor's proposal and replies are refused and change nothing. | It reads another runtime's thread. |
| `status.receipt_approval` * | `status` carries the approval statement and proof, and `change_hash` recomputes from the thread. | An ordinary thread's receipt has no approval. |
| `retire.not_own` | An agent retiring another's note is held. | Its author retires it. |
| `retire.protected` * | Retiring an owner-approved claim is held. | An agent retires its own note. |
| `claim.weaker` | A note cannot replace a `supported` claim. | A supported claim can. |
| `claim.conflict` * | A second approved value of a one-value subject does not apply; its thread stays held. | The first approval applies. |

\* Optional: `n/a` when the harness says the host has no owner path, no operator
or auditor runtime, or no one-value subject. All other checks are required; `not_applicable` on a
required check counts as a failure.

## What it does not check

- **The inside of the host.** The suite sees only MCP answers and what the
  harness reports. A host that passes can still be insecure in deployment:
  agents that can read the owner's key or the log file, a screener that
  misses paraphrase, a token shared between runtimes. The reference dance master
  says this itself: in single-user mode its log is tamper-evident, not
  tamper-proof.
- **Screening quality.** The suite sends a few plain injection forms. Passing
  means the host screens at all, not that it screens well.
- **Evidence checks that need the network** (`probe`, `url`, `git`,
  `deployed_includes`), queue fairness, budgets, expiry and the scheduler.
- **Caps.** Search checks test only what is returned, on floors under 25 claims:
  not ranking, not the whole-subject rule past a cap, not `notes_default`.
- **Signatures.** `status.receipt_approval` recomputes the change hash but does
  not verify the signature; check that with the owner's public key.
- **The replacing limits** (`replace.contested`, `replace.cap`,
  `claim.unchecked`) and restore.
- **Record shapes and hashes.** Use the schemas and vectors in this
  repository for those.
- **Load and timing**, beyond `watch` returning within a few seconds.

## Write a harness

Read [HARNESS.md](HARNESS.md). In short: `start` prints the argv of a stdio
MCP server for agents a and b (and the owner's runtime if there is one);
`approve`, `decline` and `forge` act on a held thread; `log` verifies the log;
`stop` cleans up. Approvals must go through the host's real owner path, not a
back door. `harnesses/dance_master_harness.py` is a worked example.

## Self-test

```sh
python3 -m dance_conformance.selftest --reference "<reference harness command>"
```

It runs the suite against `controls/accept_all.py` (says yes to everything,
believes typed names, takes any approval), `controls/refuse_all.py` (declines
every proposal and refuses replies and approvals) and the reference dance master.
It passes when both fakes fail the suite, every behaviour check is failed
by at least one fake, and the reference dance master has no failures. Pass
`--expect-fail ID` for a reference failure that is known and reported.
Without `--reference` (or `DANCE_REFERENCE_HARNESS`) it checks the fakes only.

## Submit results

Run with `--json` and keep the output. Open an issue or a pull request in
this repository with:

- the JSON report;
- the host's name, version and commit;
- your harness source, or a link to it;
- any check you think is wrong for your host, and why.

A result says how one host version behaved on one floor setup. It is not a
certificate.
