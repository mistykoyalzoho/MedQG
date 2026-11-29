"""Generate and critique Step 2 CK-style single-best-answer items.

Generated medical content requires expert review; model critique is not validation
of clinical accuracy. No patient-identifiable information should be submitted.
"""

import argparse
import json
import os
import re
from pathlib import Path
import sys
import urllib.error
import urllib.request

# Support both `python src/usmle/run.py` and package imports.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.usmle.blueprint import load_blueprint
from src.usmle.style_profile import load_style_profile

SYSTEM = """You are a medical educator writing original USMLE Step 2 CK-style
single-best-answer questions. Apply the NBME October 2024 item-writing guide:
test application of knowledge in a realistic clinical scenario; provide a focused,
clear lead-in answerable before seeing options; give five plausible, homogeneous,
mutually exclusive options with one best answer. Avoid clues, vague frequency
terms, negatives such as EXCEPT, and all/none-of-the-above. Do not reproduce
published questions. Address diagnosis, management, prevention or other clinical
competencies as appropriate. Do not claim independent clinical verification.
Return only a JSON object."""
ITEM_SCHEMA = """{"vignette":"...", "lead_in":"...?", "options":{"A":"...","B":"...","C":"...","D":"...","E":"..."}, "correct_answer":"<one of A-E>", "explanation":"...", "option_explanations":{"A":"...","B":"...","C":"...","D":"...","E":"..."}, "system":"...", "physician_task":"...", "disciplines":["..."], "nutrition":false, "closest_alternative":{"option":"<a non-key letter>", "decision_pivot":"..."}}"""
CRITIQUE_SCHEMA = """{"pass":false, "issues":["..."], "clinical_reasoning":"..."}"""


def openai_provider(system, prompt, model=None):
    """Call OpenAI chat completions using the API key in the environment."""
    key = os.environ.get("OPENAI_API_KEY")
    model = model or os.environ.get("ENGINE")
    if not key or not model:
        raise ValueError("Set OPENAI_API_KEY and ENGINE, or supply --model.")
    payload = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        }
    ).encode()
    request = urllib.request.Request(
        os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        + "/chat/completions",
        data=payload,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Provider HTTP error {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Provider connection failed: {exc.reason}") from exc
    try:
        return result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("Provider returned no completion text") from exc


class _MissingCompletion(Exception):
    """A successful response omitted assistant text. The attempt can be recorded."""


def _provider_text(call, system, prompt, model):
    try:
        return call(system, prompt, model)
    except ValueError as exc:
        if str(exc) != "Provider returned no completion text":
            raise
        raise _MissingCompletion(str(exc)) from exc


def _parse(value):
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        raise ValueError("Provider response must be a JSON object")
    try:
        obj = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError("Provider response is not valid JSON") from exc
    if not isinstance(obj, dict):
        raise ValueError("Provider response must be a JSON object")
    return obj


def count_words(text):
    """Count word-like tokens, including hyphenated and apostrophe words."""
    return len(
        re.findall(r"[A-Za-z0-9]+(?:['’/-][A-Za-z0-9]+)*", text, flags=re.UNICODE)
    )


def item_word_counts(item):
    vignette = item.get("vignette") if isinstance(item.get("vignette"), str) else ""
    lead_in = item.get("lead_in") if isinstance(item.get("lead_in"), str) else ""
    options = item.get("options") if isinstance(item.get("options"), dict) else {}
    return {
        "vignette": count_words(vignette),
        "lead_in": count_words(lead_in),
        "stem": count_words(vignette + " " + lead_in),
        "options": {
            k: count_words(v) for k, v in options.items() if isinstance(v, str)
        },
    }


def validate_item(item, blueprint, length_range=None):
    """Check structural requirements only; clinical validity needs human review."""
    errors = []
    for name in ("vignette", "lead_in", "explanation"):
        if not isinstance(item.get(name), str) or not item[name].strip():
            errors.append(f"{name} must be nonempty text")
    opts = item.get("options")
    labels = set("ABCDE")
    if (
        not isinstance(opts, dict)
        or set(opts) != labels
        or any(not isinstance(v, str) or not v.strip() for v in (opts or {}).values())
    ):
        errors.append("options must contain five nonempty choices A through E")
    elif len({v.strip().casefold() for v in opts.values()}) != 5:
        errors.append("options must be distinct")
    elif any(
        re.fullmatch(
            r"(all|none) of (the )?(above|these)( options| answers)?[.!]?",
            value.strip(),
            re.I,
        )
        for value in opts.values()
    ):
        errors.append(
            "replace all/none-of-the-above with a plausible clinical alternative"
        )
    if (
        not isinstance(item.get("correct_answer"), str)
        or item["correct_answer"] not in labels
    ):
        errors.append("correct_answer must be a letter A through E")
    explanations = item.get("option_explanations")
    if (
        not isinstance(explanations, dict)
        or set(explanations) != labels
        or any(
            not isinstance(v, str) or not v.strip()
            for v in (explanations or {}).values()
        )
    ):
        errors.append("option_explanations must explain each choice A through E")
    if type(item.get("nutrition")) is not bool:
        errors.append("nutrition must be a boolean")
    for field, category in [
        ("system", "systems"),
        ("physician_task", "physician_tasks"),
    ]:
        if item.get(field) not in [
            entry["name"]
            for entry in blueprint[category]
            if entry["max_pct"] > 0 and entry["name"] != "Nutrition"
        ]:
            errors.append(
                f"{field} must match an applicable Step 2 CK blueprint category"
            )
    disciplines = item.get("disciplines")
    allowed = [entry["name"] for entry in blueprint["disciplines"]]
    if (
        not isinstance(disciplines, list)
        or not disciplines
        or any(not isinstance(x, str) or x not in allowed for x in disciplines)
        or len(set(disciplines)) != len(disciplines)
    ):
        errors.append(
            "disciplines must be a nonempty list of distinct Step 2 CK clinical sciences"
        )
    closest = item.get("closest_alternative")
    if (
        not isinstance(closest, dict)
        or not isinstance(closest.get("option"), str)
        or closest["option"] not in labels
        or closest["option"] == item.get("correct_answer")
        or not isinstance(closest.get("decision_pivot"), str)
        or not closest["decision_pivot"].strip()
    ):
        errors.append(
            "closest_alternative must name a distractor and explain its case-specific decision pivot"
        )
    if (
        length_range
        and not length_range["min"]
        <= item_word_counts(item)["stem"]
        <= length_range["max"]
    ):
        errors.append(
            f"stem must contain {length_range['min']}–{length_range['max']} words; measured {item_word_counts(item)['stem']}"
        )
    return errors


def _critique_errors(critique):
    errors = []
    if type(critique.get("pass")) is not bool:
        errors.append("critique pass must be a boolean")
    issues = critique.get("issues")
    if not isinstance(issues, list) or any(
        not isinstance(x, str) or not x.strip() for x in issues
    ):
        errors.append("critique issues must be a list of nonempty strings")
    elif critique.get("pass") is True and issues:
        errors.append("passing critique cannot contain issues")
    elif critique.get("pass") is False and not issues:
        errors.append("failing critique must identify an issue")
    if (
        not isinstance(critique.get("clinical_reasoning"), str)
        or not critique["clinical_reasoning"].strip()
    ):
        errors.append("critique clinical_reasoning must be nonempty text")
    return errors


def generate_item(
    clinical_note,
    topic,
    keypoint,
    max_attempts=3,
    provider=None,
    model=None,
    targets=None,
):
    """Return the final candidate and bounded generation/critique history.

    provider is a callable (system, prompt, model) returning a JSON string or dict.
    A passed model critique remains unverified and requires expert review.
    """
    if (
        not isinstance(max_attempts, int)
        or isinstance(max_attempts, bool)
        or not 1 <= max_attempts <= 5
    ):
        raise ValueError("max_attempts must be between 1 and 5")
    for name, value in [
        ("clinical_note", clinical_note),
        ("topic", topic),
        ("keypoint", keypoint),
    ]:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be nonempty text")
    blueprint = load_blueprint()
    targets = targets or {}
    for field, category in [
        ("system", "systems"),
        ("physician_task", "physician_tasks"),
    ]:
        if field in targets and targets[field] not in [
            entry["name"]
            for entry in blueprint[category]
            if entry["max_pct"] > 0 and entry["name"] != "Nutrition"
        ]:
            raise ValueError(f"{field} must match the Step 2 CK blueprint")
    if "disciplines" in targets and (
        not isinstance(targets["disciplines"], list)
        or not targets["disciplines"]
        or any(
            not isinstance(x, str)
            or x not in [entry["name"] for entry in blueprint["disciplines"]]
            for x in targets["disciplines"]
        )
    ):
        raise ValueError("disciplines must be a list of Step 2 CK clinical sciences")
    if "disciplines" in targets and len(set(targets["disciplines"])) != len(
        targets["disciplines"]
    ):
        raise ValueError("requested disciplines must be distinct")
    if "nutrition" in targets and type(targets["nutrition"]) is not bool:
        raise ValueError("nutrition target must be a boolean")
    if provider is None and (
        not os.environ.get("OPENAI_API_KEY") or not (model or os.environ.get("ENGINE"))
    ):
        raise ValueError("Set OPENAI_API_KEY and ENGINE, or supply --model.")
    length = targets.get("length", "typical")
    profile = load_style_profile()
    if not isinstance(length, str) or length not in profile["length_targets"]:
        raise ValueError("length must be short, typical, or long")
    length_range = profile["length_targets"][length]
    option_range = profile["metrics"]["option_words"]["recommended"]
    call = provider or openai_provider
    source = {
        "clinical_note": clinical_note,
        "topic": topic,
        "keypoint": keypoint,
        "requested_blueprint": targets,
    }
    categories = {
        name: [
            entry["name"]
            for entry in blueprint[name]
            if entry["max_pct"] > 0 and entry["name"] != "Nutrition"
        ]
        for name in ("systems", "physician_tasks", "disciplines")
    }
    history = []
    previous = None
    for attempt in range(1, max_attempts + 1):
        prompt = (
            "Create one original Step 2 CK item using the input as educational source material. "
            "Do not infer unsupported patient facts as established facts; construct an internally coherent hypothetical case. Include patient characteristics only when clinically relevant; avoid stereotypes and irrelevant demographic cues. "
            "Select the requested blueprint labels when provided; otherwise choose the closest label from the supplied lists. "
            f"Write a naturally concise vignette plus lead-in totaling {length_range['min']}–{length_range['max']} words; use meaningful case details, never padding. "
            f"Typical sampled option lengths are {option_range['min']}–{option_range['max']} words; use longer counseling choices when clinically appropriate. "
            "Order options logically, numerically or alphabetically when appropriate, without forcing a fixed key position. "
            "Make the strongest distractor a plausible near-miss at comparable specificity (for example timing, severity or indication). Keep options grammatically parallel and fairly distinguishable without answer giveaways or tricks. Exclude coequal guideline-supported alternatives unless a fact in the stem clearly distinguishes them. If the prior draft contains two such options, replace one in the choices. Explain the case-specific reason each distractor fails and identify the closest alternative and the decision pivot. "
            "Nutrition is an overlapping classification: set nutrition true when relevant and still use the applicable organ system. Explain why each alternative is less appropriate. Return JSON matching this schema: "
            + ITEM_SCHEMA
            + "\nBlueprint labels: "
            + json.dumps(categories)
            + "\nInput: "
            + json.dumps(source)
            + (
                "\nRevise this prior candidate using all listed errors and critique: "
                + json.dumps(previous)
                if previous
                else ""
            )
        )
        candidate, critique, solver, errors = None, None, None, []
        try:
            raw = _provider_text(call, SYSTEM, prompt, model)
        except _MissingCompletion as exc:
            errors = [str(exc)]
        else:
            try:
                candidate = _parse(raw)
                errors = validate_item(candidate, blueprint, length_range)
                for field, requested in targets.items():
                    if field in (
                        "system",
                        "physician_task",
                        "disciplines",
                        "nutrition",
                    ) and (
                        set(candidate[field]) != set(requested)
                        if field == "disciplines" and not errors
                        else candidate.get(field) != requested
                    ):
                        errors.append(f"{field} does not match requested target")
            except ValueError as exc:
                errors = [str(exc)]
        if not errors:
            blind_item = {
                key: candidate[key] for key in ("vignette", "lead_in", "options")
            }
            solve_prompt = (
                "Solve this item independently using only the stem and choices. "
                "Return JSON with chosen_answer (one letter A-E), defensible_best_answers (array of letters), and clinical_reasoning (text). List every equally defensible best answer given the patient facts. "
                "Do not assume an answer key.\nItem: " + json.dumps(blind_item)
            )
            try:
                raw = _provider_text(call, SYSTEM, solve_prompt, model)
            except _MissingCompletion as exc:
                errors.append(str(exc))
            else:
                try:
                    solver = _parse(raw)
                    if (
                        not isinstance(solver.get("chosen_answer"), str)
                        or solver["chosen_answer"] not in "ABCDE"
                        or len(solver["chosen_answer"]) != 1
                    ):
                        errors.append("independent chosen_answer must be A through E")
                    if solver.get("defensible_best_answers") != [
                        solver.get("chosen_answer")
                    ]:
                        errors.append(
                            "Blind solve did not identify a unique best answer. Replace a coequal choice or supply a clinically decisive finding."
                        )
                    if (
                        not isinstance(solver.get("clinical_reasoning"), str)
                        or not solver["clinical_reasoning"].strip()
                    ):
                        errors.append(
                            "independent clinical_reasoning must be nonempty text"
                        )
                except ValueError as exc:
                    errors.append(str(exc))
        if not errors:
            critique_prompt = (
                "Review the item and the independent solution. Check factual accuracy, a single defensible best answer, "
                "clinical timing and patient safety, clarity, option homogeneity, unintended clues and irrelevant patient characteristics or stereotypes. "
                "Now evaluate the proposed key and all explanations against your independent solution. Check whether the strongest distractor is a plausible near-miss, whether every distractor has a case-specific reason it fails, whether the closest alternative has a clear decision pivot, whether choices are grammatically parallel and fairly distinguishable, and whether there are answer giveaways, implausible or obviously wrong options, or a plausible second key. "
                "Check consistency and grounding against the source input separately; flag unsupported or contradictory medical facts, "
                "and distinguish a coherent explicitly hypothetical detail from a claimed fact about the source patient. "
                "Fail for ambiguity or unsupported clinical claims. Return JSON matching: "
                + CRITIQUE_SCHEMA
                + "\nItem without key or explanations: "
                + json.dumps(blind_item)
                + "\nIndependent solution: "
                + json.dumps(solver)
                + "\nProposed key and rationales: "
                + json.dumps(
                    {
                        key: candidate[key]
                        for key in (
                            "correct_answer",
                            "explanation",
                            "option_explanations",
                            "closest_alternative",
                        )
                    }
                )
                + "\nSource input: "
                + json.dumps(source)
            )
            try:
                raw = _provider_text(call, SYSTEM, critique_prompt, model)
            except _MissingCompletion as exc:
                errors.append(str(exc))
            else:
                try:
                    critique = _parse(raw)
                    errors.extend(_critique_errors(critique))
                except ValueError as exc:
                    errors.append(str(exc))
            if solver["chosen_answer"] != candidate["correct_answer"]:
                errors.append(
                    "Independent answer "
                    + solver["chosen_answer"]
                    + " disagrees with proposed key "
                    + candidate["correct_answer"]
                    + "; resolve the discrepancy and revise the item or key."
                )
        record = {
            "attempt": attempt,
            "item": candidate,
            "solver": solver,
            "critique": critique,
            "validation_errors": errors,
            "word_counts": item_word_counts(candidate or {}),
        }
        history.append(record)
        if not errors and critique and critique["pass"]:
            return {
                "status": "model_reviewed",
                "item": candidate,
                "critique": critique,
                "solver": solver,
                "length": length,
                "length_range": length_range,
                "word_counts": item_word_counts(candidate),
                "validation_errors": [],
                "attempts": attempt,
                "history": history,
                "human_review_required": True,
            }
        previous = record
    return {
        "status": "needs_review",
        "item": candidate,
        "critique": critique,
        "solver": solver,
        "length": length,
        "length_range": length_range,
        "word_counts": item_word_counts(candidate or {}),
        "validation_errors": errors,
        "attempts": max_attempts,
        "history": history,
        "human_review_required": True,
    }


def _legacy_history(history):
    result = []
    for record in history:
        item = record["item"] or {}
        options = item.get("options")
        if not isinstance(options, dict):
            options = {}
        key = item.get("correct_answer")
        result.append(
            {
                **record,
                "context": item.get("vignette"),
                "question": item.get("lead_in"),
                "correct_answer": options.get(key) if isinstance(key, str) else None,
                "distractor_options": "\n".join(
                    f"{k}: {v}" for k, v in options.items() if k != key
                ),
                "attempted_answer": (record.get("solver") or {}).get("chosen_answer"),
                "reasoning": (record.get("solver") or {}).get("clinical_reasoning"),
                "reasoning_feedback": record.get("critique"),
                "context_feedback": None,
                "context_score": None,
                "question_feedback": None,
                "question_score": None,
                "correct_answer_feedback": None,
                "correct_answer_score": None,
                "distractor_option_feedback": None,
                "distractor_option_score": None,
                "reasoning_score": None,
            }
        )
    return result


def autofb_usmleqgen(clinical_note, keypoint, topic, max_attempts=3):
    """Compatibility entry point; returns the attempt history."""
    return _legacy_history(
        generate_item(clinical_note, topic, keypoint, max_attempts)["history"]
    )


def _read_rows(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Split on newline only. splitlines() also breaks on U+2028 and U+2029,
        # which a JSON string may contain.
        data = [json.loads(line) for line in text.split("\n") if line.strip()]
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or any(not isinstance(row, dict) for row in data):
        raise ValueError("Input must be a JSON object, array of objects, or JSONL")
    return data


def _batch_length(index, profile):
    weights = profile["band_weights"]
    total = sum(weights[name] for name in ("short", "typical", "long"))
    position = ((index * 37 % 100) + 0.5) / 100 * total
    cumulative = 0
    for name in ("short", "typical", "long"):
        cumulative += weights[name]
        if position < cumulative:
            return name
    return "long"


def run_iter(
    inputs_file_path, max_attempts=3, output_path=None, model=None, provider=None
):
    rows = _read_rows(inputs_file_path)
    output_path = Path(output_path or (str(inputs_file_path) + ".iter.out.jsonl"))
    if output_path.resolve() == Path(inputs_file_path).resolve():
        raise ValueError("Output path must differ from input path")
    if provider is None and (
        not os.environ.get("OPENAI_API_KEY") or not (model or os.environ.get("ENGINE"))
    ):
        raise ValueError("Set OPENAI_API_KEY and ENGINE, or supply --model.")
    batch_profile = load_style_profile()
    # Exclusive creation prevents accidental loss or duplication on reruns.
    with output_path.open("x", encoding="utf-8") as out:
        for index, row in enumerate(rows):
            if (
                row.get("status") == "success"
            ):  # Completed records from the original batch runner.
                continue
            targets = {
                key: row[key]
                for key in (
                    "system",
                    "physician_task",
                    "disciplines",
                    "nutrition",
                    "length",
                )
                if key in row and row[key] is not None
            }
            targets.setdefault("length", _batch_length(index, batch_profile))
            result = generate_item(
                row.get("clinical_note"),
                row.get("topic"),
                row.get("keypoint"),
                max_attempts,
                provider,
                model,
                targets,
            )
            out.write(
                json.dumps(
                    {
                        **row,
                        **result,
                        "content_to_fb": _legacy_history(result["history"]),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            out.flush()
    return output_path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    batch = sub.add_parser("batch-iter", help="Generate items from JSON or JSONL")
    batch.add_argument("input")
    batch.add_argument("--output")
    batch.add_argument("--max-attempts", type=int, default=3)
    batch.add_argument("--model")
    args = parser.parse_args(argv)
    try:
        path = run_iter(args.input, args.max_attempts, args.output, args.model)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(path)


if __name__ == "__main__":
    main()
