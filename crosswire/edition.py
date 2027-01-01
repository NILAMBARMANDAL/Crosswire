import argparse
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from crosswire.config.configuration import ConfigurationManager
from crosswire.experiment import digest, evaluate, save, verify
from crosswire.services.pib_provider import PIBNewsProvider
from crosswire.utils.exceptions import NewsValidationError
from crosswire.utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------
# Experiment dates
# ---------------------------------------------------------

TRAINING_DATES = [
    date(2026, 11, 20),
    date(2026, 11, 21),
    date(2026, 11, 22),
    date(2026, 11, 23),
    date(2026, 11, 24),
]

EVALUATION_DATES = [
    date(2026, 11, 27),
    date(2026, 12, 29),
]

IST = timezone(timedelta(hours=5, minutes=30))


# ---------------------------------------------------------
# Experiment date validation
# ---------------------------------------------------------


def get_experiment_dates(
    submission_date: date,
) -> list[date]:

    yesterday = submission_date - timedelta(days=1)

    dates = [
        *TRAINING_DATES,
        *EVALUATION_DATES,
        yesterday,
    ]

    if len(set(dates)) != 8:
        raise ValueError("Eight distinct news dates are required")

    if max(dates[:5]) >= min(dates[5:]):
        raise ValueError("Evaluation dates must follow training dates")

    if submission_date > datetime.now(IST).date():
        raise ValueError("Future submission dates are not allowed")

    return dates


# ---------------------------------------------------------
# Dataset collection
# ---------------------------------------------------------


def collect_news(
    dates: list[date],
    output_dir: Path,
    max_articles: int = 12,
) -> dict:

    snapshot = output_dir / f"inputs-{max_articles}.json"
    if snapshot.exists():
        stored = json.loads(snapshot.read_text(encoding="utf8"))
        data = stored["dataset"]
        if list(data) != [d.isoformat() for d in dates] or digest(data) != stored["sha256"]:
            raise NewsValidationError(
                f"Snapshot mismatch. Inspect {snapshot} before running again."
            )
        logger.info("Replaying local articles from %s", snapshot)
        return data

    dataset = {}
    summary = {}

    with PIBNewsProvider() as provider:
        for index, day in enumerate(dates):
            logger.info(
                "Collecting news for %s",
                day,
            )

            articles = provider.fetch_by_date(
                target_date=day,
                max_articles=max_articles,
            )

            if len(articles) < 8:
                raise NewsValidationError(f"Insufficient articles for {day}")

            if any(article["published_date"] != day.isoformat() for article in articles):
                raise NewsValidationError(f"Publication date mismatch for {day}")

            dataset[day.isoformat()] = articles

            distribution = Counter(article["topic"] for article in articles)

            total_words = sum(len(article["body"].split()) for article in articles)

            summary[day.isoformat()] = {
                "phase": ("training" if index < 5 else "evaluation"),
                "article_count": len(articles),
                "topics": dict(distribution),
                "total_words": total_words,
                "sources": [
                    {
                        "title": article["title"],
                        "url": article["url"],
                        "topic": article["topic"],
                        "published_date": article["published_date"],
                        "source": article["source"],
                    }
                    for article in articles
                ],
            }

            print("\n" + "=" * 70)
            print("Date:", day)
            print("Articles:", len(articles))
            print("Topics:", dict(distribution))
            print("Total words:", total_words)

    summary_path = output_dir / "news_summary.json"

    summary_path.write_text(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    logger.info(
        "News summary saved to %s",
        summary_path,
    )

    save(snapshot, dict(dataset=dataset, sha256=digest(dataset)))
    return dataset


# ---------------------------------------------------------
# Dataset statistics
# ---------------------------------------------------------


def display_statistics(dataset: dict) -> None:

    articles = [article for daily_articles in dataset.values() for article in daily_articles]

    topic_counts = Counter(article["topic"] for article in articles)

    total_words = sum(len(article["body"].split()) for article in articles)

    unique_urls = {article["url"] for article in articles}

    print("\n" + "=" * 70)
    print("CROSSWIRE NEWS DATASET REPORT")
    print("=" * 70)

    print("Total dates:", len(dataset))
    print("Total articles:", len(articles))
    print("Unique articles:", len(unique_urls))
    print("Total words:", total_words)

    print(
        "Average words per article:",
        round(total_words / len(articles), 2),
    )

    print("\nTOPIC DISTRIBUTION")

    for topic in [
        "sports",
        "entertainment",
        "current_affairs",
        "other",
    ]:
        count = topic_counts.get(topic, 0)

        percentage = (count / len(articles)) * 100

        print(f"{topic:<20} {count:>5} ({percentage:.2f}%)")

    print("=" * 70)


# ---------------------------------------------------------
# Main execution pipeline
# ---------------------------------------------------------


def main():

    parser = argparse.ArgumentParser(description=("Crosswire self-improving news crossword engine"))

    parser.add_argument(
        "--submit",
        type=date.fromisoformat,
        default=datetime.now(IST).date(),
        help="Submission date in YYYY-MM-DD format",
    )

    parser.add_argument(
        "--collect-only",
        action="store_true",
        help="Collect news without executing agents",
    )

    parser.add_argument(
        "--max-articles",
        type=int,
        default=12,
        help="Maximum daily articles",
    )

    parser.add_argument(
        "--rehearse",
        action="store_true",
        help="Reuse the November 25/26 and December 31 development dates",
    )
    args = parser.parse_args()

    if args.max_articles < 8:
        parser.error("At least eight articles per day are required")

    manager = ConfigurationManager()

    config = manager.get_config()
    params = manager.get_params()

    if not args.rehearse and args.submit < date(2027, 1, 2):
        parser.error("Before January 2 use --rehearse. January 1 is reserved for final evaluation.")
    dates = (
        [*TRAINING_DATES, date(2026, 11, 25), date(2026, 11, 26), date(2026, 12, 31)]
        if args.rehearse
        else get_experiment_dates(args.submit)
    )

    output_dir = config.paths.output_dir / (
        "rehearsal" if args.rehearse else f"edition-{args.submit}"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    logger.info("Starting Crosswire experiment")

    logger.info(
        "Training rounds: %d",
        params.learning.training_rounds,
    )

    logger.info(
        "Evaluation rounds: %d",
        params.learning.evaluation_rounds,
    )

    logger.info(
        "Submission date: %s",
        args.submit,
    )

    dataset = collect_news(
        dates=dates,
        output_dir=output_dir,
        max_articles=args.max_articles,
    )

    display_statistics(dataset)

    if args.collect_only:
        logger.info("News collection completed successfully")

        return

    logger.info("Starting crossword generation and learning")

    payload = evaluate(dataset, params, output_dir)
    verify(output_dir)
    from .publication import publish

    publish(output_dir, payload, args.rehearse)
    print("Results:", output_dir.resolve())


if __name__ == "__main__":
    main()
