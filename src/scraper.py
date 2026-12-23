import requests

BASE_URL = "https://support.optisigns.com/api/v2/help_center/en-us"
SEARCH_URL = "https://support.optisigns.com/api/v2/help_center/articles/search.json"


def fetch_articles(min_count: int = 40) -> list[dict]:
    articles_by_id: dict[int, dict] = {}
    per_page = min(min_count, 100)
    url = f"{BASE_URL}/articles.json?per_page={per_page}"

    # 1. Lấy danh sách bài viết mặc định 
    while url and len(articles_by_id) < min_count:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        for item in data.get("articles", []):
            if not item.get("draft") and item.get("body"):
                articles_by_id[item["id"]] = item
                if len(articles_by_id) >= min_count:
                    break

        url = data.get("next_page")

    # 2. Sanity check
    search_resp = requests.get(
        SEARCH_URL,
        params={"query": "YouTube", "locale": "en-us", "per_page": 10},
        timeout=30,
    )
    search_resp.raise_for_status()
    for item in search_resp.json().get("results", []):
        if not item.get("draft") and item.get("body"):
            articles_by_id[item["id"]] = item

    return list(articles_by_id.values())