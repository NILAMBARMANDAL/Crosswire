import json
import re
import time
from datetime import date, datetime
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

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
    BASE_URL = (
        "https://www.pib.gov.in/"
        "AllReleasem.aspx?lang=1&reg=3"
    )

    def __init__(self):
        manager = ConfigurationManager()

        self.config = manager.get_config()
        self.news_config = self.config.news

        self.cleaner = NewsCleaner()

        self.cache_dir = (
            self.config.paths.cache_dir / "pib"
        )

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client = httpx.Client(
            timeout=self.news_config.timeout_seconds,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Crosswire/0.1 "
                    "(Student research project)"
                )
            },
        )

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def _request(self, method, url, **kwargs):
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
                    "Request attempt %s failed: %s",
                    attempt + 1,
                    url,
                )

                if attempt == 2:
                    raise NewsFetchError(
                        f"Unable to retrieve {url}"
                    ) from error

                time.sleep(2**attempt)

        raise NewsFetchError("Request failed")

    @staticmethod
    def _extract_form_data(soup):
        form = soup.find("form")

        if form is None:
            raise NewsFetchError(
                "PIB archive form unavailable"
            )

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

            selected = (
                select.find("option", selected=True)
                or select.find("option")
            )

            if name and selected:
                data[name] = selected.get("value", "")

        return data

    def discover_articles(
        self,
        target_date: date,
    ) -> list[dict]:

        cache_file = (
            self.cache_dir
            / f"{target_date}-links.json"
        )

        if cache_file.exists():
            logger.info(
                "Loading cached archive for %s",
                target_date,
            )

            return json.loads(
                cache_file.read_text(encoding="utf-8")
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

        data.update({
            "ctl00$ContentPlaceHolder1$ddlday":
                str(target_date.day),

            "ctl00$ContentPlaceHolder1$ddlMonth":
                str(target_date.month),

            "ctl00$ContentPlaceHolder1$ddlYear":
                str(target_date.year),

            "ctl00$ContentPlaceHolder1$ddlMinistry":
                "0",
        })

        result = self._request(
            "POST",
            self.BASE_URL,
            data=data,
            headers={"Referer": self.BASE_URL},
        )

        label = result.select_one(
            "#ContentPlaceHolder1_lblDate"
        )

        page_text = (
            label.get_text(" ", strip=True)
            if label
            else result.get_text(" ", strip=True)
        )

        match = re.search(
            r"for\s+(\d+-[A-Za-z]+-\d{4})",
            page_text,
        )

        if not match:
            raise NewsValidationError(
                "Unable to verify archive date"
            )

        returned_date = datetime.strptime(
            match.group(1),
            "%d-%B-%Y",
        ).date()

        if returned_date != target_date:
            raise NewsValidationError(
                f"Expected {target_date}, "
                f"received {returned_date}"
            )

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

            if (
                parsed.scheme != "https"
                or parsed.hostname != "www.pib.gov.in"
            ):
                continue

            heading = link.find_previous("h3")

            ministry = (
                heading.get_text(" ", strip=True)
                if heading
                else ""
            )

            articles[article_id.group(1)] = {
                "article_id": article_id.group(1),
                "title": title,
                "url": url,
                "ministry": ministry,
                "published_date": str(target_date),
            }

        if not articles:
            raise NewsFetchError(
                f"No articles discovered for {target_date}"
            )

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

    @staticmethod
    def classify_topic(
        title: str,
        ministry: str,
    ) -> str:

        sports_pattern = (
            r"\b(sports?|cricket|football|hockey|"
            r"athletes?|olympics?|badminton|"
            r"tennis|wrestling|boxing|chess|"
            r"khelo india|world cup|medallists?)\b"
        )

        entertainment_pattern = (
            r"\b(cinema|films?|music|musical|"
            r"actors?|actress|bollywood|"
            r"iffi|filmmakers?|singers?|"
            r"concert|cinematic|movies?)\b"
        )

        current_affairs_pattern = (
            r"finance|commerce|technology|"
            r"industry|railways|communications|"
            r"minister|cabinet|econom|"
            r"parliament|trade|business|"
            r"government|digital|president|"
            r"electronics|defence|budget|export"
        )

        if re.search(sports_pattern, title, re.I):
            return "sports"

        if re.search(
            entertainment_pattern,
            title,
            re.I,
        ):
            return "entertainment"

        if re.search(
            current_affairs_pattern,
            f"{ministry} {title}",
            re.I,
        ):
            return "current_affairs"

        return "other"

    def fetch_article(
        self,
        metadata: dict,
    ) -> NewsArticle:

        article_id = metadata["article_id"]

        cache_file = (
            self.cache_dir
            / f"article-{article_id}.json"
        )

        expected_date = date.fromisoformat(
            metadata["published_date"]
        )

        if cache_file.exists():
            cached = NewsArticle.model_validate_json(
                cache_file.read_text(encoding="utf-8")
            )

            if (
                cached.published_date == expected_date
                and str(cached.url) == metadata["url"]
            ):
                return cached

        soup = self._request(
            "GET",
            metadata["url"],
        )

        stamp = soup.select_one(
            "#ContentPlaceHolder1_PrDateTime"
        )

        if not stamp:
            marker = soup.find(
                string=re.compile(
                    r"Posted On:",
                    re.I,
                )
            )

            stamp = marker.parent if marker else None

        if not stamp:
            raise NewsValidationError(
                "Missing publication date"
            )

        match = re.search(
            r"(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})",
            stamp.get_text(" ", strip=True),
        )

        if not match:
            raise NewsValidationError(
                "Invalid publication date"
            )

        published_date = datetime.strptime(
            f"{match[1]} {match[2][:3]} {match[3]}",
            "%d %b %Y",
        ).date()

        if published_date != expected_date:
            raise NewsValidationError(
                "Article publication date mismatch"
            )

        paragraphs = [
            p.get_text(" ", strip=True)
            for p in stamp.parent.select("p")
            if p.find_parent("table")
            is stamp.find_parent("table")
            and not p.find_parent("blockquote")
        ]

        body = self.cleaner.build_article_body(
            paragraphs
        )

        if len(body) < self.news_config.minimum_article_length:
            raise NewsValidationError(
                "Article content too short"
            )

        if not self.cleaner.is_english(body):
            raise NewsValidationError(
                "Non-English article rejected"
            )

        article = NewsArticle(
            title=metadata["title"],
            url=metadata["url"],
            published_date=published_date,
            topic=self.classify_topic(
                metadata["title"],
                metadata["ministry"],
            ),
            body=body,
            source="Press Information Bureau",
            language="en",
        )

        cache_file.write_text(
            article.model_dump_json(indent=2),
            encoding="utf-8",
        )

        return article