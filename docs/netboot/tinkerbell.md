# Tinkerbell Consideration

## Status

**Not adopted.** Viceroy uses a simpler dnsmasq + iPXE + cloud-init
approach for bare-metal provisioning.

## What is Tinkerbell?

[Tinkerbell](https://tinkerbell.org/) is an open-source bare-metal
provisioning engine by Equinix Metal. It provides workflow-based
provisioning with a boots service, a template engine, and a state machine.

## Why Not Adopted

1. **Complexity** — Tinkerbell requires multiple services (boots, hegel,
   tink-server, tink-worker) and a PostgreSQL database. For a homelab
   provisioning 1-5 nodes, this is excessive.

2. **Maintenance burden** — Tinkerbell is under active development with
   breaking changes. The simpler iPXE + cloud-init approach is stable and
   well-understood.

3. **Sufficient alternative** — dnsmasq + iPXE + cloud-init autoinstall
   covers all Viceroy use cases: automated OS installation, per-node
   configuration, and callback-based completion tracking.

## When to Reconsider

If Viceroy needs to support:
- More than ~20 nodes with complex provisioning workflows
- Multiple OS types in the same cluster
- Hardware-specific firmware updates during provisioning

Then Tinkerbell or a similar workflow engine may be worth revisiting.
