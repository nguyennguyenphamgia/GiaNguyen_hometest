import re
from bs4 import BeautifulSoup
from markdownify import markdownify as md


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return slug[:80] or "article"


def html_to_clean_markdown(article: dict) -> tuple[str, str]:
    title = article.get("title", "Untitled").strip()
    html_url = article.get("html_url", "").strip()
    article_id = article.get("id", "")
    updated_at = article.get("updated_at", "")
    raw_html = article.get("body", "")

    soup = BeautifulSoup(raw_html, "html.parser")

    # Xóa các thẻ không mang nội dung văn bản (nav, script, style, iframe...)
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "iframe", "noscript"]):
        tag.decompose()

    markdown_body = md(
        str(soup),
        heading_style="ATX",
        bullets="-",
    )

    # Dọn dẹp khoảng trắng thừa
    markdown_body = re.sub(r"\n{3,}", "\n\n", markdown_body).strip()

    # Gắn metadata chuẩn ở đầu file để AI luôn trích dẫn đúng Article URL
    full_markdown = (
        f"---\n"
        f"Title: {title}\n"
        f"Article URL: {html_url}\n"
        f"Article ID: {article_id}\n"
        f"Updated At: {updated_at}\n"
        f"---\n\n"
        f"# {title}\n\n"
        f"{markdown_body}\n"
    )

    filename = f"{article_id}-{slugify(title)}.md"
    return filename, full_markdown