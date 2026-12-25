# KB Mini Clone — OptiSigns Help Center Sync & OptiBot

Hệ thống tự động đồng bộ bài viết từ **OptiSigns Help Center (Zendesk API)** sang **Gemini File Search Store** theo cơ chế phát hiện thay đổi (delta sync), đóng gói bằng **Docker**, chạy định kỳ hằng ngày qua **GitHub Actions**, và cung cấp trợ lý hỏi đáp **OptiBot** (`ask_bot.py`) có trích dẫn nguồn chính xác.

---

## 1. Kiến trúc & Luồng xử lý

```text
Zendesk Help Center API (src/scraper.py)
        │
        ▼
HTML → Markdown sạch (src/converter.py) ──► Lưu cục bộ: data/articles/<slug>.md
        │
        ▼
SHA-256 Delta Detection (src/delta.py) ◄──► Đọc metadata từ Gemini File Search Store
        │ (chỉ xử lý bài added / updated)
        ▼
Chèn lặp "Article URL:" mỗi 800 ký tự ──► Upload & Index (src/vector_store.py)
        │
        ▼
Xóa bản cũ (stale) sau khi index xong ──► Ghi báo cáo: data/last_run.json
        │
        ▼
OptiBot CLI (ask_bot.py) ──► Gemini + FileSearch Tool + Grounding Metadata
```

### Cấu trúc thư mục
- `src/config.py`: Đọc cấu hình từ biến môi trường / `.env`.
- `src/scraper.py`: Cào bài viết từ Zendesk API có phân trang và retry tự động.
- `src/converter.py`: Làm sạch HTML, chuyển sang Markdown chuẩn ATX và chèn dòng `Article URL:` cho bản upload.
- `src/delta.py`: Tính hash SHA-256 và phân loại trạng thái `added`, `updated`, `skipped` cùng danh sách document cũ cần dọn.
- `src/vector_store.py`: Giao tiếp với Gemini File Search API (tìm/tạo store, liệt kê metadata, upload, poll tiến trình, xóa bản cũ, ước lượng chunk).
- `main.py`: Điều phối toàn bộ pipeline đồng bộ, cô lập lỗi theo từng bài và xuất `data/last_run.json`.
- `ask_bot.py`: Script kiểm chứng trợ lý ảo OptiBot với `SYSTEM_PROMPT` chuẩn và đối chiếu `Retrieved sources`.
- `tests/`: Unit test cho `converter` và `delta` (`pytest`).
- `Dockerfile` & `.dockerignore`: Đóng gói job đồng bộ thành container gọn nhẹ.
- `.github/workflows/daily-sync.yml`: Workflow tự động test, build, chạy đồng bộ hằng ngày và lưu log.

---

## 2. Chiến lược Chunking, Trích dẫn & Delta Sync

* **Chunking (`white_space_config`):**
  * `CHUNK_TOKENS = 500`, `CHUNK_OVERLAP = 80` (cấu hình trong `src/config.py`).
  * Số lượng chunk được ước lượng theo công thức xấp xỉ `~4 ký tự = 1 token` và ghi vào trường `estimated_chunks` trong log chạy.
* **Đảm bảo trích dẫn `Article URL:` chính xác:**
  * Bản Markdown sạch được lưu tại `data/articles/<slug>.md` (không chứa nội dung thừa).
  * Riêng bản đưa lên store (`data/upload/<slug>.md`) được chèn lặp dòng `Article URL: <html_url>` mỗi `URL_EVERY_CHARS = 800` ký tự (không cắt ngang code block), giúp mọi chunk khi được truy xuất đều giữ nguyên link gốc để bot trích dẫn.
* **Delta Sync không cần Database (Stateless Container):**
  * Mỗi document trên Gemini File Search Store lưu kèm `custom_metadata`: `article_id`, `article_url`, và `hash` (SHA-256 của chuỗi cấu hình `PIPELINE_VERSION:CHUNK_TOKENS:CHUNK_OVERLAP:URL_EVERY_CHARS` + nội dung Markdown sạch).
  * Khi chạy lại, hệ thống đọc trực tiếp trạng thái từ store: bài không đổi sẽ bị bỏ qua (`skipped`); bài sửa sẽ được upload bản mới trước rồi mới xóa bản cũ (`stale`) để tránh mất dữ liệu giữa chừng.
  * Bảo vệ dữ liệu: nếu số bài cào được `< 30`, job chủ động dừng với exit code `1`.

---

## 3. Hướng dẫn cài đặt & chạy

### Yêu cầu
- Python 3.12+ (nếu chạy local) hoặc Docker.
- Gemini API Key.

### Chạy Local
1. **Tạo file `.env` từ mẫu:**
   ```bash
   cp .env.sample .env
   ```
   Điền `API_KEY=<your-gemini-api-key>` vào file `.env` (có thể đặt `MAX_ARTICLES=40` để đồng bộ nhanh ~49 bài gồm cả các bài YouTube kiểm chứng, hoặc `0` để cào toàn bộ Help Center).

2. **Cài đặt thư viện & chạy unit tests:**
   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python -m pytest -v
   ```

3. **Chạy job đồng bộ:**
   ```bash
   python main.py
   ```
   Lần chạy đầu sẽ upload và index toàn bộ bài viết (`added`); lần chạy thứ hai liên tiếp sẽ bỏ qua toàn bộ bài không đổi (`skipped=49`, `failed=0`).

4. **Kiểm chứng trợ lý ảo OptiBot:**
   ```bash
   # Câu hỏi có trong tài liệu
   python ask_bot.py "How do I add a YouTube video?"

   # Câu hỏi ngoài tài liệu (kiểm tra chống bịa thông tin)
   python ask_bot.py "What is the price of an iPhone 16?"
   ```

### Chạy bằng Docker
```bash
docker build -t kb-sync .
docker run --rm --env-file .env -v "${PWD}/data:/app/data" kb-sync
```

---

## 4. Tự động hóa hằng ngày (GitHub Actions)

Workflow `.github/workflows/daily-sync.yml` thực hiện đầy đủ các bước: chạy `pytest` → build Docker image `kb-sync` → chạy container đồng bộ → lưu log.

- **Lịch chạy:** `0 19 * * *` (19:00 UTC = **02:00 sáng giờ Việt Nam, GMT+7**) hằng ngày, và hỗ trợ chạy thủ công qua nút **Run workflow** (`workflow_dispatch`).
- **Secret cần cấu hình:** Vào **Settings → Secrets and variables → Actions** và thêm secret `API_KEY`.
- **Nơi xem kết quả chạy:**
  - **GitHub Actions Artifacts:** Gói `sync-log-<run_number>` chứa `last_run.json` và `run.log` (luôn được lưu kể cả khi job lỗi nhờ `if: always()`).
  - **Nhánh `logs`:** Tự động cập nhật `last_run.json` và `run.log` của lần chạy gần nhất mà không làm rối lịch sử nhánh `main`.

---

## 5. Minh chứng kiểm thử

### Kết quả đồng bộ Idempotent (`data/last_run.json`)
```json
{
  "added": 0,
  "updated": 0,
  "skipped": 49,
  "failed": 0,
  "files_embedded": 0,
  "estimated_chunks": 0,
  "started_at": "2026-12-25T05:39:03.352627+00:00",
  "finished_at": "2026-12-25T05:39:12.260076+00:00",
  "status": "success"
}
```

### Kiểm chứng OptiBot (`ask_bot.py`)
> **Ghi chú:** Do Gemini File Search Store tạo qua API hiện không thể gắn trực tiếp trên giao diện Google AI Studio, việc kiểm chứng trợ lý được thực hiện qua `ask_bot.py` sử dụng đúng `SYSTEM_PROMPT` yêu cầu và in kèm `Retrieved sources` từ `grounding_metadata` để đối chiếu URL trích dẫn.

![OptiBot YouTube Demo](docs/ask-bot-youtube.png)