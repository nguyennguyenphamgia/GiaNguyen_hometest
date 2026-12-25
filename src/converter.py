import re

from bs4 import BeautifulSoup
from markdownify import markdownify

FENCE = "```"


def slugify(article: dict) -> str:
    words = re.sub(r"[^a-z0-9]+", "-", article["title"].lower()).strip("-")[:80]
    return f"{words or 'article'}-{article['id']}"  # id chống trùng tên


def _code_language(pre):
    for tag in [pre, pre.find("code")]:
        for name in (tag.get("class") or []) if tag else []:
            if name.startswith("language-"):
                return name.removeprefix("language-")
    return ""


def to_markdown(article: dict) -> str:
    soup = BeautifulSoup(article["body"], "html.parser")
    for tag in soup(["script", "style", "nav", "noscript", "form"]):
        tag.decompose()

    # Video nhúng -> giữ lại thành link thay vì mất hẳn.
    for frame in soup("iframe"):
        src = frame.get("src")
        if not src:
            frame.decompose()
            continue
        link = soup.new_tag("a", href=src)
        link.string = "Embedded video"
        frame.replace_with(link)

    # Ảnh base64 làm phình file và vô nghĩa với tìm kiếm văn bản.
    for image in soup("img"):
        if image.get("src", "").startswith("data:"):
            image.decompose()

    # href được giữ nguyên, nên link tương đối vẫn là link tương đối.
    body = markdownify(str(soup), heading_style="ATX", code_language_callback=_code_language)
    body = body.replace("\xa0", " ")
    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return f"# {article['title'].strip()}\n\nArticle URL: {article['html_url']}\n\n{body}\n"


def _blocks(markdown: str):
    """Tách theo dòng trống, nhưng không cắt ngang code block."""
    block, in_code = [], False
    for line in markdown.split("\n"):
        if line.lstrip().startswith(FENCE):
            in_code = not in_code
        if not line.strip() and not in_code:
            if block:
                yield "\n".join(block)
            block = []
        else:
            block.append(line)
    if block:
        yield "\n".join(block)


def inject_url_lines(markdown: str, url: str, every: int) -> str:
    """Lặp lại dòng 'Article URL:' để chunk nào cũng biết nguồn của nó."""
    marker = f"Article URL: {url}"
    output, size = [], 0
    for block in _blocks(markdown):
        if size and size + len(block) > every:
            output.append(marker)
            size = 0
        output.append(block)
        size = 0 if block == marker else size + len(block)
    if size:
        output.append(marker)
    return "\n\n".join(output) + "\n"
