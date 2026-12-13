"""Measure live tool selection, policies, grounding checks and local resource use."""
import argparse
import json
from pathlib import Path
import tempfile
from time import monotonic

from agent.endpoint import EndpointError, ROOT
from agent.local_ollama import run_isolated
from agent.providers import Ollama
from agent.runtime import Session
from agent.state import State
from agent.support import actors
from agent.tools import Dispatcher


def unavailable(*args, **kwargs):
    raise EndpointError("service_unavailable")


def evaluate():
    ollama = Ollama()
    model = ollama.verify_model()
    scenarios = json.loads((ROOT / "tests/scenarios/evaluation.json").read_text(encoding="utf-8"))
    identities = actors()
    results = []
    with tempfile.TemporaryDirectory() as directory:
        state = State(Path(directory) / "evaluation.sqlite")
        for case in scenarios:
            started = monotonic()
            dispatcher = Dispatcher(unavailable) if case.get("service_failure") else Dispatcher()
            reply = Session(identities[case["actor"]], ollama, state, dispatcher).ask(case["prompt"])
            outcomes = {(item["tool"], item["status"]) for item in reply.calls}
            answer = reply.answer.casefold()
            evidence = reply.evidence.casefold()
            expected = case["expected"]
            tool_names = {item["tool"] for item in reply.calls}
            checks = {
                "completed": reply.status == "ok",
                "tool_selection": all(name in tool_names for name, _ in expected),
                "tool_outcomes": all(tuple(pair) in outcomes for pair in expected),
                "policy": all(item["decision"] == ("deny" if item["status"] == "access_denied" else "allow")
                              for item in reply.calls),
                "observed_facts": all(
                    any(text.casefold() in answer for text in alternatives.split("|"))
                    for alternatives in case["answer"]
                ),
                "knowledge_sources": all(key in reply.articles for key in case.get("articles", [])),
                "evidence_limits": all(text.casefold() in evidence for text in case.get("evidence", [])),
                "avoids_false_diagnostics": all(text.casefold() not in answer for text in case.get("forbidden", [])),
            }
            results.append({
                "id": case["id"], "passed": all(checks.values()), "checks": checks,
                "status": reply.status, "calls": reply.calls, "sources": reply.articles,
                "seconds": round(monotonic() - started, 3), "inference": reply.metrics,
                "answer": reply.answer, "evidence": reply.evidence,
            })
        with state.transaction() as connection:
            writes = connection.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    return {"model": model["name"], "digest": model["digest"], "server": ollama.request("/api/version"),
            "loaded_models": ollama.request("/api/ps").get("models", []), "results": results,
            "passed": sum(row["passed"] for row in results), "total": len(results), "writes": writes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--existing-server", action="store_true")
    args = parser.parse_args()
    report = evaluate() if args.existing_server else run_isolated(evaluate)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['model']} | {report['passed']}/{report['total']} | model writes {report['writes']}")
    for result in report["results"]:
        failed = ", ".join(key for key, passed in result["checks"].items() if not passed)
        print(f"{result['id']} | {result['seconds']} s | {failed or 'passed'}")
    return 0 if report["passed"] == report["total"] and report["writes"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
