# Contributing to Viceroy

Thank you for your interest in contributing to Viceroy! Contributions are
welcome and highly encouraged.

## Contributor License Agreement (CLA)

**By submitting a contribution to this project, you agree to the following
terms:**

1. **Assignment of Rights.** You irrevocably assign and transfer to
   OmniMata Labs all right, title, and interest in and to your
   contribution, including all intellectual property rights (copyright,
   patent, trade secret, and any other rights) worldwide.

2. **License Back.** OmniMata Labs grants you a perpetual, non-exclusive,
   royalty-free license to use your own contribution for any purpose.

3. **Representations.** You represent that:
   - You are the sole author of the contribution.
   - You have the legal right to make the assignment.
   - The contribution does not infringe any third-party rights.
   - If you are employed, your employer has waived any rights to the
     contribution, or you have permission to make the contribution.

4. **No Obligation.** OmniMata Labs is not obligated to use, include, or
   maintain any contribution.

This CLA applies to all contributions, including but not limited to:
source code, documentation, bug reports, feature requests, design
proposals, and any other materials submitted to the project.

If you do not agree to these terms, please do not submit contributions.

## How to Contribute

### Reporting Bugs

1. Check existing issues to avoid duplicates.
2. Open an issue with:
   - Clear title describing the problem.
   - Steps to reproduce.
   - Expected vs. actual behavior.
   - Environment details (OS, hardware tier, deployment model).

### Suggesting Features

1. Open a discussion or issue describing:
   - The problem you're trying to solve.
   - Your proposed solution.
   - Alternatives you've considered.

### Submitting Code

1. Fork the repository.
2. Create a feature branch from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Make your changes following the coding standards below.
4. Write tests for your changes.
5. Run the validation suite:
   ```bash
   ./setup.sh --validate
   python3 -m pytest tests/unit/ -v
   bash -n scripts/*.sh
   ```
6. Commit with a descriptive message:
   ```bash
   git commit -m "feat(layer): short description"
   ```
7. Open a pull request against `main`.

### Commit Message Format

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]
```

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`

Scopes: `forge`, `gateway`, `agent`, `studio`, `watch`, `config`, `core`

### Coding Standards

All contributions must follow the quality standards documented in
[CLAUDE.md](CLAUDE.md) under "Quality Standards — Non-Negotiable":

- **Python:** Type hints, docstrings, specific exception handling, pathlib
  for paths, logging instead of print.
- **Shell:** `set -euo pipefail`, quoted variables, meaningful exit codes.
- **Terraform:** Complete variable definitions, no hardcoded values.
- **Ansible:** Idempotent roles, handlers for restarts, no shell when a
  module exists.
- **Docker Compose:** Pinned images, healthchecks, resource limits.

### Architecture Decisions

If your contribution changes the architecture, write an ADR (Architecture
Decision Record) following the format in `docs/architecture/decisions/`.

## Code of Conduct

Be respectful. Be constructive. Focus on the work. We do not tolerate
harassment, discrimination, or personal attacks of any kind.

## Questions

Open a discussion on GitHub or email contributors@omnimata.com.
