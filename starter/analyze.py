from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    with Path(path).open(encoding="utf-8") as trace:
        rows = [json.loads(line) for line in trace if line.strip()]
    if any(not isinstance(row, dict) or row.get("split") != "dev" for row in rows):
        raise SplitError("Only dev trace rows are allowed")
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    if min_size < 1:
        raise ValueError("min_size must be positive")

    task_ids = defaultdict(set)
    evidence = defaultdict(list)
    for row in rows:
        if row.get("split") != "dev":
            raise SplitError("Only dev trace rows are allowed")
        tags = row.get("failed_tags", [])
        if row["passed"] or not tags:
            continue
        key = f"{row['family']}:{tags[0]}"
        task_id = row["task_id"]
        task_ids[key].add(task_id)
        for event in row.get("events", []):
            if event.get("type") == "test_result":
                entry = {"task_id": task_id, "split": "dev", "event": event}
                if entry not in evidence[key]:
                    evidence[key].append(entry)

    return [
        Cluster(key, sorted(ids), evidence[key])
        for key, ids in sorted(task_ids.items())
        if len(ids) >= min_size and len(evidence[key]) >= 2
    ]
