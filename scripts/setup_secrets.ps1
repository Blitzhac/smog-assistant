# Windows PowerShell helper for VayuPlan Enter-Once Secure Secrets Setup
$ErrorActionPreference = "Stop"

if (Test-Path ".venv\Scripts\python.exe") {
    & ".venv\Scripts\python.exe" "scripts\setup_secrets.py" @args
} else {
    python "scripts\setup_secrets.py" @args
}
