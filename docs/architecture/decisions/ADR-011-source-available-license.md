# ADR-011: Source-Available License

**Status:** Accepted
**Date:** 2024-10-15

## Context

Viceroy needs a licensing model that balances openness with sustainable development. The code should be freely available and usable by individuals, students, researchers, and non-commercial organizations. Commercial use by companies should require a commercial license to fund ongoing development.

## Decision Drivers

- Individuals and hobbyists must be able to use Viceroy without cost or restriction
- The source code must be publicly readable for transparency, auditability, and community contribution
- Commercial use by businesses must generate revenue to sustain the project
- The license must be enforceable and unambiguous about what constitutes commercial use
- Contributors must assign rights to allow dual licensing (CLA requirement)

## Options Considered

### Option A: Fully open source (MIT / Apache 2.0)

Permissive open-source license. Anyone can use, modify, and sell.

Rejected: Provides no funding mechanism. Large companies can use the entire platform commercially without contributing anything. Sustainable open-source development without enterprise revenue is historically difficult.

### Option B: AGPL

Strong copyleft. Anyone who modifies and runs the software as a service must publish their modifications.

Rejected: AGPL's network clause is often misunderstood and creates legal uncertainty for users. Many companies have blanket AGPL bans. The goal is not to force source publication of modifications — it is to require commercial users to pay for a commercial license.

### Option C: Business Source License (BSL / BUSL)

Code is source-available with a use restriction that expires after a defined period, converting to open source.

Considered but not chosen: BSL's time-based conversion to open source does not align with Viceroy's model. The restriction should be based on use case (commercial vs non-commercial), not time.

### Option D: Source-available dual license (chosen)

Custom source-available license for non-commercial use. Separate commercial license for commercial use. Contributor License Agreement (CLA) to enable dual licensing.

## Decision

Adopt a **source-available dual license model**:

1. **Community License** (default): Free for individuals, non-commercial organizations, educational institutions, and personal use. Source code is publicly available. Modifications are allowed for personal use.

2. **Commercial License**: Required for any use by a for-profit entity or any use that generates revenue. Includes support, priority updates, and commercial deployment rights.

3. **CLA**: All contributors sign a Contributor License Agreement granting the project maintainers the right to license contributed code under both licenses.

The `LICENSE` file contains the community license. `COMMERCIAL_LICENSE` contains commercial terms. `CONTRIBUTING.md` describes the CLA requirement.

## Consequences

### Positive

- Source code is publicly available for anyone to read, learn from, and audit
- Individuals and hobbyists use Viceroy for free with no restrictions
- Commercial licensing creates a sustainable revenue stream
- CLA enables dual licensing without legal complications
- Clear, unambiguous boundary between free and commercial use
- Companies that benefit from the platform contribute to its sustainability

### Negative

- Source-available is not "open source" by OSI definition — may deter some contributors
- CLA adds friction to the contribution process
- License enforcement requires monitoring and legal action for violations
- Some users will be uncertain whether their use qualifies as "commercial" — FAQ and clear examples are needed
- Reduces potential community contributions compared to a permissive license

## References

- [LICENSE](../../../LICENSE) — Community license text
- [COMMERCIAL_LICENSE](../../../COMMERCIAL_LICENSE) — Commercial license terms
- [CONTRIBUTING.md](../../../CONTRIBUTING.md) — Contribution guide and CLA
- [Licensing FAQ](../../licensing.md)
