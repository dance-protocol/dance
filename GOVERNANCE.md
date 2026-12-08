# Governance

## Who maintains Dance

Kurultai Labs LLC maintains the specification and the reference dance master.
Kurultai Labs also makes Parse (parsethis.ai), which sells a screener, a
passkey decision page and a witness that fill Dance's service interfaces. That
is a conflict of interest, so these rules hold:

- The specification never requires a Kurultai Labs product. Every service is an
  interface with a local implementation that needs no account (SERVICES.md).
- No vendor name appears in a schema, an enum or a required value.
- The conformance suite tests behaviour only, and anyone can run it.

We will move the specification to a neutral home once two independent
implementations pass the conformance suite. Until then, we ask for a second
maintainer from outside Kurultai Labs. If you want to be that person, open an
issue.

## How the specification changes

1. Open an issue that states the problem with an example.
2. Send a pull request with the spec text, the schema change, updated examples
   and vectors, and a conformance check where behaviour changes.
3. Breaking changes stay open for comment for 14 days before merging, and are
   listed in CHANGELOG.md.
4. While v1 is a draft, breaking changes are allowed and listed. Once v1 is
   final, a breaking change needs a new version (`claim/v2`), and v1 records
   stay valid under v1.

## Frozen names

The protocol's name, Dance, is close to the IETF DANCE working group (an
unrelated DNS identity effort). Pages say "the Dance protocol" and link
letsdance.dev to keep the two apart.

The current names are **floor**, **dance master**, **judge**, **owner**,
**proposal**, **thread**, **claim**, **evidence**, **receipt**, **approval**,
**witness**, and the tools **ask**, **propose**, **reply**, **status**, **watch**.
The plain meaning of each is in the README. v1 is still a draft, so a name may
change before v1 is final; any change is listed in the CHANGELOG with the old
and new name. The aim is to settle the names when v1 is final and keep them
from then on.

## Open questions for v2

- Push delivery (webhooks) instead of the `watch` long poll, and discovery of
  floors (a `/.well-known/` document).
- Floors that trust each other: checking a claim from one floor on another.
- Standing owner rules that release a class of change without a prompt each time.
- Carry the handoff signature in a DSSE envelope.
- A `lease` on part of a floor for long edits.
- Batch approval of several held changes with one passkey prompt.
- A standard bridge from A2A tasks to `task` proposals.
