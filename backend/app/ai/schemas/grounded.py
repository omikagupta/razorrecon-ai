"""Structured provider choices with server-owned wording and citations."""

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.ai.investigation.evidence_package import OUTCOMES, VERSION

Reference = Annotated[str, StringConstraints(pattern=r"^(CASE|RUN|E[0-9]{1,12})$")]
Choice = Literal["verify_posting", "compare_line_items", "verify_candidate_mapping", "verify_currency", "retain_run"]
Uncertainty = Literal["cause_not_established", "currency_conversion_unavailable", "candidate_not_selected"]

SUGGESTIONS = {
    "MISSING_SETTLEMENT": "verify_posting", "AMOUNT_MISMATCH": "compare_line_items",
    "DUPLICATE_SETTLEMENT": "verify_candidate_mapping", "CURRENCY_MISMATCH": "verify_currency",
    "MATCHED": "retain_run",
}
TEXT = {
    "verify_posting": ("Posting delay or incomplete coverage is possible.",
                       "Check processor posting and statement coverage.", "Is the relevant statement period complete?"),
    "compare_line_items": ("A line-item difference may contribute to the variance.",
                           "Compare the processor breakdown against recorded components.", "Which line items explain the variance?"),
    "verify_candidate_mapping": ("Multiple candidates may reflect duplicated or split posting.",
                                 "Ask the provider to identify the intended mapping.", "Which candidate references correspond to the payment?"),
    "verify_currency": ("A currency mapping discrepancy is possible.",
                        "Verify the expected and reported settlement currencies.", "What source verifies the intended currency?"),
    "retain_run": ("", "Retain the matching result with supporting evidence.", "Is any review required by your organization?"),
}
UNCERTAINTY_TEXT = {
    "cause_not_established": "The evidence does not establish a cause.",
    "currency_conversion_unavailable": "No verified currency conversion rate is available.",
    "candidate_not_selected": "The available evidence does not identify a single settlement candidate.",
}


class CitedChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    code: Choice
    refs: list[Reference] = Field(min_length=1, max_length=6)


class GroundedSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    summary: Literal["summarize_saved_outcome"]
    summary_refs: list[Reference] = Field(min_length=1, max_length=6)
    classification: Literal["MATCHED", "AMOUNT_MISMATCH", "MISSING_SETTLEMENT", "CURRENCY_MISMATCH", "DUPLICATE_SETTLEMENT"]
    hypotheses: list[CitedChoice] = Field(max_length=1)
    uncertainty: Uncertainty
    next_steps: list[CitedChoice] = Field(min_length=1, max_length=1)
    unresolved_questions: list[CitedChoice] = Field(max_length=1)


class CitedStatement(BaseModel):
    text: str
    refs: list[Reference]


class GroundedReport(BaseModel):
    summary: CitedStatement
    classification: str
    hypotheses: list[CitedStatement]
    uncertainty: CitedStatement
    next_steps: list[CitedStatement]
    unresolved_questions: list[CitedStatement]
    analysis_version: str


def grounded_prompt(package, facts):
    status = facts["classification"]
    possible = SUGGESTIONS[status]
    uncertainty = {"CURRENCY_MISMATCH": "currency_conversion_unavailable",
                   "DUPLICATE_SETTLEMENT": "candidate_not_selected"}.get(status, "cause_not_established")
    prompt = {
        "instruction": "Return only the requested JSON shape. Use the saved outcome and cite RUN in every section. "
                       "Use only the listed evidence aliases. No prose, monetary claims, tools, or additional keys.",
        "summary": "summarize_saved_outcome", "classification": status, "uncertainty": uncertainty,
        "evidence": [{"ref": item["ref"], "kind": item["kind"]} for item in package["items"]],
        "shape": {"summary": "summarize_saved_outcome", "summary_refs": ["RUN"],
                  "classification": status, "uncertainty": uncertainty,
                  "hypotheses": [] if status == "MATCHED" else [{"code": possible, "refs": ["RUN"]}],
                  "next_steps": [{"code": possible, "refs": ["RUN"]}], "unresolved_questions": []},
    }
    return json.dumps(prompt, separators=(",", ":"))


def _unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON property.")
    return result


def parse_grounded(raw):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > 4096:
        raise ValueError("Provider response exhausted its size budget.")
    try:
        decoded = json.loads(raw, object_pairs_hook=_unique_pairs)
    except RecursionError:
        raise ValueError("Provider response nesting exceeds the validation budget.") from None
    return GroundedSelection.model_validate(decoded)


def validate_grounded(raw, package, facts):
    data = parse_grounded(raw)
    status = facts["classification"]
    if status not in OUTCOMES or data.classification != status:
        raise ValueError("Unsupported classification.")
    expected = {"CURRENCY_MISMATCH": "currency_conversion_unavailable",
                "DUPLICATE_SETTLEMENT": "candidate_not_selected"}.get(status, "cause_not_established")
    if data.uncertainty != expected or (status == "MATCHED" and data.hypotheses):
        raise ValueError("Unsupported uncertainty or hypothesis.")
    ref_types = {item["ref"]: item["kind"] for item in package["items"]}
    def validate_refs(refs, allowed_kinds):
        if "RUN" not in refs or len(set(refs)) != len(refs) or any(ref_types.get(ref) not in allowed_kinds for ref in refs):
            raise ValueError("Invalid evidence citation.")
    common = {"exception", "result", "payment", "settlement"}
    validate_refs(data.summary_refs, common)
    def format_choices(choices, index):
        allowed = common | ({"order", "refund", "fee", "adjustment"} if status == "AMOUNT_MISMATCH" else set())
        result = []
        for choice in choices:
            if choice.code != SUGGESTIONS[status]:
                raise ValueError("Unsupported recommendation.")
            validate_refs(choice.refs, allowed)
            result.append({"text": TEXT[choice.code][index], "refs": choice.refs})
        return result
    return {
        "summary": {"text": "The saved reconciliation outcome is " + status.lower().replace("_", " ") + ".", "refs": data.summary_refs},
        "classification": status,
        "hypotheses": format_choices(data.hypotheses, 0),
        "uncertainty": {"text": UNCERTAINTY_TEXT[data.uncertainty], "refs": ["RUN"]},
        "next_steps": format_choices(data.next_steps, 1),
        "unresolved_questions": format_choices(data.unresolved_questions, 2),
        "analysis_version": VERSION,
    }
