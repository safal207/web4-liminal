# WEB4-004 · Offline admission checks

This harness simulates one deployment rollback in a test environment.
It cannot perform a rollback. A successful result is SIMULATED and carries
no authority to operate a service.

1. Supply a Proposal and a separate synthetic approval with the same cause,
   resource, actor, environment and intent. CML audits an EXEC record under
   an OVERRIDE ancestor with a human approval marker. Missing or unrelated
   approval returns BLOCK_CML.
2. The PythiaLabs AgentInfraAction showcase checks that scope using a fixed
   clock and synthetic safety context. Only an explicit accepted decision
   advances. An unverified environment returns BLOCK_PYTHIA.
3. CaPU compares the envelope and record cause IDs and checks the parent.
   A mismatch returns REJECT. An absent parent dependency returns HOLD.
   A fresh in-memory executor captures the plan and verifies the parameters.
   No infrastructure client or credentials are used.

## Reproduce

From the repository root, check out the three revisions pinned in
.github/workflows/admission.yml at the paths specified there.
Use Python 3.12, Node 22 and Elixir 1.18 with OTP 27.

```sh
python -m pip install PyYAML==6.0.2
PYTHONPATH=.upstream/CML python -m unittest discover -s gate -v
```

The test fixture supplies approvals and safety facts. It does not authenticate
the approver, establish freshness or prove a dry run occurred. Each simulation
starts with empty CaPU storage. This harness is independent of the event reader
and storage PRs. Persistent replay and real authorization remain separate work.
