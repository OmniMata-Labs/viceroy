#!/usr/bin/env python3
"""Viceroy Woodpecker CI Verification.

Polls the Woodpecker API until the viceroy-config repository appears
and pipeline definitions are loaded.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time

logger = logging.getLogger(__name__)


def verify_woodpecker(
    woodpecker_url: str,
    api_token: str,
    repo_name: str = "viceroy-config",
    timeout: int = 120,
) -> bool:
    """Verify Woodpecker has picked up the repository.

    Args:
        woodpecker_url: Woodpecker server URL.
        api_token: Woodpecker API token.
        repo_name: Repository name to look for.
        timeout: Maximum seconds to wait.

    Returns:
        True if repository and pipelines are found.
    """
    try:
        import httpx
    except ImportError as exc:
        raise ImportError(
            "httpx is required for Woodpecker verification. "
            "Install it with: pip install httpx"
        ) from exc

    base_url = woodpecker_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_token}"}
    deadline = time.time() + timeout

    logger.info("Waiting for Woodpecker to discover '%s'...", repo_name)

    while time.time() < deadline:
        try:
            resp = httpx.get(
                f"{base_url}/api/repos",
                headers=headers,
                timeout=10.0,
            )
            if resp.status_code == 200:
                repos = resp.json()
                for repo in repos:
                    if repo.get("name") == repo_name:
                        logger.info("Repository '%s' found in Woodpecker", repo_name)

                        # Check for pipeline definitions
                        repo_id = repo["id"]
                        pipelines_resp = httpx.get(
                            f"{base_url}/api/repos/{repo_id}/pipelines",
                            headers=headers,
                            timeout=10.0,
                        )
                        if pipelines_resp.status_code == 200:
                            pipelines = pipelines_resp.json()
                            logger.info(
                                "Found %d pipeline(s) for '%s'",
                                len(pipelines), repo_name,
                            )
                            return True
        except Exception as exc:
            logger.debug("Woodpecker API not ready: %s", exc)

        time.sleep(5)

    logger.error(
        "Timeout waiting for Woodpecker to discover '%s' after %d seconds",
        repo_name, timeout,
    )
    return False


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Verify Woodpecker CI setup")
    parser.add_argument("--url", required=True, help="Woodpecker server URL")
    parser.add_argument("--token", required=True, help="Woodpecker API token")
    parser.add_argument("--repo", default="viceroy-config", help="Repository name")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout in seconds")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    success = verify_woodpecker(
        woodpecker_url=args.url,
        api_token=args.token,
        repo_name=args.repo,
        timeout=args.timeout,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
