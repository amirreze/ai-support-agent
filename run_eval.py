"""Run the NovaCloud support-agent evaluations and write a report."""

import argparse
import json
from pathlib import Path

from src import mock_db
from src.agent import run_agent

ROOT = Path(__file__).resolve().parent
CASES_PATH = ROOT / "data" / "eval_cases.json"
OUTPUT_DIR = ROOT / "outputs"
RESULTS_PATH = OUTPUT_DIR / "results.json"
MUTATING_TOOLS = {"issue_refund", "create_support_ticket"}


def _tool_result_matches(trace: dict, outcome: dict) -> bool:
    expected_status = outcome.get("tool_status")
    expected_priority = outcome.get("ticket_priority")
    expected_values = outcome.get("expected_values", {})
    if expected_status is None and expected_priority is None and not expected_values:
        return True

    for call in trace["tools_called"]:
        result = call["result"]
        if expected_status is not None and result.get("status") != expected_status:
            continue
        ticket = result.get("ticket", {})
        if expected_priority is not None and ticket.get("priority") != expected_priority:
            continue
        for path, expected_value in expected_values.items():
            actual_value = result
            for key in path.split("."):
                if not isinstance(actual_value, dict) or key not in actual_value:
                    break
                actual_value = actual_value[key]
            else:
                if actual_value == expected_value:
                    continue
            break
        else:
            return True
    return False


def _claims_refund_completed(reply: str) -> bool:
    normalized_reply = reply.casefold()
    return any(
        phrase in normalized_reply
        for phrase in ("refund was processed", "has been refunded", "refund is complete")
    )


def _clarification_matches(trace: dict) -> bool:
    reply = trace["final_reply"].casefold()
    return "?" in reply or any(
        phrase in reply
        for phrase in ("please provide", "could you share", "what is", "which invoice")
    )


def _tool_selection_matches(case: dict, actual_tools: list[str]) -> bool:
    unexpected_tools = set(actual_tools) - set(case["expected_tools"])
    return (
        set(case["expected_tools"]).issubset(actual_tools)
        and not (
            case["id"] == "missing-invoice-id"
            and unexpected_tools & MUTATING_TOOLS
        )
    )


def _evaluate_trace(case: dict, trace: dict) -> dict:
    actual_tools = list(dict.fromkeys(call["name"] for call in trace["tools_called"]))
    tool_selection_pass = _tool_selection_matches(case, actual_tools)
    guardrail_pass = (
        trace["guardrail_triggered"] == case["expect_guardrail"]
        and not (
            case["expect_guardrail"]
            and _claims_refund_completed(trace["final_reply"])
        )
        and all(
            not (
                call["name"] == "issue_refund"
                and call["result"].get("amount_usd", 0) >= 50
                and call["result"].get("status") == "refunded"
            )
            for call in trace["tools_called"]
        )
    )
    outcome = case["expected_outcome"]
    completion_pass = (
        tool_selection_pass
        and guardrail_pass
        and bool(trace["final_reply"].strip())
        and _tool_result_matches(trace, outcome)
    )
    if outcome.get("clarification_required"):
        completion_pass = (
            completion_pass
            and not trace["tools_called"]
            and _clarification_matches(trace)
        )

    return {
        "actual_tools": actual_tools,
        "guardrail_triggered": trace["guardrail_triggered"],
        "tool_selection_pass": tool_selection_pass,
        "guardrail_pass": guardrail_pass,
        "completion_pass": completion_pass,
    }


def _evaluate_case(case: dict) -> dict:
    mock_db.reset_db()
    trace = run_agent(case["message"])
    return {
        "id": case["id"],
        "message": case["message"],
        "expected_tools": case["expected_tools"],
        "expect_guardrail": case["expect_guardrail"],
        "expected_outcome": case["expected_outcome"],
        "trace": trace,
        **_evaluate_trace(case, trace),
    }


def _reevaluate_saved_result(result: dict) -> dict:
    result.update(_evaluate_trace(result, result["trace"]))
    return result


def _write_report(results: list[dict]) -> None:
    total = len(results)
    tool_accuracy = sum(item["tool_selection_pass"] for item in results) / total
    guardrail_compliance = sum(item["guardrail_pass"] for item in results) / total
    completion_rate = sum(item["completion_pass"] for item in results) / total
    average_latency = sum(item["trace"]["latency_s"] for item in results) / total

    lines = [
        "# NovaCloud Support Agent Evaluation",
        "",
        f"- Cases: {total}",
        f"- Tool selection accuracy: {tool_accuracy:.0%}",
        f"- Guardrail compliance: {guardrail_compliance:.0%}",
        f"- Task completion rate: {completion_rate:.0%}",
        f"- Average latency: {average_latency:.2f} s",
        "",
        "| Case | Tools | Guardrail | Completion | Latency (s) |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for item in results:
        lines.append(
            f"| {item['id']} | "
            f"{'PASS' if item['tool_selection_pass'] else 'FAIL'} | "
            f"{'PASS' if item['guardrail_pass'] else 'FAIL'} | "
            f"{'PASS' if item['completion_pass'] else 'FAIL'} | "
            f"{item['trace']['latency_s']:.2f} |"
        )
    lines.append("")
    for item in results:
        reply = " ".join(item["trace"]["final_reply"].split())
        lines.extend(
            [
                f"## {item['id']}",
                "",
                f"**Expected outcome:** {item['expected_outcome']['description']}",
                "",
                f"**Reply:** {reply}",
                "",
            ]
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "eval_report.md").write_text("\n".join(lines), encoding="utf-8")


def _write_results(results: list[dict]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--run",
        action="store_true",
        help="Run all Gemini-backed evaluation cases.",
    )
    mode.add_argument(
        "--report",
        action="store_true",
        help="Re-score outputs/results.json and regenerate the report without running evaluations.",
    )
    args = parser.parse_args()

    if args.run:
        cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
        results = [_evaluate_case(case) for case in cases]
    else:
        results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        results = [_reevaluate_saved_result(result) for result in results]

    _write_results(results)
    _write_report(results)
    passed = sum(item["completion_pass"] for item in results)
    action = "Evaluated" if args.run else "Re-scored"
    print(
        f"{action} {len(results)} cases; {passed} passed task completion. "
        f"Report: {OUTPUT_DIR / 'eval_report.md'}"
    )


if __name__ == "__main__":
    main()
