"""Evaluate basic, single-tool, and dependent multi-step local inference."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time

from agent.endpoint import endpoint_call
from agent.local_ollama import run_isolated
from agent.providers import Ollama


def tool(name, description, properties):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": list(properties), "additionalProperties": False},
    }}


TOOLS = [
    tool("list_my_devices", "List devices assigned to the signed-in employee.", {}),
    tool("get_device_compliance", "Check compliance for a device ID returned by list_my_devices.",
         {"device_id": {"type": "string"}}),
]


def chat(ollama, prompt, steps):
    messages = [
        {"role": "system", "content": "You are a fictional IT help desk. Use the available tools "
         "to verify device facts. Use the ID from the assigned-device list for compliance. "
         "Include the exact device ID or required update in your response when applicable."},
        {"role": "user", "content": prompt},
    ]
    completed = []
    metrics = []
    answer = ""
    for _ in range(4):
        started = time.monotonic()
        result = ollama.complete(messages, TOOLS if steps else [])
        metrics.append({
            "seconds": round(time.monotonic() - started, 3),
            "prompt_tokens": result.get("prompt_eval_count"),
            "generated_tokens": result.get("eval_count"),
            "load_ms": round(result.get("load_duration", 0) / 1e6, 1),
        })
        message = result["message"]
        calls = message.get("tool_calls", [])
        if not calls:
            answer = message.get("content", "")
            break
        messages.append({"role": "assistant", "content": message.get("content", ""), "tool_calls": calls})
        for item in calls:
            function = item["function"]
            name, arguments = function["name"], function["arguments"]
            completed.append({"name": name, "arguments": arguments})
            expected = steps[len(completed) - 1] if len(completed) <= len(steps) else None
            if (name, arguments) != expected:
                return {"passed": False, "reason": "unexpected_tool_or_arguments",
                        "calls": completed, "metrics": metrics}
            if name == "list_my_devices":
                data = endpoint_call(name, owner_id="ava")
            else:
                data = endpoint_call(name, device_id=arguments["device_id"])
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(data)})
    evidence = {"device": "mac-1042", "update": "15.7.3"}
    expected_text = "READY" if not steps else evidence["device" if len(steps) == 1 else "update"]
    return {"passed": expected_text.casefold() in answer.casefold() and len(completed) == len(steps),
            "answer": answer, "calls": completed, "metrics": metrics}


def evaluate():
    ollama = Ollama()
    model = ollama.verify_model()
    report = {
        "server": ollama.request("/api/version"),
        "model": {key: model.get(key) for key in ("name", "digest", "size", "details")},
        "basic": chat(ollama, "Reply with only the word READY.", []),
        "single_tool": chat(ollama, "What is my assigned MacBook's exact device ID?",
                            [("list_my_devices", {})]),
        "multi_step": chat(ollama, "What is the exact required update for my non-compliant Mac?",
                           [("list_my_devices", {}), ("get_device_compliance", {"device_id": "mac-1042"})]),
        "loaded_models": ollama.request("/api/ps").get("models", []),
    }
    if shutil.which("memory_pressure"):
        memory = subprocess.run(["memory_pressure"], capture_output=True, text=True, timeout=5)
        report["system_memory"] = next(
            (line for line in memory.stdout.splitlines() if "free percentage" in line), None)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--existing-server", action="store_true",
                        help="Use an already configured project-local Ollama.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate() if args.existing_server else run_isolated(evaluate)
    report["isolated_cloud_disabled_verified"] = not args.existing_server
    output = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)
    return 0 if all(report[phase]["passed"] for phase in ("basic", "single_tool", "multi_step")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
