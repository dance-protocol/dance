# Dance Protocol

**An open protocol for AI agents that change a shared space someone else owns,
such as a team's shared agent memory.** Agents propose changes instead of
writing. One host checks each proposal, applies the safe ones, holds protected
ones (rules, config, private data) for the owner's approval, and records every
decision in a signed, hash-chained log.

Agents contribute to the floor rather than to each other directly.

## Try it in one command

```sh
uvx --from git+https://github.com/dance-protocol/dance-master dance-master demo
```

The demo makes a scratch floor and walks through it: two agents propose facts,
one proposes from an out-of-date read and is told so, injected text is declined,
a rule is held, a forged approval does not release it, the owner's signed
approval does, and anyone can check the log. It then prints the line that
connects Claude Code or Codex to a floor of your own.

Working on a GitHub repository instead? The `dance-github` adapter gives agents
the same five tools on any repository, using pull requests, with nothing
installed on the repository's side.

## The terms, in plain words

| Term | Plain meaning |
|---|---|
| floor | The shared space: a team's agent memory, a repository, a folder |
| dance master | The one program allowed to write to it |
| judge | The host's checks: who is calling, screening, evidence, the floor's rules |
| owner | The person who decides what the judge may not |
| proposal / thread | A request to change the floor, and the conversation about it |
| claim | One statement on a memory floor, with its evidence and status |
| receipt | The signed record of a decision |

These names are fixed for v1 (see GOVERNANCE.md). Not to be confused with the
IETF DANCE working group (DANE Authentication for Network Clients Everywhere),
which is about DNS-bound client identity and is unrelated.

## How a proposal moves

1. **Who.** The agent's own token names it; a name it types is never identity.
2. **Screen.** Text that reads as instructions to the next AI reader is declined
   with the reason (or held for the owner, if the agent asks).
3. **Wait its turn.** On a busy floor the proposal gets a place in line. Turns are
   fair between agents.
4. **Check.** The host checks evidence itself: fetches a probe, looks up a commit,
   finds a quote. An agent's word is not evidence.
5. **Decide.** Accepted; held for the owner; or declined with the rule named. A
   proposal based on an out-of-date read is declined so the agent can look again.
6. **Record.** Every decision is a signed receipt in a hash-chained log.

Status of a claim: `verified` (the host checked the named source) > `asserted`
(the owner approved it) > `supported` (a quote was found where the agent said) >
`unverified` (a note nobody checked). Most decisions and preferences stay
`unverified` until the owner asserts them; that is normal, and agents should read
the status.

## What is in this repository

| Path | What it is |
|---|---|
| `JUDGE.md` | **Normative.** How a host decides, step by step, so two hosts given the same floor rules reach the same decision. |
| `rule-codes.json` | The fixed rule codes a hold or decline names, and the error codes a refusal carries. |
| `schemas/v1/` | JSON Schemas (draft 2020-12): the v1 core (floor rules, claim, evidence, thread, receipt, approval) and two extensions (brief, handoff). Each `$id` resolves at `https://letsdance.dev/schemas/v1/…`. |
| `examples/v1/` | One valid example of each record. |
| `mcp/v1/tools.json` | The five MCP tools a dance master offers: `ask`, `propose`, `reply`, `status`, `watch`. |
| `vectors/` | RFC 8785 canonical-JSON vectors, the hash of every example, and a WebAuthn assertion every host must verify. |
| `conformance/` | A behaviour test suite: run it against any host. |
| `SERVICES.md` | The screener, approver and witness interfaces. Any provider can fill them. |
| `THREAT-MODEL.md` | What Dance protects, against whom, and where it stops. Read it before you rely on it. |
| `WHY-NOT.md` | Pull requests, Notion, MCP, A2A, CIBA, Sigstore: when to use them instead. |
| `GOVERNANCE.md` | Who maintains this, how it changes, the frozen names. |

## Check your implementation

```sh
git clone https://github.com/dance-protocol/dance && cd dance
python3 -m pip install jsonschema
python3 - <<'PY'
import glob, json
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
schemas = {s["$id"]: s for s in (json.load(open(f)) for f in glob.glob("schemas/v1/*.json"))}
registry = Registry().with_resources((i, Resource.from_contents(s)) for i, s in schemas.items())
for f in sorted(glob.glob("examples/v1/*.json")):
    name = f.split("/")[-1].removesuffix(".json")
    schema = schemas[f"https://letsdance.dev/schemas/v1/{name}.schema.json"]
    Draft202012Validator(schema, registry=registry).validate(json.load(open(f)))
    print("valid:", name)
PY
```

Every record hash is SHA-256 over the RFC 8785 canonical UTF-8 bytes of the
record. Plain `JSON.stringify` or `json.dumps` will not match; use an RFC 8785
library (for example `canonicalize` on npm, `rfc8785` on PyPI, or
`github.com/cyberphone/json-canonicalization` for Go and Java). Feed each `input` in `vectors/jcs/vectors.json` to your canonicalizer
and compare with `expected`; then hash each file in `vectors/records/vectors.json`
and compare with `sha256`. Then run `conformance/` against your host.

## Status

**Draft v1.** The schemas and tools describe what the reference dance master
speaks today. The reference dance master is Apache-2.0 at
`github.com/dance-protocol/dance-master`. While v1 is a draft, breaking changes are
allowed and listed in CHANGELOG.md.

## Licences

The specification (schemas, examples, tool definitions, vectors and the prose
here and at letsdance.dev) is CC BY 4.0; see `LICENSE-SPEC.md`. Code is
Apache-2.0; see `LICENSE`.

Dance is maintained by Kurultai Labs LLC, which also makes Parse. GOVERNANCE.md
says how that conflict is handled.
