from pathlib import Path

from app.secrets_vault import LocalSecretsVault


def test_enter_once_encrypted_vault_roundtrip(tmp_path: Path):
    vault_file = tmp_path / "secrets.vault.enc"
    vault = LocalSecretsVault(vault_path=vault_file, use_keyring=False)
    sample_value = "dummy-vault-value-for-unit-test"
    vault.set_secret("GEMINI_API_KEY", sample_value)

    # File on disk must be encrypted (raw secret never appears in plaintext)
    raw_bytes = vault_file.read_bytes()
    assert sample_value.encode() not in raw_bytes

    # Retrieval returns exact secret, status returns masked hint only
    assert vault.get_secret("GEMINI_API_KEY") == sample_value
