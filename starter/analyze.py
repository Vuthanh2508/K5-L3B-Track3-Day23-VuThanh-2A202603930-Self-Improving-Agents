import json
from dataclasses import dataclass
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
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows: list[dict] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or row.get("split") != "dev":
            raise SplitError(f"Expected dev split, got {row.get('split') if isinstance(row, dict) else type(row)}")
        rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size must be >= 1")
    for row in rows:
        if not isinstance(row, dict) or row.get("split") != "dev":
            raise SplitError(f"Expected dev split, got {row.get('split') if isinstance(row, dict) else type(row)}")

    grouped: dict[str, dict[str, object]] = {}
    for row in rows:
        if row.get("passed"):
            continue
        family = row.get("family")
        failed_tags = row.get("failed_tags") or []
        task_id = row.get("task_id")
        if not family or not failed_tags or not task_id:
            continue
        key = f"{family}:{failed_tags[0]}"
        bucket = grouped.setdefault(key, {"task_ids": [], "seen": set(), "evidence": []})
        seen: set[str] = bucket["seen"]  # type: ignore[assignment]
        if task_id in seen:
            continue
        seen.add(task_id)
        bucket["task_ids"].append(task_id)  # type: ignore[attr-defined]
        for event in row.get("events") or []:
            if isinstance(event, dict) and event.get("type") == "test_result":
                bucket["evidence"].append({"task_id": task_id, "split": "dev", "event": event})  # type: ignore[attr-defined]

    clusters = [
        Cluster(
            key=key,
            task_ids=bucket["task_ids"],  # type: ignore[arg-type]
            evidence=bucket["evidence"],  # type: ignore[arg-type]
            hypothesis="",
            split="dev",
        )
        for key, bucket in grouped.items()
        if len(bucket["task_ids"]) >= min_size and len(bucket["evidence"]) >= 2  # type: ignore[arg-type]
    ]
    clusters.sort(key=lambda c: (-len(c.task_ids), c.key))
    return clusters
