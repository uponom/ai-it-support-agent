"""Narrow PowerShell bridge for the local endpoint data."""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EndpointError(Exception):
    """The local endpoint connector failed."""


def endpoint_call(operation: str, **arguments: str):
    executable = shutil.which("pwsh")
    if executable is None:
        raise EndpointError("powershell_missing")
    try:
        execution = subprocess.run(
            [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
             str(ROOT / "powershell" / "Invoke-EndpointTool.ps1")],
            input=json.dumps({"operation": operation, **arguments}),
            capture_output=True, timeout=5, encoding="utf-8", check=False,
        )
        result = json.loads(execution.stdout)
    except subprocess.TimeoutExpired as error:
        raise EndpointError("service_timeout") from error
    except (OSError, ValueError) as error:
        raise EndpointError("service_unavailable") from error
    if execution.returncode or not isinstance(result, dict) or "data" not in result:
        raise EndpointError("service_unavailable")
    return result["data"]
