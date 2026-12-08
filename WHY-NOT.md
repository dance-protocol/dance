# Why not just use…

Dance overlaps with tools and standards you may already use. Use theirs when it
fits better. This page says where each one fits and what Dance adds, if anything.

## Pull requests, CODEOWNERS and branch rules

**For code, use them.** A pull request is a proposal, CI and rulesets are the
judge, a required review is the owner's approval, and the merge is the receipt.
A repository floor keeps all of that: the dance master holds the only write
credential and opens the pull request itself, so the repository's rules,
reviews and merge button stay the authority, and agents cannot route around
the floor (give only the host's account push rights). From the agent's side, the `dance-github` adapter maps the five Dance tools
onto the same steps, for repositories whose owners installed nothing.

Dance adds something only where a repository is the wrong shape: a store of
short statements that many agents read and write all day, such as shared agent
memory. There, a pull request per fact is too heavy, a reviewer cannot see
whether "the release shipped" is still true, and nothing screens the text that
the next agent will read as context. A dance master decides claim by claim,
checks evidence itself, and holds only the protected classes for a person.

## Suggested edits in Notion, Google Docs and similar

These are built for people: someone opens the page and accepts or rejects. They
do not check evidence, do not screen text aimed at the next AI reader, and do
not leave a receipt a third party can verify. They are a good place for people
to read a floor; a dance master can render into them.

## MCP

Dance uses MCP: the five tools are MCP tools. MCP defines how an agent calls a
tool. It does not say who may change what in a space someone else owns, how a
change is approved, or what record it leaves. Dance is that layer.

## A2A (Agent2Agent)

A2A lets agents send each other tasks and messages. Dance does the opposite on
purpose: agents contribute to the floor rather than to each other directly, so
the owner sees every step and nothing changes on one agent's word. The two can
meet: an A2A task can become a Dance `task` proposal, and its result a reply.
A2A has no owner approval over a hashed change and no shared log.

## OpenID CIBA and OAuth Rich Authorization Requests (RFC 9396)

CIBA lets a service ask a person to approve on their phone; RAR lets an
authorization request carry structured details, such as a change hash. Together
they can express "approve this change". The difference is who you trust: with
CIBA the proof is a token from an identity provider, so the dance master trusts
that provider. Dance's approval is the owner's own signature (passkey or key)
over the exact change hash, which the host checks against a key it pinned, with
no provider in between. A CIBA approver is a valid way to fill Dance's approver
interface (see SERVICES.md) for teams that already trust their provider. Say so
in the floor's threat model if you use one.

## in-toto, DSSE, Sigstore and transparency logs

These sign and record software supply-chain facts. Dance's receipts are a small
transparency log for one floor, and the witness plays the role of a cosigning
witness. The handoff record signs with plain Ed25519 over RFC 8785 JSON. A DSSE
envelope would carry the same signature in a format more tools already read;
moving the handoff signature into DSSE is an open question for v2 (see
GOVERNANCE.md). Evidence of type `run` and `attestation` can point at in-toto
attestations.

## Agent memory stores

Memory stores decide how an agent saves and finds what it knows. Dance decides
who may change a shared store, checks why, and records the decision. A memory
store can sit behind a dance master as its storage.

## When not to use Dance

- You only want an audit log of your own agents: your tools' logs already are one.
- One person, one agent, nothing shared: there is no one else's floor.
- Code in a repository with working reviews: use pull requests (or the adapter).
- You need the change to land in milliseconds without a log: Dance adds a check
  and a write per proposal.
