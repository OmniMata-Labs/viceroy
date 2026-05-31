#!/usr/bin/env python3
"""Viceroy Gitea Initialization — headless setup via API.

Creates admin user, viceroy-config repository, Woodpecker OAuth2 application,
Renovate bot user, and webhooks. Fully idempotent — safe to run multiple times.

Outputs Woodpecker OAuth credentials to stdout as JSON.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)


class GiteaInitializer:
    """Headless Gitea initialization via API."""

    def __init__(
        self,
        base_url: str,
        admin_user: str,
        admin_password: str,
        admin_email: str,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.admin_user = admin_user
        self.admin_password = admin_password
        self.admin_email = admin_email
        self._client: Any = None

    def _get_client(self) -> Any:
        """Get httpx client, importing lazily."""
        if self._client is None:
            try:
                import httpx
            except ImportError as exc:
                raise ImportError(
                    "httpx is required for Gitea initialization. "
                    "Install it with: pip install httpx"
                ) from exc
            self._client = httpx.Client(
                base_url=self.base_url,
                auth=(self.admin_user, self.admin_password),
                timeout=30.0,
            )
        return self._client

    def wait_for_health(self, timeout: int = 120) -> bool:
        """Wait for Gitea health endpoint to respond."""
        try:
            import httpx
        except ImportError as exc:
            raise ImportError(
                "httpx is required for Gitea initialization."
            ) from exc

        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                resp = httpx.get(
                    f"{self.base_url}/api/v1/version",
                    timeout=5.0,
                )
                if resp.status_code == 200:
                    version = resp.json().get("version", "unknown")
                    logger.info("Gitea is ready (version %s)", version)
                    return True
            except Exception:
                pass
            time.sleep(2)
        logger.error("Gitea health check timed out after %d seconds", timeout)
        return False

    def create_admin_user(self) -> bool:
        """Create admin user if it doesn't already exist."""
        client = self._get_client()

        # Check if user exists
        resp = client.get(f"/api/v1/users/{self.admin_user}")
        if resp.status_code == 200:
            logger.info("Admin user '%s' already exists", self.admin_user)
            return True

        # Create user via admin API
        resp = client.post(
            "/api/v1/admin/users",
            json={
                "username": self.admin_user,
                "password": self.admin_password,
                "email": self.admin_email,
                "must_change_password": False,
                "login_name": self.admin_user,
                "visibility": "public",
            },
        )
        if resp.status_code in (201, 422):  # 422 = already exists
            logger.info("Admin user '%s' created", self.admin_user)
            return True

        logger.error("Failed to create admin user: %d %s", resp.status_code, resp.text)
        return False

    def create_repository(self, name: str, description: str = "") -> bool:
        """Create a repository if it doesn't already exist."""
        client = self._get_client()

        # Check if repo exists
        resp = client.get(f"/api/v1/repos/{self.admin_user}/{name}")
        if resp.status_code == 200:
            logger.info("Repository '%s' already exists", name)
            return True

        resp = client.post(
            "/api/v1/user/repos",
            json={
                "name": name,
                "description": description,
                "private": True,
                "auto_init": True,
                "default_branch": "main",
            },
        )
        if resp.status_code == 201:
            logger.info("Repository '%s' created", name)
            return True

        logger.error("Failed to create repository: %d %s", resp.status_code, resp.text)
        return False

    def create_oauth2_app(
        self, name: str, redirect_uris: list[str]
    ) -> Optional[dict[str, str]]:
        """Create an OAuth2 application, returning client_id and client_secret."""
        client = self._get_client()

        # Check for existing OAuth2 app
        resp = client.get("/api/v1/user/applications/oauth2")
        if resp.status_code == 200:
            for app in resp.json():
                if app.get("name") == name:
                    logger.info("OAuth2 app '%s' already exists", name)
                    return {
                        "client_id": app["client_id"],
                        "client_secret": "(already created — check secrets)",
                    }

        resp = client.post(
            "/api/v1/user/applications/oauth2",
            json={
                "name": name,
                "redirect_uris": redirect_uris,
                "confidential_client": True,
            },
        )
        if resp.status_code == 201:
            data = resp.json()
            logger.info("OAuth2 app '%s' created", name)
            return {
                "client_id": data["client_id"],
                "client_secret": data["client_secret"],
            }

        logger.error("Failed to create OAuth2 app: %d %s", resp.status_code, resp.text)
        return None

    def create_webhook(
        self, owner: str, repo: str, target_url: str, events: list[str]
    ) -> bool:
        """Create a repository webhook if one doesn't already exist for the URL."""
        client = self._get_client()

        # Check existing webhooks
        resp = client.get(f"/api/v1/repos/{owner}/{repo}/hooks")
        if resp.status_code == 200:
            for hook in resp.json():
                if hook.get("config", {}).get("url") == target_url:
                    logger.info("Webhook for %s already exists", target_url)
                    return True

        resp = client.post(
            f"/api/v1/repos/{owner}/{repo}/hooks",
            json={
                "type": "gitea",
                "config": {
                    "url": target_url,
                    "content_type": "json",
                },
                "events": events,
                "active": True,
            },
        )
        if resp.status_code == 201:
            logger.info("Webhook created for %s", target_url)
            return True

        logger.error("Failed to create webhook: %d %s", resp.status_code, resp.text)
        return False

    def create_bot_user(
        self, username: str, email: str, password: str
    ) -> Optional[str]:
        """Create a bot user and return an API token."""
        client = self._get_client()

        # Check if user exists
        resp = client.get(f"/api/v1/users/{username}")
        if resp.status_code != 200:
            resp = client.post(
                "/api/v1/admin/users",
                json={
                    "username": username,
                    "password": password,
                    "email": email,
                    "must_change_password": False,
                },
            )
            if resp.status_code not in (201, 422):
                logger.error("Failed to create bot user: %d", resp.status_code)
                return None

        # Create API token
        resp = client.post(
            f"/api/v1/users/{username}/tokens",
            json={"name": "viceroy-automation"},
            auth=(username, password),
        )
        if resp.status_code == 201:
            return resp.json().get("sha1", "")
        if resp.status_code == 422:
            logger.info("Token for %s already exists", username)
            return "(already created)"

        logger.error("Failed to create token: %d", resp.status_code)
        return None


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Initialize Gitea headlessly")
    parser.add_argument("--url", required=True, help="Gitea base URL")
    parser.add_argument("--admin-user", default="viceroy-admin")
    parser.add_argument("--admin-email", default="admin@viceroy.local")
    parser.add_argument("--woodpecker-url", default="http://woodpecker:8000")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    import os

    admin_password = os.environ.get("GITEA_ADMIN_PASSWORD")
    if not admin_password:
        logger.error("GITEA_ADMIN_PASSWORD environment variable is required")
        sys.exit(2)

    init = GiteaInitializer(
        base_url=args.url,
        admin_user=args.admin_user,
        admin_password=admin_password,
        admin_email=args.admin_email,
    )

    # Wait for Gitea to be ready
    if not init.wait_for_health(timeout=args.timeout):
        sys.exit(1)

    # Create admin user
    if not init.create_admin_user():
        sys.exit(1)

    # Create viceroy-config repo
    if not init.create_repository(
        "viceroy-config",
        description="Viceroy infrastructure configuration",
    ):
        sys.exit(1)

    # Create Woodpecker OAuth2 app
    oauth_creds = init.create_oauth2_app(
        "woodpecker",
        redirect_uris=[f"{args.woodpecker_url}/authorize"],
    )

    # Create webhook for Woodpecker
    init.create_webhook(
        owner=args.admin_user,
        repo="viceroy-config",
        target_url=f"{args.woodpecker_url}/hook",
        events=["push", "pull_request", "tag"],
    )

    # Create Renovate bot user
    renovate_password = os.environ.get("RENOVATE_PASSWORD", admin_password)
    renovate_token = init.create_bot_user(
        username="renovate-bot",
        email="renovate@viceroy.local",
        password=renovate_password,
    )

    # Output credentials
    result = {
        "woodpecker_oauth": oauth_creds or {},
        "renovate_token": renovate_token or "",
    }
    json.dump(result, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
