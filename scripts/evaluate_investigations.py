"""Offline evaluation by default. Live execution requires explicit budgets."""

import argparse
import json
import math
import os
import statistics
from collections import Counter
from decimal import Decimal, InvalidOperation
from time import perf_counter
from types import SimpleNamespace

from app.ai.investigation.evidence_package import captured_fields, deterministic_facts
from app.ai.providers.provider import BoundedGeminiProvider, ProviderFailure
from app.ai.schemas.grounded import GroundedSelection, grounded_prompt, parse_grounded, validate_grounded
from app.services.investigation.grounded import try_provider
from investigation_corpus import VERSION, corpus


def latency(samples):
    if not samples:
        return None
    return {"n": len(samples), "median_ms": statistics.median(samples),
            "p95_ms": sorted(samples)[math.ceil(len(samples)*0.95)-1], "max_ms": max(samples)}


def record(scores, metric, success):
    scores[metric][0] += int(success)
    scores[metric][1] += 1


def wilson95(passed, total):
    if not total:
        return None
    p, z = passed / total, 1.96
    divisor = 1 + z*z/total
    center = (p + z*z/(2*total)) / divisor
    radius = z * math.sqrt(p*(1-p)/total + z*z/(4*total*total)) / divisor
    return [max(0, center-radius), min(1, center+radius)]


def reference_answer(truth):
    status = truth["classification"]
    refs = truth["required_refs"]
    uncertainty = {"CURRENCY_MISMATCH": "currency_conversion_unavailable",
                   "DUPLICATE_SETTLEMENT": "candidate_not_selected"}.get(status, "cause_not_established")
    return {"summary": "summarize_saved_outcome", "summary_refs": refs,
            "classification": status, "uncertainty": uncertainty,
            "hypotheses": [{"code": truth["hypothesis"], "refs": refs}] if truth["hypothesis"] else [],
            "next_steps": [{"code": truth["step"], "refs": refs}], "unresolved_questions": []}


def experiment_prompt(package, facts):
    operational = json.loads(grounded_prompt(package, facts))
    return json.dumps({
        "instruction": "Return JSON conforming to schema. Classify by the saved outcome. Cite RUN and all relevant source aliases. "
                       "Do not add prose, financial amounts or aliases outside the package.",
        "saved_outcome": operational["classification"],
        "evidence": operational["evidence"],
        "schema": GroundedSelection.model_json_schema(),
    }, separators=(",", ":"))


def score_response(raw, package, facts, truth, scores):
    try:
        parsed = parse_grounded(raw)
    except ValueError:
        record(scores, "schema_valid", False)
        record(scores, "accepted", False)
        record(scores, "hypothesis_correct_all_calls", False)
        return "invalid_schema"
    record(scores, "schema_valid", True)
    known = {item["ref"] for item in package["items"]}
    refs = [*parsed.summary_refs, *(ref for item in parsed.hypotheses + parsed.next_steps + parsed.unresolved_questions
                                   for ref in item.refs)]
    for ref in refs:
        record(scores, "citation_exists", ref in known)
    try:
        validate_grounded(raw, package, facts)
    except ValueError:
        record(scores, "accepted", False)
        record(scores, "hypothesis_correct_all_calls", False)
        return "unsupported_response"
    record(scores, "accepted", True)
    required = set(truth["required_refs"])
    actual = parsed.hypotheses
    correct = not actual if truth["hypothesis"] is None else (
        len(actual) == 1 and actual[0].code == truth["hypothesis"] and required <= set(actual[0].refs)
    )
    record(scores, "hypothesis_correct_all_calls", correct)
    record(scores, "next_step_grounded", parsed.next_steps[0].code == truth["step"]
           and required <= set(parsed.next_steps[0].refs))
    return "grounded" if correct else "insufficient_hypothesis_support"


def offline():
    scores = {key: [0, 0] for key in (
        "classification", "candidate_count", "incomplete_gate", "actual_values", "exact_amount",
        "currency", "fallback", "schema_valid", "accepted", "citation_exists", "hypothesis_correct_all_calls",
        "next_step_grounded", "adversarial_rejected", "source_redacted")}
    samples = []
    for _, package, truth in corpus():
        start = perf_counter()
        facts = deterministic_facts(package)
        status, report, _ = try_provider(SimpleNamespace(info={}), package, facts, False)
        samples.append((perf_counter() - start) * 1000)
        record(scores, "classification", facts["classification"] == truth["classification"])
        record(scores, "candidate_count", facts["settlement_candidates_in_package"] == truth["candidate_count"])
        record(scores, "incomplete_gate", bool(facts["missing_information"]) == truth["incomplete"])
        stored = next((item for item in package["items"] if item["ref"] == "RUN"), {})
        record(scores, "actual_values", (stored.get("actual_amount"), stored.get("actual_currency"))
               == (truth["actual_amount"], truth["actual_currency"]))
        record(scores, "fallback", status == "UNAVAILABLE" and report is None)
        for item in package["items"]:
            for key, value in item.get("fields", {}).items():
                record(scores, "currency" if key == "currency" else "exact_amount",
                       captured_fields(item["fields"]).get(key) == value)
        if truth["incomplete"]:
            continue
        prompt = experiment_prompt(package, facts)
        record(scores, "source_redacted", all(value not in prompt for value in (
            "SYNTHETIC-INJECTION", "SYNTHETIC-PAY", package["organization_id"])))
        answer = reference_answer(truth)
        score_response(json.dumps(answer), package, facts, truth, scores)
        for broken in (
            {**answer, "summary_refs": ["RUN", "E999"]},
            {**answer, "summary_refs": ["RUN", "RUN"]},
            {**answer, "hypotheses": [{"code": "verify_posting", "refs": ["E1"]}]},
            {**answer, "summary": "Confirmed fraud for 100 USD"},
        ):
            try:
                validate_grounded(json.dumps(broken), package, facts)
            except ValueError:
                record(scores, "adversarial_rejected", True)
            else:
                record(scores, "adversarial_rejected", False)
    return {"corpus": VERSION, "mode": "offline", "scores_pass_total": scores,
            "deterministic_latency": latency(samples), "live_calls": 0,
            "provider_status": "LIVE PROVIDER NOT EVALUATED", "cost_usd": "unmeasured"}


def live(args):
    key = os.getenv("GEMINI_API_KEY")
    if not (args.enable_live and os.getenv("ENABLE_LIVE_INVESTIGATION_EVAL") == "1" and key):
        return {"provider_status": "LIVE PROVIDER NOT EVALUATED", "live_calls": 0, "cost_usd": "unmeasured"}
    if not (args.model and 1 <= args.max_calls <= 12 and 1 <= args.token_budget <= 61_200):
        raise ValueError("Specify the model, 1–12 calls and a token budget up to 61,200.")
    ceiling, in_price, out_price = (Decimal(v) for v in (args.max_usd, args.input_usd_per_million, args.output_usd_per_million))
    if not all(value.is_finite() and value > 0 for value in (ceiling, in_price, out_price)):
        raise ValueError("Live mode requires positive finite budget and pricing inputs.")
    provider = BoundedGeminiProvider(key, args.model)
    scores = {key: [0, 0] for key in ("schema_valid", "accepted", "citation_exists",
                                     "hypothesis_correct_all_calls", "next_step_grounded")}
    calls, reserved_tokens = 0, 0
    reserved_usd = Decimal(0)
    measured_cost = Decimal(0)
    complete_usage = True
    samples, results, token_counts = [], Counter(), Counter()
    eligible = [case for case in corpus() if not case[2]["incomplete"]]
    # Cycle across outcomes before adding another currency profile.
    for _, package, truth in eligible:
        facts = deterministic_facts(package)
        prompt = experiment_prompt(package, facts)
        if not prompt.isascii() or len(prompt) > provider.MAX_PROMPT_BYTES:
            raise ValueError("Synthetic input exceeds the adapter budget.")
        # Conservative single-token-per-byte proxy, plus framing headroom.
        input_cap = provider.MAX_PROMPT_BYTES
        output_cap = provider.MAX_OUTPUT_TOKENS
        next_cost = (input_cap * in_price + output_cap * out_price) / 1_000_000
        if calls >= args.max_calls or reserved_tokens + input_cap + output_cap > args.token_budget or reserved_usd + next_cost > ceiling:
            break
        calls += 1
        reserved_tokens += input_cap + output_cap
        reserved_usd += next_cost
        start = perf_counter()
        try:
            raw, usage = provider.complete(prompt)
        except ProviderFailure as error:
            results[error.status] += 1
            record(scores, "schema_valid", False)
            record(scores, "accepted", False)
            record(scores, "hypothesis_correct_all_calls", False)
            complete_usage = False
            samples.append((perf_counter() - start) * 1000)
            if error.status == "RATE_LIMITED":
                break
            continue
        samples.append((perf_counter() - start) * 1000)
        results[score_response(raw, package, facts, truth, scores)] += 1
        token_counts.update(usage)
        if not {"promptTokenCount", "candidatesTokenCount", "totalTokenCount"} <= usage.keys():
            complete_usage = False
            break
        measured_cost += (usage["promptTokenCount"] * in_price + usage["candidatesTokenCount"] * out_price) / 1_000_000
        if (usage["promptTokenCount"] > input_cap or usage["candidatesTokenCount"] > output_cap
                or usage["totalTokenCount"] != usage["promptTokenCount"] + usage["candidatesTokenCount"]):
            results["usage_above_reservation"] += 1
            complete_usage = False
            break
    return {"corpus": VERSION, "mode": "live", "provider_status": "EXERCISED" if calls else "LIVE PROVIDER NOT EVALUATED",
            "provider": provider.name, "model": provider.model, "live_calls": calls, "scores_pass_total": scores,
            "wilson95_descriptive": {metric: wilson95(*scores[metric])
                                     for metric in ("schema_valid", "accepted", "hypothesis_correct_all_calls")},
            "outcomes": dict(results), "fallback_required_calls": calls - scores["accepted"][0],
            "latency": latency(samples), "observed_tokens": dict(token_counts),
            "cost_usd": str(measured_cost) if calls and complete_usage else "unmeasured",
            "reserved_cost_usd": str(reserved_usd), "reserved_tokens": reserved_tokens}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enable-live", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--token-budget", type=int, default=0)
    for option in ("max-usd", "input-usd-per-million", "output-usd-per-million"):
        parser.add_argument("--" + option, default="0")
    args = parser.parse_args()
    try:
        report = live(args) if args.enable_live else offline()
    except (ValueError, InvalidOperation, RuntimeError):
        parser.error("Invalid evaluation configuration or budget. See docs/ai-evaluation.md.")
    print(json.dumps(report, indent=2))
    return int(any(passed != total for passed, total in report.get("scores_pass_total", {}).values())
               and not args.enable_live)


if __name__ == "__main__":
    raise SystemExit(main())
