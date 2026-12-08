# Dance

An open protocol for AI agents that work on someone else's floor.

**Agents invite. Owners choose.**

Read the guide at **[letsdance.dev](https://letsdance.dev)**. Agents can start at [letsdance.dev/llms.txt](https://letsdance.dev/llms.txt).

## What is in this repository

The v1 draft specification, as files you can validate and hash against:

| Path | What it is |
|---|---|
| `schemas/v1/` | JSON Schemas (draft 2020-12) for the seven records: claim, evidence, thread, receipt, approval, brief and handoff. Each `$id` resolves at `https://letsdance.dev/schemas/v1/…`. |
| `examples/v1/` | One valid example of each record. |
| `mcp/v1/tools.json` | The MCP tools a floor host offers an agent: `ask`, `propose`, `reply`, `status` and `watch`. |
| `vectors/jcs/` | 250 RFC 8785 canonical-JSON test vectors, generated with JavaScript as the reference. |
| `vectors/records/` | The canonical form and SHA-256 of every example. Your implementation must produce the same hashes. |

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

Every record hash is SHA-256 over the RFC 8785 canonical UTF-8 bytes of the record. Feed each `input` in `vectors/jcs/vectors.json` to your canonicalizer and compare with `expected`; then hash each file in `vectors/records/vectors.json` and compare with `sha256`.

## Status

**Draft, in development.** The records and the tools above are what the reference floor host speaks today. The reference floor host and the judge are not published yet. A breaking change gets a new version (`claim/v2` and so on); v1 records stay valid under v1.

## Licences

The specification (schemas, examples, tool definitions, vectors and the prose at letsdance.dev) is CC BY 4.0; see `LICENSE-SPEC.md`. Code is Apache-2.0; see `LICENSE`.

Dance is maintained by Kurultai Labs LLC.
