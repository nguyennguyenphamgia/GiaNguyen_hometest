import math
import time

from google.genai import errors

from . import config

RETRY_CODES = {429, 500, 502, 503, 504}


def with_retry(call, attempts=6, base_delay=5):
    for attempt in range(attempts):
        try:
            return call()
        except errors.APIError as error:
            if error.code not in RETRY_CODES or attempt == attempts - 1:
                raise
            time.sleep(base_delay * 2**attempt)


def find_store(client):
    for store in with_retry(lambda: list(client.file_search_stores.list())):
        if store.display_name == config.STORE_NAME:
            return store
    return None


def get_or_create_store(client):
    return find_store(client) or client.file_search_stores.create(
        config={"display_name": config.STORE_NAME}
    )


def list_remote(client, store) -> dict[str, list[dict]]:
    """Đọc trạng thái từ chính store, nên container không cần database."""
    remote = {}
    documents = with_retry(
        lambda: list(client.file_search_stores.documents.list(parent=store.name))
    )
    for doc in documents:
        meta = {m.key: m.string_value for m in (doc.custom_metadata or [])}
        if "article_id" not in meta:
            continue
        remote.setdefault(meta["article_id"], []).append(
            {
                "name": doc.name,
                "hash": meta.get("hash"),
                "ok": "FAILED" not in str(doc.state),
            }
        )
    return remote


def upload(client, store, path, article_id, url, digest, timeout=300):
    operation = with_retry(
        lambda: client.file_search_stores.upload_to_file_search_store(
            file_search_store_name=store.name,
            file=str(path),
            config={
                "display_name": path.name,
                "mime_type": "text/markdown",
                "custom_metadata": [
                    {"key": "article_id", "string_value": article_id},
                    {"key": "article_url", "string_value": url},
                    {"key": "hash", "string_value": digest},
                ],
                "chunking_config": {
                    "white_space_config": {
                        "max_tokens_per_chunk": config.CHUNK_TOKENS,
                        "max_overlap_tokens": config.CHUNK_OVERLAP,
                    }
                },
            },
        )
    )
    deadline = time.time() + timeout
    while not operation.done:
        if time.time() > deadline:
            raise TimeoutError(f"Quá {timeout}s khi index {path.name}")
        time.sleep(3)
        operation = with_retry(lambda: client.operations.get(operation))
    if operation.error:
        raise RuntimeError(f"Index lỗi {path.name}: {operation.error}")


def delete(client, name):
    with_retry(
        lambda: client.file_search_stores.documents.delete(name=name, config={"force": True})
    )


def estimate_chunks(text: str) -> int:
    """API không trả số chunk, nên ước lượng (~4 ký tự = 1 token)."""
    tokens = len(text) / 4
    step = config.CHUNK_TOKENS - config.CHUNK_OVERLAP
    return max(1, math.ceil((tokens - config.CHUNK_OVERLAP) / step))
