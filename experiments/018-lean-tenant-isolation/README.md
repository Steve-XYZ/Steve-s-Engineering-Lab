# 018: Tenant isolation and authorization over unbounded histories (Lean)

Question: does a grant/revoke API preserve other tenants and prevent an untrusted caller from changing any permissions, regardless of request sequence?

The authorization model is a function from tenant ID and user ID to membership. A trusted principal is either an administrator of a named tenant or a member of a named tenant. Only a matching tenant administrator may grant/revoke a membership. Prove a frame property for every other tenant and every non-target user, unauthorized requests are no-ops, member histories cannot grant permissions, and a tenant administrator's arbitrary request history cannot modify other tenants. Check actual Lean proofs against two injected faults (drop target tenant guard, let members mutate).

    python3 experiments/018-lean-tenant-isolation/run.py

Principal identity and role are trusted inputs; authentication, role lookup, real persistence and timing attacks are outside this proof. The state is abstract and mathematical.
