from dataclasses import asdict
import json
from pathlib import Path
import shutil

from harness.contracts import atomic_text
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    if any(cluster.get("split") != "dev" for cluster in clusters):
        raise ValueError("Only dev clusters are allowed")

    fields = ("suite", "passed", "attempt", "failed_tags")
    cards = []
    for cluster in clusters[:max(0, min(3, max_cards))]:
        events = []
        for entry in cluster["evidence"]:
            if entry.get("split") != "dev":
                raise ValueError("Only dev evidence is allowed")
            event = entry["event"]
            events.append({key: event[key] for key in fields if key in event})
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})

    paths = [config_dir / "system_prompt.md", config_dir / "memory.jsonl"]
    paths.extend(sorted((config_dir / "skills").glob("*.md")))
    config = {path.relative_to(config_dir).as_posix(): path.read_text(encoding="utf-8")
              for path in paths if path.is_file() and not path.is_symlink()}
    return [
        {"role": "system", "content": (
            "Propose one configuration change based on the dev evidence. Return one JSON object with "
            "change_type, target_file, content, target_cluster, hypothesis, predicted_delta_pp, "
            "and predicted_token_change_pct. Allowed change types are edit_prompt, add_skill, and add_memory."
        )},
        {"role": "user", "content": json.dumps({"split": "dev", "cards": cards, "config": config},
                                              ensure_ascii=False, sort_keys=True)},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    proposal = parse_proposal(json.dumps(asdict(proposal)))
    if out_dir.exists() or out_dir.is_symlink() or out_dir.resolve().is_relative_to(base_dir.resolve()):
        raise ValueError("Candidate destination must be new and outside the baseline")
    target = base_dir / proposal.target_file
    if target.is_symlink() or not target.resolve().is_relative_to(base_dir.resolve()):
        raise ValueError("Invalid configuration path")
    if target.exists() and proposal.change_type == "add_skill":
        raise ValueError("Skill already exists")

    before = target.read_text(encoding="utf-8") if target.exists() else ""
    content = proposal.content.rstrip()
    if proposal.change_type == "add_memory":
        after = (before.rstrip("\n") + "\n" if before else "") + content.strip() + "\n"
    else:
        after = content + "\n"
    if not content or before == after:
        raise ValueError("Candidate must make a nonempty change")

    shutil.copytree(base_dir, out_dir, symlinks=True)
    try:
        atomic_text(out_dir / proposal.target_file, after)
        write_candidate_record(out_dir, proposal, before, after)
    except OSError:
        shutil.rmtree(out_dir)
        raise
    return out_dir
