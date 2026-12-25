import json
import logging
import sys
from datetime import datetime, timezone

from google import genai

from src import config, converter, delta, scraper, vector_store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("sync")
logging.getLogger("httpx").setLevel(logging.WARNING)


def sync(report: dict) -> None:
    if not config.API_KEY:
        raise SystemExit("Thiếu biến môi trường API_KEY")

    articles = scraper.fetch_articles()
    log.info("Scraped %d articles", len(articles))
    if len(articles) < 30:
        raise RuntimeError("Ít hơn 30 bài: dừng để tránh đồng bộ dữ liệu lỗi")

    client = genai.Client(api_key=config.API_KEY)
    store = vector_store.get_or_create_store(client)
    remote = vector_store.list_remote(client, store)

    clean_dir = config.DATA_DIR / "articles"
    upload_dir = config.DATA_DIR / "upload"
    clean_dir.mkdir(parents=True, exist_ok=True)
    upload_dir.mkdir(parents=True, exist_ok=True)
    settings = (
        f"v{config.PIPELINE_VERSION}:{config.CHUNK_TOKENS}:"
        f"{config.CHUNK_OVERLAP}:{config.URL_EVERY_CHARS}"
    )

    for article in articles:
        article_id, url = str(article["id"]), article["html_url"]
        try:
            markdown = converter.to_markdown(article)
            name = f"{converter.slugify(article)}.md"
            (clean_dir / name).write_text(markdown, encoding="utf-8")

            digest = delta.content_hash(markdown, settings)
            action, stale = delta.classify(digest, remote.get(article_id, []))

            if action != "skipped":
                text = converter.inject_url_lines(markdown, url, config.URL_EVERY_CHARS)
                path = upload_dir / name
                path.write_text(text, encoding="utf-8")
                vector_store.upload(client, store, path, article_id, url, digest)
                report["files_embedded"] += 1
                report["estimated_chunks"] += vector_store.estimate_chunks(text)
                log.info("%s: %s", action, name)

            # Chỉ xóa bản cũ sau khi bản mới đã index xong.
            for doc_name in stale:
                vector_store.delete(client, doc_name)
            report[action] += 1
        except Exception:
            log.exception("failed: article %s", article_id)
            report["failed"] += 1


def main() -> int:
    report = dict.fromkeys(
        ["added", "updated", "skipped", "failed", "files_embedded", "estimated_chunks"], 0
    )
    report["started_at"] = datetime.now(timezone.utc).isoformat()
    ok = False
    try:
        sync(report)
        ok = report["failed"] == 0
    except (Exception, SystemExit) as error:
        log.error("Run aborted: %s", error)
        report["error"] = str(error)
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report["status"] = "success" if ok else "failure"
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        (config.DATA_DIR / "last_run.json").write_text(json.dumps(report, indent=2))
        log.info(
            "added=%(added)d updated=%(updated)d skipped=%(skipped)d failed=%(failed)d "
            "files_embedded=%(files_embedded)d estimated_chunks=%(estimated_chunks)d",
            report,
        )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
