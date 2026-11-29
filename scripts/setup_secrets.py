#!/usr/bin/env python3
"""Enter-Once Secure Secrets Onboarding Wizard for Smog & Air Pollution Assistant.

- Reads API keys via masked terminal input (getpass) so keys never appear in screen or shell history.
- Encrypts keys with AES-128 Fernet outside the git repository (~/.smog-assistant/secrets.vault.enc).
- Stores the master encryption key in Windows Credential Manager / macOS Keychain / Linux SecretService.
- Optionally exports ephemeral files into gitignored .secrets/ for Docker Compose /run/secrets mounts.

Usage:
    python scripts/setup_secrets.py                  # Interactive wizard
    python scripts/setup_secrets.py --status         # Show masked status (never reveals keys)
    python scripts/setup_secrets.py --export-docker  # Materialize gitignored .secrets/ for docker compose
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "services" / "api"))

from app.secrets_vault import LocalSecretsVault, SECRET_SPECS, mask_secret  # noqa: E402


def print_status(vault: LocalSecretsVault) -> None:
    print("\n=== VayuPlan Secrets Status (Masked — Raw Keys Never Shown) ===")
    print(f"Vault location: {vault.vault_path}\n")
    for st in vault.status_all():
        badge = f"SET ({st.source}, {st.hint})" if st.configured else "NOT SET"
        print(f"  - {st.name:<30} : {badge}")
    print()


def interactive_wizard(vault: LocalSecretsVault) -> None:
    print("\n=== VayuPlan Enter-Once Secure Key Setup ===")
    print("Keys are encrypted OUTSIDE git and never echoed to your terminal or shell history.")
    print("Press ENTER to keep an existing key or skip optional keys for now.\n")

    # Auto-generate health field encryption key
    vault.ensure_health_encryption_key()
    print("[OK] HEALTH_FIELD_ENCRYPTION_KEY is ready (auto-generated Fernet key).\n")

    for spec in SECRET_SPECS:
        name = str(spec["name"])
        if name == "HEALTH_FIELD_ENCRYPTION_KEY":
            continue
        existing = vault.get_secret(name)
        status_txt = f"currently SET ({mask_secret(existing)})" if existing else "not set"
        print(f"{name} [{status_txt}]")
        print(f"  Purpose : {spec['required_for']}")
        print(f"  Get key : {spec['where_to_get']}")
        val = getpass.getpass(f"  Enter {name} (masked, Enter to skip): ").strip()
        if val:
            vault.set_secret(name, val)
            print(f"  -> Saved encrypted ({mask_secret(val)})\n")
        else:
            print("  -> Skipped\n")

    docker_dir = ROOT / ".secrets"
    written = vault.export_for_docker_compose(docker_dir)
    print(f"[OK] Synced {len(written)} configured secret(s) to gitignored {docker_dir} for Docker Compose.")
    print("Run `docker compose -f infra/docker/docker-compose.yml up --build` to launch the stack.\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="VayuPlan Enter-Once Secure Secrets Manager")
    parser.add_argument("--status", action="store_true", help="Show masked status of all keys")
    parser.add_argument("--export-docker", action="store_true", help="Export vault secrets to gitignored .secrets/")
    args = parser.parse_args()

    vault = LocalSecretsVault()

    if args.status:
        print_status(vault)
        return

    if args.export_docker:
        vault.ensure_health_encryption_key()
        written = vault.export_for_docker_compose(ROOT / ".secrets")
        print(f"Exported {len(written)} secret(s) to gitignored .secrets/ for Docker /run/secrets mount.")
        return

    interactive_wizard(vault)
    print_status(vault)


if __name__ == "__main__":
    main()
