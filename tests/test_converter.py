from src.converter import to_markdown, inject_url_lines, slugify


def make_article(body):
    return {"id": 1, "title": "Add YouTube", "html_url": "https://x/1", "body": body}


def test_iframe_video_is_kept_as_link():
    # Chuẩn bị
    article = make_article('<iframe src="https://youtube.com/embed/abc"></iframe>')
    # Thực hiện
    markdown = to_markdown(article)
    # Kiểm tra
    assert "https://youtube.com/embed/abc" in markdown

def test_slugify_normalizes_title():
    # Unit test này kiểm tra hàm slugify() có chuẩn hóa tiêu đề bài viết đúng chuẩn URL-friendly không:
    # chuyển về chữ thường, thay khoảng trắng bằng dấu gạch ngang, bỏ ký tự đặc biệt và gắn kèm ID ở cuối.
    article = {"id": 42, "title": "How to Use YouTube?!"}

    result = slugify(article)

    assert result == "how-to-use-youtube-42"


def test_to_markdown_keeps_structure_and_strips_junk():
    # Unit test này kiểm tra hàm to_markdown() có giữ lại các cấu trúc nội dung quan trọng
    # (heading, link, code block) đồng thời loại bỏ các thẻ rác (script, ảnh base64) hay không.
    html = """
    <h2>Setup Guide</h2>
    <p>Xem chi tiết tại <a href="/hc/en-us/articles/123">Read more</a>.</p>
    <pre><code class="language-python">print("hello")</code></pre>
    <script>alert("xss")</script>
    <img src="data:image/png;base64,abc" alt="inline-img" />
    """
    article = make_article(html)

    md = to_markdown(article)

    # Kiểm tra các phần cấu trúc cần giữ đều có mặt
    assert "## Setup Guide" in md
    assert "/hc/en-us/articles/123" in md
    assert 'print("hello")' in md

    # Kiểm tra các phần rác đã bị loại bỏ hoàn toàn
    assert "<script>" not in md
    assert 'alert("xss")' not in md
    assert "data:image/png;base64" not in md


def test_inject_url_lines_repeats_and_preserves_code_block():
    # Unit test này kiểm tra hàm inject_url_lines() có chèn lặp lại dòng URL nguồn định kỳ
    # theo ngưỡng ký tự (every=30) hay không, đồng thời đảm bảo KHÔNG chèn nhầm vào dòng trống bên trong code block.
    code_block = "```python\nx = 1\n\ny = 2\n```"
    md = (
        "Đoạn văn thứ nhất đủ dài để vượt qua ngưỡng ký tự.\n\n"
        f"{code_block}\n\n"
        "Đoạn văn thứ hai tiếp tục nội dung để kích hoạt chèn URL lần nữa.\n\n"
        "Đoạn văn thứ ba kết thúc bài viết hướng dẫn."
    )
    url = "https://x/1"

    result = inject_url_lines(md, url, every=30)

    # Kiểm tra URL nguồn được chèn lặp lại nhiều hơn 1 lần
    assert result.count(url) > 1
    # Kiểm tra code block (kể cả dòng trống bên trong) vẫn giữ nguyên vẹn, không bị chèn URL cắt ngang
    assert code_block in result
