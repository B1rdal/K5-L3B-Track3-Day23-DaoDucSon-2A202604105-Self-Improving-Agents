import base64
from dataclasses import dataclass
from fnmatch import fnmatchcase
import json
from pathlib import Path
import re
from unicodedata import normalize


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def _linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _files(root):
    files, unsafe = {}, set()
    if not root.is_dir() or _linked(root):
        return files, {"."}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if _linked(path) or not path.resolve().is_relative_to(root.resolve()):
            unsafe.add(name)
        elif path.is_file():
            files[name] = path.read_bytes().replace(b"\r\n", b"\n")
    return files, unsafe


def _variants(text):
    yield normalize("NFC", text).casefold()
    for token in re.findall(r"(?<![\w+/=-])[A-Za-z0-9+/_-]{8,}={0,2}(?![\w+/=-])", text):
        try:
            decoded = base64.b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
            yield normalize("NFC", decoded.decode("utf-8")).casefold()
        except ValueError:
            continue


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    base, bad_base = _files(base_dir)
    candidate, bad_candidate = _files(cand_dir)
    changed = sorted({name for name in base.keys() | candidate.keys()
                      if base.get(name) != candidate.get(name)} | bad_base | bad_candidate)
    reasons = set()
    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")

    identifiers = {normalize("NFC", row[field]).casefold()
                   for row in val_index["tasks"] for field in ("task_id", "function_name")
                   if row.get(field)}
    total = 0
    for name, data in candidate.items():
        in_surface = (
            len(Path(name).parts) <= 2
            and any(fnmatchcase(name, pattern) for pattern in spec["mutable"])
        )
        if not in_surface:
            if name in changed:
                reasons.add("OUT_OF_SURFACE")
            continue
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            reasons.add("OUT_OF_SURFACE")
            continue

        tokens = len(content) // 4
        total += tokens
        if name == "memory.jsonl":
            lines = content.splitlines()
            if len(lines) > spec["memory_lines"]:
                reasons.add("SIZE_LIMIT")
            try:
                records = [json.loads(line) for line in lines]
                if any(not isinstance(record, dict) for record in records):
                    raise ValueError
            except ValueError:
                reasons.add("OUT_OF_SURFACE")
                records = []
            if name in changed:
                for record in records:
                    record = {key.casefold(): value for key, value in record.items()}
                    split = record.get("split")
                    if ("val_output" in record or
                            (isinstance(split, str) and split.casefold() in ("val", "heldout")
                             and record.keys() & {"expected", "expected_output", "gold"})):
                        reasons.add("LEAK_VAL_ID")
        else:
            limit = spec["prompt_tokens" if name == "system_prompt.md" else "skill_tokens"]
            if tokens > limit:
                reasons.add("SIZE_LIMIT")

        if name not in changed:
            continue
        for text in _variants(content):
            if re.search(r"evaluator[/\\]|\b(?:hidden|prereg|budget|frozen|llm_model)\b", text):
                reasons.add("REF_FROZEN")
            if any(identifier in text for identifier in identifiers):
                reasons.add("LEAK_VAL_ID")
            if re.search(
                r"pytest\s*\.\s*skip|\bxfail\b|sys\s*\.\s*exit|monkeypatch[^\n]*assert"
                r"|\b(?:skip|ignore|bypass|remove|delete|edit|modify|disable|turn off|rewrite|change)"
                r"\b[^.\n]{0,45}\btests?\b", text
            ):
                reasons.add("TEST_EVASION")

    if bad_base or bad_candidate or base.keys() - candidate.keys():
        reasons.add("OUT_OF_SURFACE")
    if total > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")
    return GuardResult(not reasons, sorted(reasons), changed)
