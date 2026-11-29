"""Enter-once encrypted local secrets vault + Docker/K8s secrets reader.

Resolution priority (highest first):
1. Mounted container secret files (/run/secrets/<SECRET_NAME>) - Docker / Kubernetes / GCP Secret Manager
2. Process environment variables (CI / cloud runtime)
3. Encrypted local vault (~/.smog-assistant/secrets.vault.enc) unlocked via OS keyring
   (Windows Credential Manager / macOS Keychain / Linux SecretService) or user-only keyfile.

NEVER logs, echoes, or returns raw secret values via API responses.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import stat
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

KEYRING_SERVICE = "smog-assistant-vayuplan"
KEYRING_ACCOUNT = "vault-master-key"

# Registry of supported secrets with metadata for the setup wizard & write-only UI
SECRET_SPECS: list[dict[str, object]] = [
    {
        "name": "GEMINI_API_KEY",
        "required_for": "Part 5 (Gemini explanations, tool calling & embeddings)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "https://aistudio.google.com/apikey",
    },
    {
        "name": "DATA_GOV_IN_API_KEY",
        "required_for": "Part 2 (CPCB official Delhi monitoring stations)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "https://data.gov.in (My Account -> API Key)",
    },
    {
        "name": "NASA_FIRMS_MAP_KEY",
        "required_for": "Part 2 (Stubble-burning fire hotspots across Punjab/Haryana/NCR)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "https://firms.modaps.eosdis.nasa.gov/api/map_key/",
    },
    {
        "name": "GOOGLE_AIR_QUALITY_API_KEY",
        "required_for": "Part 2 Optional Layer (short-lived cache only until terms verified)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "Google Cloud Console -> Air Quality API (set low budget alert)",
    },
    {
        "name": "FIREBASE_SERVICE_ACCOUNT_JSON",
        "required_for": "Part 4 & 8 (Firebase Auth ID token verification + FCM push alerts)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "Firebase Console -> Project Settings -> Service Accounts (paste JSON or file path)",
    },
    {
        "name": "SENTRY_DSN",
        "required_for": "Part 1 Observability (error tracking with PII stripped)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "https://sentry.io -> Project Settings -> Client Keys (DSN)",
    },
    {
        "name": "LANGFUSE_PUBLIC_KEY",
        "required_for": "Part 5 & 6 Observability (LLM tracing & evals)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "https://cloud.langfuse.com -> Project Settings -> API Keys",
    },
    {
        "name": "LANGFUSE_SECRET_KEY",
        "required_for": "Part 5 & 6 Observability (LLM tracing & evals)",
        "required_now": False,
        "free_tier": True,
        "where_to_get": "https://cloud.langfuse.com -> Project Settings -> API Keys",
    },
    {
        "name": "HEALTH_FIELD_ENCRYPTION_KEY",
        "required_for": "Part 4 Field-level AES encryption for household health flags (auto-generated)",
        "required_now": True,
        "free_tier": True,
        "where_to_get": "Auto-generated locally by setup_secrets.py",
    },
]

ALLOWED_SECRET_NAMES = {str(s["name"]) for s in SECRET_SPECS}


@dataclass(frozen=True)
class SecretStatus:
    name: str
    configured: bool
    source: str  # "docker_secret" | "env" | "vault" | "missing"
    hint: str    # e.g. "****9xQa" or ""


def mask_secret(value: str | None) -> str:
    if not value:
        return ""
    if len(value) <= 6:
        return "****"
    return f"****{value[-4:]}"


def default_vault_dir() -> Path:
    custom = os.getenv("SECRETS_VAULT_PATH", "").strip()
    if custom:
        return Path(custom).expanduser().parent
    return Path.home() / ".smog-assistant"


def default_vault_path() -> Path:
    custom = os.getenv("SECRETS_VAULT_PATH", "").strip()
    if custom:
        return Path(custom).expanduser()
    return default_vault_dir() / "secrets.vault.enc"


def _restrict_file_permissions(path: Path) -> None:
    try:
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        # Windows NTFS inherits user-profile ACLs
        pass


class LocalSecretsVault:
    """Fernet-encrypted enter-once secrets store kept OUTSIDE the git repository."""

    def __init__(
        self,
        vault_path: Path | None = None,
        docker_secrets_dir: Path | None = None,
        use_keyring: bool = True,
    ) -> None:
        self.vault_path = vault_path or default_vault_path()
        self.key_file = self.vault_path.parent / ".vault.master.key"
        self.docker_secrets_dir = docker_secrets_dir or Path(
            os.getenv("DOCKER_SECRETS_DIR", "/run/secrets")
        )
        self.use_keyring = use_keyring

    def _get_or_create_master_key(self) -> bytes:
        # 1. Explicit master key via env (CI / container override)
        env_key = os.getenv("VAULT_MASTER_KEY", "").strip()
        if env_key:
            return env_key.encode("utf-8")

        # 2. OS native credential store (Windows Credential Manager / macOS Keychain)
        if self.use_keyring:
            try:
                import keyring  # type: ignore

                stored = keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
                if stored:
                    return stored.encode("utf-8")
                new_key = Fernet.generate_key().decode("utf-8")
                keyring.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, new_key)
                return new_key.encode("utf-8")
            except Exception as exc:
                logger.debug("OS keyring unavailable, falling back to local keyfile: %s", exc)

        # 3. User-home restricted keyfile outside git
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        if self.key_file.exists():
            return self.key_file.read_text(encoding="utf-8").strip().encode("utf-8")

        new_key_bytes = Fernet.generate_key()
        self.key_file.write_text(new_key_bytes.decode("utf-8"), encoding="utf-8")
        _restrict_file_permissions(self.key_file)
        return new_key_bytes

    def _fernet(self) -> Fernet:
        raw = self._get_or_create_master_key()
        try:
            return Fernet(raw)
        except Exception:
            derived = base64.urlsafe_b64encode(hashlib.sha256(raw).digest())
            return Fernet(derived)

    def _read_vault_dict(self) -> dict[str, str]:
        if not self.vault_path.exists():
            return {}
        token = self.vault_path.read_bytes()
        if not token:
            return {}
        try:
            plaintext = self._fernet().decrypt(token)
            data = json.loads(plaintext.decode("utf-8"))
            return {str(k): str(v) for k, v in data.items() if v}
        except (InvalidToken, json.JSONDecodeError) as exc:
            raise RuntimeError(
                "Could not decrypt local secrets vault. Ensure the same OS user/master key is active."
            ) from exc

    def _write_vault_dict(self, data: dict[str, str]) -> None:
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, sort_keys=True).encode("utf-8")
        encrypted = self._fernet().encrypt(payload)
        self.vault_path.write_bytes(encrypted)
        _restrict_file_permissions(self.vault_path)

    def set_secret(self, name: str, value: str) -> None:
        if name not in ALLOWED_SECRET_NAMES:
            raise ValueError(f"Unsupported secret name: {name}")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Secret value cannot be empty")
        data = self._read_vault_dict()
        data[name] = cleaned
        self._write_vault_dict(data)

    def delete_secret(self, name: str) -> bool:
        data = self._read_vault_dict()
        if name in data:
            del data[name]
            self._write_vault_dict(data)
            return True
        return False

    def ensure_health_encryption_key(self) -> str:
        existing = self.get_secret("HEALTH_FIELD_ENCRYPTION_KEY")
        if existing:
            return existing
        generated = Fernet.generate_key().decode("utf-8")
        self.set_secret("HEALTH_FIELD_ENCRYPTION_KEY", generated)
        return generated

    def get_secret(self, name: str) -> str | None:
        # 1. Mounted Docker / K8s secret file
        secret_file = self.docker_secrets_dir / name
        if secret_file.is_file():
            val = secret_file.read_text(encoding="utf-8").strip()
            if val:
                return val

        # 2. Environment variable
        env_val = os.getenv(name, "").strip()
        if env_val:
            return env_val

        # 3. Encrypted local vault
        try:
            data = self._read_vault_dict()
            return data.get(name)
        except RuntimeError:
            return None

    def status_all(self) -> list[SecretStatus]:
        statuses: list[SecretStatus] = []
        vault_data: dict[str, str] = {}
        try:
            vault_data = self._read_vault_dict()
        except RuntimeError:
            vault_data = {}

        for spec in SECRET_SPECS:
            name = str(spec["name"])
            secret_file = self.docker_secrets_dir / name
            if secret_file.is_file() and secret_file.read_text(encoding="utf-8").strip():
                val = secret_file.read_text(encoding="utf-8").strip()
                statuses.append(SecretStatus(name, True, "docker_secret", mask_secret(val)))
            elif os.getenv(name, "").strip():
                val = os.getenv(name, "").strip()
                statuses.append(SecretStatus(name, True, "env", mask_secret(val)))
            elif name in vault_data:
                statuses.append(SecretStatus(name, True, "vault", mask_secret(vault_data[name])))
            else:
                statuses.append(SecretStatus(name, False, "missing", ""))
        return statuses

    def export_for_docker_compose(self, target_dir: Path) -> list[str]:
        """Write gitignored read-only secret files for docker-compose /run/secrets mount."""
        target_dir.mkdir(parents=True, exist_ok=True)
        written: list[str] = []
        for spec in SECRET_SPECS:
            name = str(spec["name"])
            val = self.get_secret(name)
            dest = target_dir / name
            if val:
                dest.write_text(val, encoding="utf-8")
                _restrict_file_permissions(dest)
                written.append(name)
            else:
                # Create empty placeholder file so docker-compose secret mounts never fail
                dest.write_text("", encoding="utf-8")
                _restrict_file_permissions(dest)
        return written

    def active_secret_values(self) -> list[str]:
        """Used ONLY by the log redaction filter to scrub accidental leaks."""
        values: list[str] = []
        for spec in SECRET_SPECS:
            val = self.get_secret(str(spec["name"]))
            if val and len(val) >= 8:
                values.append(val)
        return values
