import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import config


def make_session() -> requests.Session:
    retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def _paginate(session, url, key, params=None):
    while url:
        response = session.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        yield from data[key]
        url, params = data.get("next_page"), None  # next_page đã chứa query


def _usable(article: dict) -> bool:
    return bool(article.get("body")) and not article.get("draft")


def fetch_articles(session=None) -> list[dict]:
    session = session or make_session()
    url = f"{config.BASE_URL}/{config.LOCALE}/articles.json"
    articles = {}
    for article in _paginate(session, url, "articles", {"per_page": 100}):
        if _usable(article):
            articles[article["id"]] = article
        if config.MAX_ARTICLES and len(articles) >= config.MAX_ARTICLES:
            break

    # Sanity check
    if config.MAX_ARTICLES:
        response = session.get(
            f"{config.BASE_URL}/articles/search.json",
            params={"query": "YouTube", "locale": config.LOCALE, "per_page": 10},
            timeout=30,
        )
        response.raise_for_status()
        for article in response.json()["results"]:
            if _usable(article):
                articles[article["id"]] = article

    return list(articles.values())
