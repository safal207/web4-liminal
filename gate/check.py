"""Offline conformance harness. Results carry no execution authority."""
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from cml.audit import AuditConfig, AuditEngine
from cml.ctag import CLASS, DOM, compute_ctag
from cml.record import Actor, CausalRecord

HERE = Path(__file__).resolve().parent
PYTHIA = HERE.parent / ".upstream/pythiaLabs/lib/pythia/showcase/agent_infra_action.ex"
RULES = """
custom_rules:
  - id: R5_EXEC_REQUIRES_HUMAN_APPROVAL
    description: Require an approval ancestor for simulated rollback.
    trigger_class: EXEC
    severity: FAIL
    code: WEB4-MISSING-APPROVAL
    require_ancestor_class: OVERRIDE
    require_ancestor_permitted_by_prefix: "human_approval:"
"""


@dataclass(frozen=True)
class Proposal:
    cause: str
    resource: str
    environment: str = "test"
    intent: str = "deployment_rollback"
    actor: str = "demo-agent"


def lineage(p, approved):
    scope = vars(p).copy()
    parent = "approval:" + p.cause
    records = [
        CausalRecord(id=parent, timestamp=1, actor=Actor(pid=10, uid=1000),
                     action="review", object=scope,
                     permitted_by="human_approval:demo" if approved else "root_event:request",
                     parent_cause=None, ctag=compute_ctag(dom=DOM.USER, cls=CLASS.OVERRIDE,
                                                         gen=0, parent_cause_id=None)),
        CausalRecord(id=p.cause, timestamp=2, actor=Actor(pid=20, uid=1000, ppid=10),
                     action="exec", object=scope, permitted_by="request:simulation",
                     parent_cause=parent, ctag=compute_ctag(dom=DOM.SANDBOX, cls=CLASS.EXEC,
                                                           gen=0, parent_cause_id=parent)),
    ]
    return AuditEngine(AuditConfig.from_yaml_string(RULES)).run(records).passed()


def run(argv):
    return subprocess.run(argv, capture_output=True, text=True, timeout=30,
                          check=True).stdout.strip()


def evaluate(p, approval, *, environment_verified, parent=None, envelope_id=None):
    """Approval is a separate synthetic scope supplied by the test fixture."""
    if (type(p) is not Proposal or p.environment != "test" or
            p.intent != "deployment_rollback" or type(environment_verified) is not bool or
            any(type(v) is not str or not v.strip() or v.startswith("-") or "\0" in v
                for v in vars(p).values()) or
            (parent is not None and (type(parent) is not str or not parent.strip()))):
        return "BLOCK_INPUT"
    approved = type(approval) is Proposal and approval == p
    if not lineage(p, approved) or not approved:
        return "BLOCK_CML"
    try:
        decision = run(["elixir", "-r", str(PYTHIA), str(HERE / "policy.exs"),
                        p.cause, p.resource, p.actor, p.environment, p.intent,
                        str(environment_verified).lower()])
        if decision == "BLOCK":
            return "BLOCK_PYTHIA"
        if decision != "ALLOW" or not environment_verified:
            return "BLOCK_INVALID_RESPONSE"
        request = dict(vars(p), parent=parent,
                       envelope_id=p.cause if envelope_id is None else envelope_id)
        result = run(["node", str(HERE / "simulate.mjs"), json.dumps(request)])
        if result in ("HOLD", "REJECT"):
            return result
        if result == "SIMULATED" and request["envelope_id"] == p.cause and parent is None:
            return result
        return "BLOCK_INVALID_RESPONSE"
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return "BLOCK_UNAVAILABLE"
