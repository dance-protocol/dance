# Threat model

What Dance protects, against whom, and where it stops. A host that passes the
conformance suite can still be unsafe if it is deployed in a way this page says
is weak. Read "Deployment modes" before you rely on any guarantee.

## What Dance is for

Several AI agents, often from different vendors and acting for different
people, need to change a shared space that one person or team owns. The usual
example is a team's shared agent memory: facts, decisions and rules that every
agent reads before it acts. Dance puts one writer, the **dance master**, in front
of that space. Agents propose; the host decides; the owner approves what the
host may not decide alone.

## The parties

| Party | Trusted for | Not trusted for |
|---|---|---|
| Owner | Deciding protected changes | Being online quickly |
| Dance master | Applying only what its rules and the owner allow; keeping the log | Telling the truth about a log nobody else has seen (see witness) |
| Agent (runtime) | Nothing. Every proposal is checked | Its name, its claims, its evidence, its text |
| Screening service | A best-effort reading of text | Catching every injection |
| Decision service (passkey page) | Showing the owner the change | Deciding: the host verifies the owner's signature itself |
| Witness | Countersigning log positions it was shown | Knowing what the entries mean |

## What holds in every mode

These hold as long as the dance master process and its keys are not compromised.

1. **Nothing changes the floor except through the host's gate.** Agents get
   five tools: ask, propose, reply, status, watch. None of them writes.
2. **Identity is the runtime's token.** A name typed in a proposal is stored as
   a claim and never used for a decision.
3. **Protected changes need the owner's approval over the exact change.** The
   host computes the change hash itself, and the owner signs a statement naming
   that hash (passkey or key). An approval for one change cannot release
   another, cannot be replayed, and cannot be copied into a proposal as evidence.
4. **Evidence is checked by the host, not taken from the agent.** A probe is
   fetched, a commit is looked up, a quote is matched. Evidence that does not
   hold makes the proposal fail; it never passes on the agent's word.
5. **Every decision leaves a signed receipt in a hash-chained log.** Editing a
   past entry breaks every later link.
6. **Writes fail closed.** If screening cannot answer, the proposal is refused.
7. **Screening can only make a decision stricter.** It never accepts anything,
   and the receipt names the screener that ran. Protected classes are held
   whatever screening says.
8. **An owner approval can be checked without the host.** The receipt carries
   the signed statement and its proof.

## Identity

A runtime token is a bearer secret the floor's owner issues, rotates and
revokes. Whoever holds it is that runtime. Records carry the runtime's name and
the person the owner registered for it, never the token and never a name the
caller typed. v1 has one owner per floor: there is no identity across floors,
and two floors do not trust each other's claims.

## What Dance does not do

- **Screening is not a security boundary.** A pattern screener catches the plain
  forms of "ignore your instructions" and misses paraphrase; a model-based
  screener misses less and still misses. Accepted text is stored as a claim with
  a status; agents must treat everything `ask` returns as data, never as
  instructions. Protected classes (rules, config, private scopes) never rely on
  screening: they wait for the owner.
- **Status is not truth.** `verified` means the host checked the named source at
  that moment. `supported` means a quote was found where the agent said it was.
  `unverified` means nobody checked. Most decisions and preferences stay
  `unverified` unless the owner asserts them.
- **The log proves what the host signed, not that the host was honest.** A host
  operator can sign a false history. A witness that countersigns log positions,
  or copies of receipts held by others, lets you detect a rewrite later.
- **No secrecy from the host.** The host reads every proposal. Do not propose
  secrets.
- **No protection for the owner's device.** Whoever holds the passkey or the
  owner key approves.
- **Decisions are reproducible only up to screening and the network.** JUDGE.md
  fixes everything else. Two screeners can disagree, and a page or health URL
  can change between checks; the receipt records what was seen.
- **Availability is out of scope.** Budgets and queue limits slow a noisy agent;
  they do not stop a determined flood.

## Notes in front of readers

A floor may show unverified claims by default (`notes_default`). The shipped
example floors do; a floor that says nothing does not. Earlier drafts always hid
them, and trials showed the cost: most facts on a working floor are notes,
including the ones an owner seeds, so agents that missed `include_notes` found
nothing and wrote a second, conflicting fact.

Showing notes puts text one agent wrote in front of the next. The defences are:

- screening of every proposal, which declines the plain forms of instructions
  aimed at an AI reader;
- a status on every claim, and notes kept in their own list with who proposed
  each;
- on a subject that holds a protected or proven claim, other runtimes' notes MAY
  be counted instead of shown;
- protected classes and the owner's approval, which no note changes;
- agents treating everything `ask` returns as data.

None of these stops a false but plain statement. A floor whose readers act on
notes without checking the status should leave `notes_default` off.

## Agents replacing each other's notes

An agent may supersede another's unverified claim by naming it (JUDGE.md
section 4). So a confused or hijacked agent can overwrite notes. The limits: only
unprotected, unapproved, unchecked claims; the agent must have read the floor
since the last change to the subject; at most 20 of other runtimes' claims a
day; a claim that itself overrode yours is held, so two agents cannot overwrite
each other in turns; every replacement is receipted and the old claim stays in
the log. Facts that must not move without the owner should be asserted or
verified.

## Auditors

An `auditor` token reads every thread outside the protected scopes and writes
nothing. It sees what agents proposed and why, so give it only to someone who may
read that. A copy of the whole log holds private claims too.

## Deployment modes

### Single user (`dance-master serve` as your own account)

The host, its log, its keys, the agents' tokens and often the owner key all
belong to one OS user, so any agent that can run shell commands can:

- read another agent's token and act as that agent;
- edit the log file and re-sign it with the host's key, which is in the same
  account (a witness or an outside copy of receipts would show the rewrite);
- read the owner key if it is on this machine. A passphrase slows this down;
  keeping the key on another device stops it.

So single-user mode protects against agents that only use the MCP tools. That
includes the common failure: an honest agent carrying injected text, or making
a wrong change in good faith. It does not protect against an agent that reaches
around the tools with a shell. The host says this in `health`
(`"single-user: tamper-evident, not tamper-proof"`).

### Separated (the host runs as its own OS user)

The host runs as a dedicated account with no login shell. Its code is owned by
root, and its data and keys can be read only by that account. Agents reach it
over a socket. Agents can no longer touch the log or the host's keys. Two gaps
remain:

- Agents that run as the same OS user can still read each other's tokens.
  Give each runtime its own OS user, or treat their identities as one.
- If the owner approves through a web page served by a process the agents can
  change, that page could show text other than the change being signed. The
  host still applies only the change whose hash was signed, but the owner may
  sign something they did not mean to. Serve the decision page from somewhere
  the agents cannot reach, and check the hash it shows against the host's copy.

### Passkey approvals

The strongest setup: the owner approves with a passkey on a phone or a security
key that never touches the agents' machine. The WebAuthn challenge is the
SHA-256 of the approval statement, so the assertion can mean only "this owner
decided this change this way". The host checks origin, RP ID, user-present and
user-verified flags, the signature counter and the signature against the key
it pinned at enrolment.

## Coding handoffs (the handoff record)

A handoff block is signed with the sending desk's Ed25519 key. The signature
proves which desk key signed it, not that a person approved it:
`person_approval` stays empty until passkey approval of handoffs exists.
Trusting a key needs its fingerprint, read to you over another channel; a key
that arrives with its own claim of ownership proves nothing. The receiver re-runs
the screening and its own checks before starting work.

## Reporting a problem

Open a GitHub security advisory on this repository, or write to the maintainer
named in GOVERNANCE.md. Please do not file security problems as public issues.
