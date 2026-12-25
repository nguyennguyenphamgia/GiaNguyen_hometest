import hashlib


def content_hash(markdown: str, settings: str) -> str:
    return hashlib.sha256(f"{settings}\n{markdown}".encode("utf-8")).hexdigest()


def classify(new_hash: str, remote_docs: list[dict]) -> tuple[str, list[str]]:
    """So bài vừa scrape với các document đang có trên store.

    remote_docs: [{"name", "hash", "ok"}] của cùng một article_id.
    Trả về (added | updated | skipped, danh sách document cần xóa).
    """
    keep = next((d for d in remote_docs if d["ok"] and d["hash"] == new_hash), None)
    stale = [d["name"] for d in remote_docs if d is not keep]
    if keep:
        return "skipped", stale
    return ("updated" if any(d["ok"] for d in remote_docs) else "added"), stale
