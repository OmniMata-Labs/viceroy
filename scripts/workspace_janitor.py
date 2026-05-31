#!/usr/bin/env python3
"""Viceroy Workspace Janitor — automated workspace lifecycle management.

Evaluates workspaces against policies, transitions between storage tiers,
processes grace periods, responds to storage pressure, and emits metrics.

Uses RuntimeConfig exclusively via provider interfaces (StorageProvider ABC
and WorkspaceRepository ABC). Never imports concrete provider classes.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from models import (
    Policy,
    PolicyMatch,
    Workspace,
    WorkspaceStatus,
    ConversationStatus,
)

logger = logging.getLogger(__name__)


class StorageJanitor:
    """Automated workspace lifecycle manager."""

    def __init__(
        self,
        config: Any,
        dry_run: bool = False,
    ) -> None:
        """Initialize the janitor.

        Args:
            config: RuntimeConfig from config.load().
            dry_run: If True, log actions but make no changes.
        """
        self.tiers = config.tiers
        self.tier_meta = config.tier_meta
        self.tier_order = config.tier_order
        self.policies = config.policies
        self.repository = config.repository
        self.pressure_rules = config.pressure_rules
        self.raw = config.raw
        self.dry_run = dry_run
        self._metrics: dict[str, int] = {
            "workspaces_evaluated": 0,
            "transitions": 0,
            "transition_errors": 0,
            "grace_period_purges": 0,
            "pressure_transitions": 0,
        }

    def run(self) -> dict[str, int]:
        """Execute a full janitor cycle.

        Returns:
            Dict of metrics from this run.
        """
        start_time = time.time()
        logger.info(
            "Janitor run starting (dry_run=%s)", self.dry_run
        )

        # Evaluate all workspaces against policies
        workspaces = self.repository.query()
        for ws in workspaces:
            self._metrics["workspaces_evaluated"] += 1
            self._evaluate_workspace(ws)

        # Process grace periods (purge expired trash)
        self._process_grace_periods()

        # Respond to storage pressure
        self._respond_to_pressure()

        elapsed = time.time() - start_time
        logger.info(
            "Janitor run complete in %.1fs: %d evaluated, %d transitions, "
            "%d errors, %d purges, %d pressure moves",
            elapsed,
            self._metrics["workspaces_evaluated"],
            self._metrics["transitions"],
            self._metrics["transition_errors"],
            self._metrics["grace_period_purges"],
            self._metrics["pressure_transitions"],
        )

        return self._metrics

    def _evaluate_workspace(self, ws: Workspace) -> None:
        """Evaluate a single workspace against policies."""
        # Pinned workspaces skip all policies
        if ws.pinned:
            logger.debug("Skipping pinned workspace: %s", ws.task_id)
            return

        # Build match context
        ctx = self._build_match_context(ws)

        # Evaluate policies (first match wins)
        matched_policy = self._evaluate_policies(ctx)
        if matched_policy is None:
            logger.debug("No matching policy for %s — retaining", ws.task_id)
            return

        # Check if transition is needed
        if matched_policy.to_tier == ws.tier:
            logger.debug(
                "Workspace %s already in target tier '%s'",
                ws.task_id, ws.tier,
            )
            return

        # Perform transition
        logger.info(
            "Policy '%s' matched workspace %s: %s → %s",
            matched_policy.name, ws.task_id, ws.tier, matched_policy.to_tier,
        )
        self._transition(ws, matched_policy.to_tier, matched_policy.name)

    def _build_match_context(self, ws: Workspace) -> PolicyMatch:
        """Build a match context for policy evaluation.

        Queries Open WebUI API for conversation status. Gracefully handles
        API unavailability by defaulting to unknown.
        """
        now = datetime.utcnow()
        age_hours = (now - ws.created_at).total_seconds() / 3600
        idle_hours = (now - ws.updated_at).total_seconds() / 3600

        # Query conversation status from Open WebUI
        conversation_status = ConversationStatus.unknown
        open_webui_url = (
            self.raw.get("services", {})
            .get("open_webui", {})
            .get("url", "")
        )
        if open_webui_url and ws.task_id:
            conversation_status = self._query_conversation_status(
                open_webui_url, ws.task_id
            )

        return PolicyMatch(
            task_id=ws.task_id,
            status=ws.status,
            tier=ws.tier,
            age_hours=age_hours,
            idle_hours=idle_hours,
            size_bytes=ws.output_size_bytes or 0,
            pinned=ws.pinned,
            conversation_status=conversation_status,
        )

    def _query_conversation_status(
        self, base_url: str, task_id: str
    ) -> ConversationStatus:
        """Query Open WebUI for conversation status."""
        try:
            import httpx

            resp = httpx.get(
                f"{base_url}/api/v1/chats/{task_id}",
                timeout=5.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                status_str = data.get("status", "unknown")
                try:
                    return ConversationStatus(status_str)
                except ValueError:
                    return ConversationStatus.unknown
            elif resp.status_code == 404:
                return ConversationStatus.deleted
        except Exception as exc:
            logger.debug("Open WebUI API unavailable: %s", exc)

        return ConversationStatus.unknown

    def _evaluate_policies(self, ctx: PolicyMatch) -> Optional[Policy]:
        """Evaluate policies against a match context. First match wins."""
        for policy in self.policies:
            if self._policy_matches(policy, ctx):
                return policy
        return None

    def _policy_matches(self, policy: Policy, ctx: PolicyMatch) -> bool:
        """Check if a policy's match criteria are satisfied."""
        match = policy.match

        # Check status match
        if "status" in match:
            expected = match["status"]
            if isinstance(expected, str):
                if ctx.status.value != expected:
                    return False
            elif isinstance(expected, list):
                if ctx.status.value not in expected:
                    return False

        # Check conversation status
        if "conversation" in match:
            expected = match["conversation"]
            if isinstance(expected, str):
                if ctx.conversation_status.value != expected:
                    return False
            elif isinstance(expected, list):
                if ctx.conversation_status.value not in expected:
                    return False

        # Check age threshold
        if "age_hours_gt" in match:
            if ctx.age_hours <= match["age_hours_gt"]:
                return False

        # Check idle threshold
        if "idle_hours_gt" in match:
            if ctx.idle_hours <= match["idle_hours_gt"]:
                return False

        # Check size threshold
        if "size_bytes_gt" in match:
            if ctx.size_bytes <= match["size_bytes_gt"]:
                return False

        # Check tier
        if "tier" in match:
            if ctx.tier != match["tier"]:
                return False

        return True

    def _transition(
        self, ws: Workspace, target_tier: str, policy_name: str
    ) -> None:
        """Transition a workspace between storage tiers.

        Follows the retrieve → store → delete pattern with rollback on failure.
        """
        if self.dry_run:
            logger.info(
                "[DRY RUN] Would transition %s from '%s' to '%s' (policy: %s)",
                ws.task_id, ws.tier, target_tier, policy_name,
            )
            return

        source_provider = self.tiers.get(ws.tier)
        target_provider = self.tiers.get(target_tier)

        if source_provider is None:
            logger.error("Source tier '%s' not configured", ws.tier)
            self._metrics["transition_errors"] += 1
            return

        if target_provider is None:
            logger.error("Target tier '%s' not configured", target_tier)
            self._metrics["transition_errors"] += 1
            return

        import tempfile

        with tempfile.TemporaryDirectory(prefix="viceroy-janitor-") as tmpdir:
            tmp_path = Path(tmpdir) / ws.task_id

            # Step 1: Retrieve from source
            try:
                if not source_provider.retrieve(ws.task_id, tmp_path):
                    logger.error(
                        "Failed to retrieve %s from tier '%s'",
                        ws.task_id, ws.tier,
                    )
                    self._metrics["transition_errors"] += 1
                    return
            except Exception as exc:
                logger.error("Retrieve error for %s: %s", ws.task_id, exc)
                self._metrics["transition_errors"] += 1
                return

            # Step 2: Store in target
            try:
                target_provider.store(ws.task_id, tmp_path)
            except Exception as exc:
                logger.error(
                    "Store error for %s in tier '%s': %s — rolling back",
                    ws.task_id, target_tier, exc,
                )
                # Rollback: data still in source, nothing to undo
                self._metrics["transition_errors"] += 1
                return

            # Step 3: Delete from source (only after successful store)
            try:
                source_provider.delete(ws.task_id)
            except Exception as exc:
                logger.warning(
                    "Delete error for %s in source tier '%s': %s — "
                    "data exists in both tiers",
                    ws.task_id, ws.tier, exc,
                )

        # Update database
        self.repository.update(
            ws.task_id,
            tier=target_tier,
            updated_at=datetime.utcnow(),
        )
        self._metrics["transitions"] += 1
        logger.info(
            "Transitioned %s: '%s' → '%s' (policy: %s)",
            ws.task_id, ws.tier, target_tier, policy_name,
        )

    def _process_grace_periods(self) -> None:
        """Delete workspaces past their trash grace period."""
        grace_hours = (
            self.raw.get("agent", {})
            .get("workspaces", {})
            .get("trash_grace_period_hours", 168)
        )
        cutoff = datetime.utcnow() - timedelta(hours=grace_hours)

        # Find discarded workspaces
        discarded = self.repository.query(tier="discarded")
        for ws in discarded:
            if ws.updated_at < cutoff:
                if self.dry_run:
                    logger.info(
                        "[DRY RUN] Would purge expired workspace %s",
                        ws.task_id,
                    )
                    continue

                # Actually delete from storage and database
                provider = self.tiers.get("discarded")
                if provider:
                    try:
                        provider.delete(ws.task_id)
                    except Exception as exc:
                        logger.warning(
                            "Failed to delete %s from storage: %s",
                            ws.task_id, exc,
                        )

                self.repository.delete(ws.task_id)
                self._metrics["grace_period_purges"] += 1
                logger.info("Purged expired workspace: %s", ws.task_id)

    def _respond_to_pressure(self) -> None:
        """Check disk usage and apply pressure rules if thresholds exceeded."""
        for rule in self.pressure_rules:
            tier_name = rule.get("tier", "")
            threshold_pct = rule.get("threshold_percent", 90)
            target_tier = rule.get("move_to", "")

            provider = self.tiers.get(tier_name)
            if provider is None:
                continue

            # Check health (includes capacity info if available)
            healthy, message = provider.health_check()
            if not healthy:
                logger.warning("Tier '%s' health check failed: %s", tier_name, message)

            # Get tier usage
            tier_config = self.tier_meta.get(tier_name, {})
            max_bytes = tier_config.get("max_size_bytes", 0)
            if max_bytes <= 0:
                continue

            # Calculate current usage
            workspaces = self.repository.query(tier=tier_name)
            total_bytes = sum(ws.output_size_bytes or 0 for ws in workspaces)
            usage_pct = (total_bytes / max_bytes) * 100

            if usage_pct >= threshold_pct:
                logger.warning(
                    "Storage pressure on tier '%s': %.1f%% (threshold: %d%%)",
                    tier_name, usage_pct, threshold_pct,
                )

                # Move oldest unaccessed workspaces to target tier
                sorted_ws = sorted(
                    [w for w in workspaces if not w.pinned],
                    key=lambda w: w.updated_at,
                )

                for ws in sorted_ws:
                    if usage_pct < threshold_pct:
                        break

                    self._transition(ws, target_tier, f"pressure:{tier_name}")
                    self._metrics["pressure_transitions"] += 1
                    total_bytes -= ws.output_size_bytes or 0
                    usage_pct = (total_bytes / max_bytes) * 100

    def emit_metrics(self) -> None:
        """Write metrics for node_exporter textfile collector."""
        textfile_dir = Path("/var/lib/prometheus/node-exporter")
        if not textfile_dir.exists():
            return

        lines = [
            "# HELP viceroy_janitor_workspaces_evaluated Workspaces evaluated",
            "# TYPE viceroy_janitor_workspaces_evaluated gauge",
            f"viceroy_janitor_workspaces_evaluated {self._metrics['workspaces_evaluated']}",
            "# HELP viceroy_janitor_transitions Storage tier transitions",
            "# TYPE viceroy_janitor_transitions counter",
            f"viceroy_janitor_transitions {self._metrics['transitions']}",
            "# HELP viceroy_janitor_errors Transition errors",
            "# TYPE viceroy_janitor_errors counter",
            f"viceroy_janitor_errors {self._metrics['transition_errors']}",
            "# HELP viceroy_janitor_purges Grace period purges",
            "# TYPE viceroy_janitor_purges counter",
            f"viceroy_janitor_purges {self._metrics['grace_period_purges']}",
            "# HELP viceroy_janitor_pressure_moves Pressure-driven transitions",
            "# TYPE viceroy_janitor_pressure_moves counter",
            f"viceroy_janitor_pressure_moves {self._metrics['pressure_transitions']}",
            "# HELP viceroy_janitor_last_run_timestamp Last janitor run time",
            "# TYPE viceroy_janitor_last_run_timestamp gauge",
            f"viceroy_janitor_last_run_timestamp {time.time():.0f}",
        ]

        (textfile_dir / "viceroy_janitor.prom").write_text("\n".join(lines) + "\n")


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Viceroy workspace janitor")
    parser.add_argument("--config", required=True, help="Config file path")
    parser.add_argument("--dry-run", action="store_true", help="Log but don't change")
    parser.add_argument("--run", action="store_true", help="Execute janitor cycle")
    parser.add_argument("--metrics", action="store_true", help="Emit metrics after run")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    sys.path.insert(0, str(Path(__file__).parent))
    from config import load

    runtime = load(args.config)
    janitor = StorageJanitor(config=runtime, dry_run=args.dry_run)

    if args.run:
        metrics = janitor.run()
        if args.metrics:
            janitor.emit_metrics()
        logger.info("Metrics: %s", metrics)
    else:
        parser.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()
