import json
import re
import time
from collections import Counter, deque
from datetime import date, datetime
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from pydantic import ValidationError

from crosswire.config.configuration import ConfigurationManager
from crosswire.entity.news_entity import NewsArticle
from crosswire.services.news_cleaner import NewsCleaner
from crosswire.utils.exceptions import (
    NewsFetchError,
    NewsValidationError,
)
from crosswire.utils.logger import get_logger

logger = get_logger(__name__)


class PIBNewsProvider:
    """Discover, retrieve, validate and cache PIB news articles."""

    BASE_URL = "https://www.pib.gov.in/AllReleasem.aspx?lang=1&reg=3"

    def __init__(self):
        manager = ConfigurationManager()

        self.config = manager.get_config()
        self.news_config = self.config.news

        self.cleaner = NewsCleaner()

        self.cache_dir = self.config.paths.cache_dir / "pib"

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client = httpx.Client(
            timeout=self.news_config.timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "Crosswire/0.1 (Student research project)"},
        )

        logger.info("PIB news provider initialized")

    def close(self):
        """Close the HTTP client."""

        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    # ---------------------------------------------------------
    # HTTP requests
    # ---------------------------------------------------------

    def _request(
        self,
        method: str,
        url: str,
        **kwargs,
    ) -> BeautifulSoup:

        for attempt in range(3):
            try:
                time.sleep(1)

                response = self.client.request(
                    method,
                    url,
                    **kwargs,
                )

                response.raise_for_status()

                return BeautifulSoup(
                    response.content,
                    "lxml",
                )

            except httpx.HTTPError as error:
                logger.warning(
                    "Request attempt %d failed for %s",
                    attempt + 1,
                    url,
                )

                if attempt == 2:
                    raise NewsFetchError(f"Unable to retrieve {url}") from error

                time.sleep(2**attempt)

        raise NewsFetchError("Request failed")

    # ---------------------------------------------------------
    # ASP.NET form extraction
    # ---------------------------------------------------------

    @staticmethod
    def _extract_form_data(
        soup: BeautifulSoup,
    ) -> dict:

        form = soup.find("form")

        if form is None:
            raise NewsFetchError("PIB archive form unavailable")

        data = {}

        for field in form.find_all(
            "input",
            type="hidden",
        ):
            name = field.get("name")

            if name:
                data[name] = field.get("value", "")

        for select in form.find_all("select"):
            name = select.get("name")

            selected = select.find("option", selected=True) or select.find("option")

            if name and selected:
                data[name] = selected.get("value", "")

        return data

    # ---------------------------------------------------------
    # Archive discovery
    # ---------------------------------------------------------

    def discover_articles(
        self,
        target_date: date,
    ) -> list[dict]:

        cache_file = self.cache_dir / f"{target_date}-links.json"

        if cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))

                if (
                    isinstance(cached, list)
                    and cached
                    and all(
                        isinstance(item, dict)
                        and item.get("published_date") == target_date.isoformat()
                        and {
                            "article_id",
                            "title",
                            "url",
                            "ministry",
                        }.issubset(item)
                        for item in cached
                    )
                ):
                    logger.info(
                        "Loading cached archive for %s",
                        target_date,
                    )

                    return cached

            except (json.JSONDecodeError, OSError):
                logger.warning(
                    "Invalid archive cache for %s",
                    target_date,
                )

        logger.info(
            "Discovering articles for %s",
            target_date,
        )

        soup = self._request(
            "GET",
            self.BASE_URL,
        )

        data = self._extract_form_data(soup)

        data.update(
            {
                "ctl00$ContentPlaceHolder1$ddlday": str(target_date.day),
                "ctl00$ContentPlaceHolder1$ddlMonth": str(target_date.month),
                "ctl00$ContentPlaceHolder1$ddlYear": str(target_date.year),
                "ctl00$ContentPlaceHolder1$ddlMinistry": "0",
            }
        )

        result = self._request(
            "POST",
            self.BASE_URL,
            data=data,
            headers={"Referer": self.BASE_URL},
        )

        label = result.select_one("#ContentPlaceHolder1_lblDate")

        page_text = label.get_text(" ", strip=True) if label else result.get_text(" ", strip=True)

        match = re.search(
            r"for\s+(\d+-[A-Za-z]+-\d{4})",
            page_text,
            re.IGNORECASE,
        )

        if not match:
            raise NewsValidationError("Unable to verify archive date")

        try:
            returned_date = datetime.strptime(
                match.group(1),
                "%d-%B-%Y",
            ).date()

        except ValueError as error:
            raise NewsValidationError("Invalid archive date format") from error

        if returned_date != target_date:
            raise NewsValidationError(f"Expected {target_date}, received {returned_date}")

        articles = {}

        for link in result.find_all("a", href=True):
            href = link["href"]

            article_id = re.search(
                r"[?&]prid=(\d+)",
                href,
                re.IGNORECASE,
            )

            if not article_id:
                continue

            title = link.get_text(" ", strip=True)

            if not title:
                continue

            url = urljoin(self.BASE_URL, href)

            parsed = urlparse(url)

            if parsed.scheme != "https" or parsed.hostname != "www.pib.gov.in":
                continue

            heading = link.find_previous("h3")

            ministry = heading.get_text(" ", strip=True) if heading else ""

            article_key = article_id.group(1)

            articles[article_key] = {
                "article_id": article_key,
                "title": title,
                "url": url,
                "ministry": ministry,
                "published_date": target_date.isoformat(),
            }

        if not articles:
            raise NewsFetchError(f"No articles discovered for {target_date}")

        records = list(articles.values())

        cache_file.write_text(
            json.dumps(
                records,
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        logger.info(
            "Discovered %d articles for %s",
            len(records),
            target_date,
        )

        return records

    # ---------------------------------------------------------
    # Topic classification
    # ---------------------------------------------------------

    @staticmethod
    def classify_topic(
        title: str,
        ministry: str,
    ) -> str:

        sports_pattern = (
            r"\b(sports?|cricket|football|hockey|"
            r"athletes?|olympics?|olympic|badminton|"
            r"tennis|wrestling|boxing|chess|"
            r"khelo india|world cup|medallists?|"
            r"paralympics?|kabaddi|tournament|"
            r"championships?|archery|gymnastics)\b"
        )

        entertainment_pattern = (
            r"\b(cinema|films?|music|musical|"
            r"actors?|actress|bollywood|"
            r"iffi|filmmakers?|singers?|"
            r"concert|cinematic|movies?|"
            r"screenplay|documentary|"
            r"animation|film bazaar)\b"
        )

        current_affairs_pattern = (
            r"finance|commerce|technology|"
            r"industry|railways|communications|"
            r"minister|cabinet|econom|"
            r"parliament|trade|business|"
            r"government|digital|president|"
            r"electronics|defence|budget|export|"
            r"investment|banking|infrastructure|"
            r"artificial intelligence|startup|"
            r"telecommunications"
        )

        if re.search(
            sports_pattern,
            title,
            re.IGNORECASE,
        ):
            return "sports"

        if re.search(
            entertainment_pattern,
            title,
            re.IGNORECASE,
        ):
            return "entertainment"

        if re.search(
            current_affairs_pattern,
            f"{ministry} {title}",
            re.IGNORECASE,
        ):
            return "current_affairs"

        return "other"

    # ---------------------------------------------------------
    # Individual article retrieval
    # ---------------------------------------------------------

    def fetch_article(
        self,
        metadata: dict,
    ) -> NewsArticle:

        article_id = metadata["article_id"]

        if not re.fullmatch(r"\d+", str(article_id)):
            raise NewsValidationError("Invalid PIB article ID")

        parsed_url = urlparse(metadata["url"])

        if parsed_url.scheme != "https" or parsed_url.hostname != "www.pib.gov.in":
            raise NewsValidationError("Invalid PIB article URL")

        cache_file = self.cache_dir / f"article-{article_id}.json"

        try:
            expected_date = date.fromisoformat(metadata["published_date"])

        except ValueError as error:
            raise NewsValidationError("Invalid expected publication date") from error

        topic = self.classify_topic(
            metadata["title"],
            metadata["ministry"],
        )

        if cache_file.exists():
            try:
                cached = NewsArticle.model_validate_json(cache_file.read_text(encoding="utf-8"))

                if (
                    cached.published_date == expected_date
                    and str(cached.url) == metadata["url"]
                    and cached.title == metadata["title"]
                    and len(cached.body) >= self.news_config.minimum_article_length
                ):
                    logger.debug(
                        "Using cached article %s",
                        article_id,
                    )

                    return cached.model_copy(update={"topic": topic})

            except (ValidationError, OSError):
                logger.warning(
                    "Invalid cached article %s",
                    article_id,
                )

        soup = self._request(
            "GET",
            metadata["url"],
        )

        stamp = soup.select_one("#ContentPlaceHolder1_PrDateTime")

        if not stamp:
            marker = soup.find(
                string=re.compile(
                    r"Posted On:",
                    re.IGNORECASE,
                )
            )

            stamp = marker.parent if marker else None

        if not stamp:
            raise NewsValidationError("Missing publication date")

        match = re.search(
            r"(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})",
            stamp.get_text(" ", strip=True),
        )

        if not match:
            raise NewsValidationError("Invalid publication date")

        try:
            published_date = datetime.strptime(
                f"{match[1]} {match[2][:3]} {match[3]}",
                "%d %b %Y",
            ).date()

        except ValueError as error:
            raise NewsValidationError("Unrecognised article date format") from error

        if published_date != expected_date:
            raise NewsValidationError(
                f"Publication date mismatch: {published_date} != {expected_date}"
            )

        paragraphs = [
            paragraph.get_text(" ", strip=True)
            for paragraph in stamp.parent.select("p")
            if paragraph.find_parent("table") is stamp.find_parent("table")
            and not paragraph.find_parent("blockquote")
        ]

        body = self.cleaner.build_article_body(paragraphs)

        if len(body) < self.news_config.minimum_article_length:
            raise NewsValidationError("Article content too short")

        if not self.cleaner.is_english(body):
            raise NewsValidationError("Non-English article rejected")

        article = NewsArticle(
            title=metadata["title"],
            url=metadata["url"],
            published_date=published_date,
            topic=topic,
            body=body,
            source="Press Information Bureau",
            language="en",
        )

        cache_file.write_text(
            article.model_dump_json(indent=2),
            encoding="utf-8",
        )

        logger.debug(
            "Successfully retrieved article %s",
            article_id,
        )

        return article

    # ---------------------------------------------------------
    # Topic-aware article selection
    # ---------------------------------------------------------

    def fetch_by_date(
        self,
        target_date: date,
        max_articles: int = 12,
    ) -> list[dict]:

        if max_articles < 8:
            raise NewsValidationError("max_articles must be at least 8")

        logger.info(
            "Starting news collection for %s",
            target_date,
        )

        metadata = self.discover_articles(target_date)

        groups = {
            "sports": [],
            "entertainment": [],
            "current_affairs": [],
            "other": [],
        }

        # Group available articles by topic.

        for item in metadata:
            topic = self.classify_topic(
                item["title"],
                item["ministry"],
            )

            groups[topic].append(item)

        logger.info(
            "Available topic distribution: %s",
            {topic: len(items) for topic, items in groups.items()},
        )

        # Rank articles using headline length.

        queues = {}

        for topic, items in groups.items():
            ranked = sorted(
                items,
                key=lambda item: (
                    not 35 <= len(item["title"]) <= 110,
                    len(item["title"]) > 150,
                    item["article_id"],
                ),
            )

            queues[topic] = deque(ranked)

        articles = []

        seen_titles = set()
        seen_bodies = set()

        attempts = 0
        max_attempts = max_articles * 3

        # Round-robin sampling across available topics.

        while len(articles) < max_articles and any(queues.values()) and attempts < max_attempts:
            for topic, queue in queues.items():
                if len(articles) >= max_articles or attempts >= max_attempts:
                    break

                if not queue:
                    continue

                item = queue.popleft()

                attempts += 1

                title_key = self.cleaner.normalize_text(item["title"]).casefold()

                if title_key in seen_titles:
                    continue

                try:
                    article = self.fetch_article(item)

                    if article.published_date != target_date:
                        continue

                    body_key = self.cleaner.normalize_text(article.body).casefold()

                    if body_key in seen_bodies:
                        continue

                    seen_titles.add(title_key)
                    seen_bodies.add(body_key)

                    articles.append(article.to_engine_dict())

                    logger.info(
                        "Accepted [%s] %s",
                        topic,
                        article.title[:80],
                    )

                except (
                    NewsFetchError,
                    NewsValidationError,
                    ValidationError,
                ) as error:
                    logger.warning(
                        "Skipped article %s: %s",
                        item["article_id"],
                        error,
                    )

        # Validate minimum dataset size.

        if len(articles) < 8:
            raise NewsValidationError(
                f"Only {len(articles)} valid articles available for {target_date}"
            )

        distribution = Counter(article["topic"] for article in articles)

        logger.info(
            "Collected %d articles for %s",
            len(articles),
            target_date,
        )

        logger.info(
            "Final topic distribution: %s",
            dict(distribution),
        )

        return articles
