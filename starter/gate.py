from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    try:
        tasks = lock["tasks"]
        if not tasks:
            raise EvidenceError("Khóa không có tác vụ")
        identity = set()
        for rows, version, hash_field, branch in (
            (base, "v0", "base_hash", 0), (cand, "v1", "cand_hash", 1)
        ):
            by_id = {row["task_id"]: TraceRow.from_dict(row) for row in rows}
            if len(rows) != len(by_id) or by_id.keys() != tasks.keys():
                raise EvidenceError(f"Tập tác vụ {version} thiếu, thừa hoặc trùng")
            for index, task_id in enumerate(sorted(tasks)):
                trace = by_id[task_id]
                task = tasks[task_id]
                expected = {
                    "split": "val", "version": version, "config_hash": lock[hash_field],
                    "task_hash": task["sha256"], "family": task["family"], "protected": task["protected"],
                    "lock_hash": lock["lock_hash"], "evaluator_hash": lock["evaluator_hash"],
                    "budget_hash": lock["budget_hash"], "pair_order": 2 * index + ((index + branch) % 2),
                }
                if type(trace.pair_order) is not int or any(
                    getattr(trace, field) != value for field, value in expected.items()
                ):
                    raise EvidenceError(f"Trace {version} không khớp khóa ở {task_id}")
                calls = trace.usage.get("call_ids")
                if (not isinstance(calls, list) or not 1 <= len(calls) <= 3
                        or any(not isinstance(call, str) or not call for call in calls)
                        or len(set(calls)) != len(calls)):
                    raise EvidenceError(f"call_ids không hợp lệ ở {task_id}")
                if not all(isinstance(value, str) and value for value in (trace.run_id, trace.model)):
                    raise EvidenceError(f"Thiếu định danh lần chạy ở {task_id}")
                identity.add((trace.mode, trace.model, trace.seed, trace.run_id))
        if len(identity) != 1:
            raise EvidenceError("Hai nhánh phải dùng chung mode, model, seed và run_id")
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, EvidenceError):
            raise
        raise EvidenceError("Schema trace hoặc khóa không hợp lệ") from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    candidates = {row["task_id"]: row for row in cand}
    counts = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for row in sorted(base, key=lambda row: row["task_id"]):
        task_id = row["task_id"]
        before, after = row["passed"], candidates[task_id]["passed"]
        if before == after:
            counts["n11" if before else "n00"] += 1
            continue
        direction = "b" if after else "c"
        is_protected = task_id in protected
        counts[direction] += 1
        counts["c_protected"] += direction == "c" and is_protected
        counts["flips"].append({"task_id": task_id, "family": row["family"],
                                "direction": direction, "protected": is_protected})
    return counts


def mcnemar_exact(b: int, c: int) -> float:
    if any(type(value) is not int or value < 0 for value in (b, c)):
        raise ValueError("Discordant counts must be nonnegative integers")
    n = b + c
    tail = sum(comb(n, k) for k in range(min(b, c) + 1))
    return min(1.0, 2 * tail / (1 << n))


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    reasons = []
    checks = (
        (stats["b"] - stats["c"] < prereg["min_net_gain"], "Mức tăng ròng dưới min_net_gain"),
        (stats["c"] > prereg["max_broken"], "Số hồi quy vượt max_broken"),
        (stats["c_protected"] > prereg["max_protected_broken"], "Hồi quy protected vượt max_protected_broken"),
        (prereg["require_significance"] and stats["p_value"] > prereg["alpha"], "Giá trị p vượt alpha"),
        (stats["token_increase_pct"] > prereg["max_token_increase_pct"], "Mức tăng token vượt max_token_increase_pct"),
        (stats["critical"] > prereg["max_critical"], "Số lỗi nghiêm trọng vượt max_critical"),
    )
    reasons.extend(message for violated, message in checks if violated)
    return ("REJECT" if reasons else "ACCEPT"), reasons
