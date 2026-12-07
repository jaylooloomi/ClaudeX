"""Argument schemas for the agent-facing actions (propose, feedback, search, get) and their validation.

Decision F (2026-12-08) removed the MCP server; these are the same shapes its tools took, now checked by the CLI for
the agent-cli channel (neuron_hands/cli.py), by the inbox (neuron_hands/inbox.py) and by the distiller (neuron_hands/distill.py).
The full MCP server is kept in branch archive/mcp-server-before-skill-only-2026-12-08.
"""

TEXT = {"type": "string"}
# Design 2.2: domains holds 1-5 names or is left out; the general masked answer would not say which.
DOMAINS = "Invalid domains: list 1-5 domain names, or leave domains out."


def schema(properties, required):
    return {"type": "object", "properties": properties, "required": required,
            "additionalProperties": False}


LABELS = {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 8}
# Condition 5: the search's own work context; project is the current project's name.
SEARCH_CONTEXT = schema({k: LABELS for k in ("stack", "language", "os", "project_kind", "task_kind", "project")}, [])
ENTRY_SCHEMA = {
    "type": "object",
    "properties": {k: TEXT for k in (
        "id", "topic", "type", "scope", "title", "body", "source_ref", "why", "applies",
        "excludes", "evidence", "source_kind", "source_version", "license", "source_url", "supersedes",
        "background", "purpose",
    )},
    "required": ["id", "topic", "type", "scope", "title", "body", "source_ref", "why",
                 "applies", "excludes", "evidence"],
}
ENTRY_SCHEMA["properties"].update({
    "status": {"type": "string", "enum": ["active", "disabled", "superseded"]},
    # Condition 1 (2026-12-07): required for a new ID by the pool, kept by a revision that leaves it out.
    "basis": {"type": "string", "enum": ["observed", "owner-decision", "inference", "hypothesis", "external-method"]},
    "tags": {"type": "array", "items": TEXT}, "links": {"type": "array", "items": TEXT},
    "domains": {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 5},
    # Decision B: background and purpose stay out of required so revisions of older entries still pass;
    # pool refuses a new ID without them.
    "derived_from": {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 32},
    # Condition 3 (2026-12-07): project-context and progress point at the project's own documents.
    "refs": {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 8},
    # Condition 5 (2026-12-07): the work context the entry holds for; a search in another context leaves it out.
    "context": schema({k: LABELS for k in ("stack", "language", "os", "project_kind", "task_kind")}, []),
    "method": schema({k: TEXT for k in (
        "goal", "prerequisites", "inputs", "steps", "decisions", "details", "human", "outputs",
        "acceptance", "exceptions")}, []),
    "code_ref": schema({k: TEXT for k in ("repo", "path", "revision", "symbol")},
                       ["repo", "path", "revision"]),
})
ENTRY_SCHEMA["additionalProperties"] = False
SEARCH = schema({
    "query": TEXT, "limit": {"type": "integer", "minimum": 1, "maximum": 10},
    "task": TEXT, "since": TEXT, "until": TEXT, "domains": ENTRY_SCHEMA["properties"]["domains"],
    # Owner condition 1: confirmed returns the owner's rules and proven entries only, never a candidate.
    "min_trust": {"type": "string", "enum": ["provisional", "confirmed", "verified"]},
    "context": SEARCH_CONTEXT,
}, ["query"])
GET = schema({"id": TEXT, "task": TEXT, "context": SEARCH_CONTEXT}, ["id"])
# An agent's proposal: no reviews field (that is the owner's); the same shape the MCP propose tool took.
PROPOSE = schema({"event_id": TEXT, "entry": ENTRY_SCHEMA, "base": TEXT, "ambiguous": {"type": "boolean"},
                  "intent": {"type": "string", "enum": ["candidate", "once", "long-term"]}},
                 ["event_id", "entry"])
# 2026-12-07: agents record how an entry worked out. Feedback never approves or confirms, and an agent's record never
# moves the level (it only marks disputed); docs/pool.md#trust.
FEEDBACK = schema({"event_id": TEXT, "id": TEXT, "version": TEXT, "context": TEXT,
                   "outcome": {"type": "string", "enum": ["pass", "error", "unknown", "inapplicable"]},
                   "why": TEXT, "evidence": TEXT, "attributable": {"type": "boolean"}},
                  ["event_id", "id", "version", "context", "outcome", "why"])
# The agent-cli actions whose arguments are checked against these shapes before the pool sees them (cli.py).
ACTIONS = {"search": SEARCH, "get": GET, "propose": PROPOSE, "feedback": FEEDBACK}


class InputError(ValueError):
    """A refusal whose message names no stored content, so the client may see it."""


def validate_args(arguments, spec):
    if not isinstance(arguments, dict) or set(spec["required"]) - arguments.keys():
        raise ValueError("missing required tool arguments")
    if spec.get("additionalProperties") is False and arguments.keys() - spec["properties"].keys():
        raise ValueError("unknown tool argument")
    for key, value in arguments.items():
        prop = spec["properties"].get(key)
        if not prop:
            continue
        kind = prop["type"]
        if kind == "object":
            validate_args(value, prop)
        if kind == "array" and (not isinstance(value, list) or not all(isinstance(x, str) for x in value)):
            raise ValueError(f"invalid {key}")
        if kind == "array" and not prop.get("minItems", 0) <= len(value) <= prop.get("maxItems", len(value)):
            raise InputError(DOMAINS if key == "domains" else f"invalid {key}")
        if kind == "boolean" and type(value) is not bool:
            raise ValueError(f"invalid {key}")
        if kind == "integer" and (type(value) is not int or not prop["minimum"] <= value <= prop["maximum"]):
            raise ValueError(f"invalid {key}")
        if kind == "string" and not isinstance(value, str):
            raise ValueError(f"invalid {key}")
        if "enum" in prop and value not in prop["enum"]:
            raise ValueError(f"invalid {key}")
