from src.delta import classify, content_hash


def test_content_hash_changes_with_markdown_or_settings():
    # Kiểm tra hash ổn định với cùng input, và đổi khi sửa markdown hoặc settings
    h1 = content_hash("# Title\nBody", "chunk=500")
    h2 = content_hash("# Title\nBody", "chunk=500")
    h_diff_md = content_hash("# Title\nBody updated", "chunk=500")
    h_diff_settings = content_hash("# Title\nBody", "chunk=1000")

    assert h1 == h2
    assert h1 != h_diff_md
    assert h1 != h_diff_settings


def test_classify_added_when_empty():
    # Kiểm tra khi chưa có document nào trên store -> trả về ("added", [])
    action, stale = classify("hash_new", [])

    assert action == "added"
    assert stale == []


def test_classify_skipped_when_same_hash():
    # Kiểm tra khi có 1 bản ok=True khớp hash -> bỏ qua và không xóa gì
    remote_docs = [{"name": "doc1", "hash": "hash_same", "ok": True}]

    action, stale = classify("hash_same", remote_docs)

    assert action == "skipped"
    assert stale == []


def test_classify_updated_when_hash_changed():
    # Kiểm tra khi có 1 bản ok=True nhưng khác hash -> cập nhật và xóa bản cũ
    remote_docs = [{"name": "doc1", "hash": "hash_old", "ok": True}]

    action, stale = classify("hash_new", remote_docs)

    assert action == "updated"
    assert stale == ["doc1"]


def test_classify_deduplicates_when_multiple_docs():
    # Kiểm tra khi có bản ok=True khớp hash kèm bản trùng hoặc bản lỗi -> giữ 1 bản khớp, xóa toàn bộ bản thừa
    remote_docs = [
        {"name": "doc_fail", "hash": "hash_same", "ok": False},
        {"name": "doc_keep", "hash": "hash_same", "ok": True},
        {"name": "doc_dup", "hash": "hash_same", "ok": True},
        {"name": "doc_old", "hash": "hash_old", "ok": True},
    ]

    action, stale = classify("hash_same", remote_docs)

    assert action == "skipped"
    assert stale == ["doc_fail", "doc_dup", "doc_old"]


def test_classify_added_when_only_failed_docs():
    # Kiểm tra khi trên store chỉ có bản ok=False -> xem như thêm mới và dọn bản lỗi cũ
    remote_docs = [{"name": "doc_fail", "hash": "hash_new", "ok": False}]

    action, stale = classify("hash_new", remote_docs)

    assert action == "added"
    assert stale == ["doc_fail"]
