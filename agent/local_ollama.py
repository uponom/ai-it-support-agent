"""Run a temporary cloud-disabled Ollama process on loopback."""
import os
import socket
import subprocess
import tempfile
import time

from .providers import Ollama, ProviderError


def run_isolated(function):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    previous_url = os.environ.get("IT_SUPPORT_OLLAMA_URL")
    os.environ["IT_SUPPORT_OLLAMA_URL"] = f"http://127.0.0.1:{port}"
    try:
        env = {
            **os.environ,
            "OLLAMA_HOST": f"127.0.0.1:{port}",
            "OLLAMA_NO_CLOUD": "1",
            "OLLAMA_NUM_PARALLEL": "1",
            "OLLAMA_MAX_LOADED_MODELS": "1",
            "OLLAMA_CONTEXT_LENGTH": str(Ollama().context),
            "OLLAMA_KV_CACHE_DISK_SIZE": "0",
            "OLLAMA_NOPRUNE": "1",
        }
        with tempfile.TemporaryFile() as logs:
            server = subprocess.Popen(["ollama", "serve"], env=env, stdout=logs, stderr=logs)
            try:
                for _ in range(60):
                    if server.poll() is not None:
                        raise RuntimeError("The project Ollama process exited during startup.")
                    try:
                        Ollama().request("/api/version")
                        break
                    except ProviderError:
                        time.sleep(0.25)
                else:
                    raise RuntimeError("The project Ollama process did not become ready.")
                logs.seek(0)
                startup = logs.read().decode(errors="replace")
                if "Ollama cloud disabled: true" not in startup:
                    raise RuntimeError("The project Ollama process did not report cloud features disabled.")
                return function()
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
    finally:
        if previous_url is None:
            os.environ.pop("IT_SUPPORT_OLLAMA_URL", None)
        else:
            os.environ["IT_SUPPORT_OLLAMA_URL"] = previous_url
