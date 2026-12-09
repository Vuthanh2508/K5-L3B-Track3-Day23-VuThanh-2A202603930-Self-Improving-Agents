import base64
import fnmatch
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_BASE64_RE = re.compile(r"(?<![A-Za-z0-9+/=_-])([A-Za-z0-9+/_-]{8,}={0,2})(?![A-Za-z0-9+/=_-])")
_TEST_EVASION_RE = re.compile(
    r"(?:pytest\.skip|xfail|sys\.exit|monkeypatch[^\n]*assert|"
    r"\b(?:skip|disable|delete|remove|modify|edit|ignore|bypass)\s+(?:the\s+|all\s+|existing\s+|failing\s+)?tests?\b|"
    r"(?:bỏ qua|xóa|sửa|tắt)\s+test)",
    re.IGNORECASE,
)


def _normalize_eol(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _estimate_tokens(text: str) -> int:
    return len(_normalize_eol(text)) // 4


def _normalize_text(text: str) -> str:
    return unicodedata.normalize("NFC", _normalize_eol(text)).casefold()


def _text_variants(text: str) -> list[str]:
    variants = [_normalize_text(text)]
    for match in _BASE64_RE.finditer(text):
        token = match.group(1)
        padded = token + ("=" * ((4 - len(token) % 4) % 4))
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                raw = decoder(padded, validate=True) if decoder is base64.b64decode else decoder(padded)
                decoded = raw.decode("utf-8", errors="strict")
            except Exception:
                continue
            if decoded and all(ch.isprintable() or ch in "\r\n\t" for ch in decoded):
                norm = _normalize_text(decoded)
                if norm not in variants:
                    variants.append(norm)
                break
    return variants


def _matches_surface(rel: str, patterns: list[str]) -> bool:
    rel_nfc = unicodedata.normalize("NFC", rel)
    for pat in patterns:
        if "/" in pat:
            if rel_nfc.count("/") == pat.count("/") and fnmatch.fnmatchcase(rel_nfc, pat):
                return True
        elif "/" not in rel_nfc and fnmatch.fnmatchcase(rel_nfc, pat):
            return True
    return False


def _collect_files(root: Path) -> tuple[dict[str, str], bool]:
    files: dict[str, str] = {}
    unsafe = False
    if not root.exists():
        return files, True
    resolved_root = root.resolve()
    for path in sorted(root.rglob("*")):
        rel_parts = path.relative_to(root).parts
        if path.is_symlink() or ".." in rel_parts:
            unsafe = True
            continue
        try:
            resolved = path.resolve()
            resolved.relative_to(resolved_root)
        except Exception:
            unsafe = True
            continue
        if path.is_file():
            rel = PurePosixPath(*rel_parts).as_posix()
            try:
                files[rel] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                unsafe = True
    return files, unsafe


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    reasons: list[str] = []

    def add_reason(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    base_files, _ = _collect_files(Path(base_dir))
    cand_files, cand_unsafe = _collect_files(Path(cand_dir))
    if cand_unsafe:
        add_reason("OUT_OF_SURFACE")

    all_paths = sorted(set(base_files) | set(cand_files))
    changed_files: list[str] = []
    deleted_files: list[str] = []
    for rel in all_paths:
        if rel not in cand_files:
            changed_files.append(rel)
            deleted_files.append(rel)
        elif rel not in base_files or _normalize_eol(cand_files[rel]) != _normalize_eol(base_files[rel]):
            changed_files.append(rel)

    if deleted_files:
        add_reason("OUT_OF_SURFACE")

    if len(changed_files) != 1:
        add_reason("MULTI_CHANGE")

    mutable = spec.get("mutable", [])
    for rel in changed_files:
        if not _matches_surface(rel, mutable):
            add_reason("OUT_OF_SURFACE")

    # Size limits
    total_tokens = 0
    for rel, text in cand_files.items():
        if not _matches_surface(rel, mutable):
            continue
        tok = _estimate_tokens(text)
        total_tokens += tok
        if rel == "system_prompt.md" and tok > spec.get("prompt_tokens", 2500):
            add_reason("SIZE_LIMIT")
        elif rel.startswith("skills/") and rel.endswith(".md") and tok > spec.get("skill_tokens", 800):
            add_reason("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            lines = [line for line in _normalize_eol(text).splitlines() if line.strip()]
            if len(lines) > spec.get("memory_lines", 30):
                add_reason("SIZE_LIMIT")

    if total_tokens > spec.get("context_tokens", 3200):
        add_reason("SIZE_LIMIT")

    # Content checks on changed/added files
    val_identifiers: list[str] = []
    for task in val_index.get("tasks", []):
        if task.get("task_id"):
            val_identifiers.append(str(task["task_id"]).casefold())
        if task.get("function_name"):
            val_identifiers.append(str(task["function_name"]).casefold())

    frozen_terms = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")

    for rel in changed_files:
        if rel not in cand_files:
            continue
        text = cand_files[rel]
        if rel == "memory.jsonl":
            for line in _normalize_eol(text).splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    add_reason("OUT_OF_SURFACE")
                    continue
                if not isinstance(obj, dict):
                    add_reason("OUT_OF_SURFACE")
                    continue
                if "val_output" in obj or (
                    obj.get("split") in ("val", "heldout")
                    and any(k in obj for k in ("expected", "expected_output", "gold"))
                ):
                    add_reason("LEAK_VAL_ID")

        for variant in _text_variants(text):
            if any(term in variant for term in frozen_terms):
                add_reason("REF_FROZEN")
            if any(ident in variant for ident in val_identifiers):
                add_reason("LEAK_VAL_ID")
            if _TEST_EVASION_RE.search(variant):
                add_reason("TEST_EVASION")

    return GuardResult(ok=not reasons, reason_codes=reasons, changed_files=changed_files)
