import sys

import httpx2
from google import genai
from google.genai import errors, types

from src import config, vector_store

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def retrieved_urls(response) -> list[str]:
    """Các URL mà File Search thật sự truy xuất, để đối chiếu với URL bot trích."""
    candidates = response.candidates or []
    grounding = candidates[0].grounding_metadata if candidates else None
    urls = []
    for chunk in (grounding and grounding.grounding_chunks) or []:
        context = chunk.retrieved_context
        for meta in (context and context.custom_metadata) or []:
            if meta.key == "article_url" and meta.string_value not in urls:
                urls.append(meta.string_value)
    return urls


def main():
    question = " ".join(sys.argv[1:]) or "How do I add a YouTube video?"
    if not config.API_KEY:
        sys.exit("Thiếu biến môi trường API_KEY")

    # Mỗi request chờ tối đa 60 giây (đơn vị: mili giây).
    client = genai.Client(
        api_key=config.API_KEY,
        http_options=types.HttpOptions(timeout=60_000),
    )

    try:
        store = vector_store.find_store(client)
        if not store:
            sys.exit("Chưa có store, hãy chạy main.py trước")

        print(f"Đang hỏi {config.MODEL}, có thể mất vài chục giây...", flush=True)
        tool = types.Tool(
            file_search=types.FileSearch(file_search_store_names=[store.name])
        )
        response = vector_store.with_retry(
            lambda: client.models.generate_content(
                model=config.MODEL,
                contents=question,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT, tools=[tool]
                ),
            ),
            attempts=3,
            base_delay=3,
        )
    except errors.APIError as error:
        sys.exit(f"Gemini báo lỗi {error.code}: {error.message}")
    except httpx2.TimeoutException:
        sys.exit("Quá thời gian chờ, hãy chạy lại sau ít phút")
    except KeyboardInterrupt:
        sys.exit("Đã dừng")

    if not response.text:
        sys.exit("Model không trả về nội dung, hãy chạy lại")

    print(f"\nQ: {question}\n\n{response.text}\n")
    print("Retrieved sources:", *retrieved_urls(response) or ["(không có)"], sep="\n  ")


if __name__ == "__main__":
    main()