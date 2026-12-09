from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools.lock import candidate_path, verify


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    if approve is not True or version != "v1":
        raise ReleaseBlocked("Cần duyệt rõ ràng cho v1")
    workspace = lock.parent.parent
    registry = workspace / "versions"
    final = registry / version
    try:
        locked = verify(workspace, lock)
        report = read_json(gate_report)
        expected = {"decision": "ACCEPT", "exit_code": 0, "lock_hash": file_hash(lock),
                    "cand_hash": locked["cand_hash"], "prereg_hash": locked["prereg_hash"]}
        if any(report.get(key) != value for key, value in expected.items()):
            raise ReleaseBlocked("Gate không chấp nhận ứng viên đã khóa")
        source = candidate_path(workspace, locked["candidate"])
        with TemporaryDirectory(dir=registry) as directory:
            staged = Path(directory) / version
            shutil.copytree(source, staged)
            state = read_json(staged / "state.json")
            state["memory_sha256"] = file_hash(staged / "memory.jsonl")
            write_json(staged / "state.json", state)
            checksum = tree_hash(staged)
            write_json(staged.parent / f"{version}.sha256.json", {"snapshot_hash": checksum})
            snapshot(staged.parent, version)
            outcome = smoke(staged, workspace)
            if outcome != {"passed": 3, "total": 3}:
                raise ReleaseBlocked("Smoke không đạt 3/3")
            if verify(workspace, lock) != locked or file_hash(lock) != expected["lock_hash"]:
                raise ReleaseBlocked("Khóa đã đổi trong lúc chạy smoke")
            if final.exists() or final.is_symlink():
                if final.is_symlink() or not final.is_dir() or tree_hash(final) != checksum:
                    raise ReleaseBlocked("Snapshot v1 đã tồn tại với checksum khác")
            else:
                staged.rename(final)
            write_json(registry / f"{version}.sha256.json", {"snapshot_hash": checksum})
            atomic_text(registry / "ACTIVE", version + "\n")
    except (OSError, AttributeError, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, ReleaseBlocked):
            raise
        raise ReleaseBlocked("Không thể phát hành snapshot") from exc
    return {"active": version, "smoke": smoke_label(outcome), "snapshot_hash": checksum}


def rollback(to: str, registry_dir: Path) -> dict:
    try:
        path, state = snapshot(registry_dir, to)
        outcome = smoke(path)
        if outcome != {"passed": 3, "total": 3}:
            raise ReleaseBlocked("Smoke không đạt 3/3")
        _, confirmed = snapshot(registry_dir, to)
        if state != confirmed:
            raise ReleaseBlocked("State đã đổi trong lúc chạy smoke")
        checksum = file_hash(path / "state.json")
        active = registry_dir / "ACTIVE"
        if active.read_text(encoding="utf-8").strip() != to:
            atomic_text(active, to + "\n")
    except (OSError, ValueError) as exc:
        if isinstance(exc, ReleaseBlocked):
            raise
        raise ReleaseBlocked("Không thể khôi phục snapshot") from exc
    return {"active": to, "smoke": smoke_label(outcome), "state_restored": True,
            "state_sha256": checksum, "memory_sha256": state["memory_sha256"]}
