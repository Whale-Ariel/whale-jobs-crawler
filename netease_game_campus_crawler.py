#!/usr/bin/env python3
"""Standalone crawler for NetEase Games 2027 campus-recruitment jobs.

Fetches every projectId=102 posting from the public list API, then writes a
UTF-8-with-BOM CSV. This script does not use the multi-company SQLite pipeline.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

import requests

ENTRY_URL = "https://campus.game.163.com/app/job/position?id=102"
LIST_API = "https://campus.game.163.com/api/campuspc/position/getJobList"
DEFAULT_OUTPUT = Path("output/netease_game_campus_jobs.csv")
DEFAULT_PAGE_SIZE = 10
DEFAULT_MAX_PASSES = 5
PROJECT_ID = 102

# Stable column order matching the public list payload. Extra keys are appended
# in first-seen order so a later API field still lands in the CSV.
PREFERRED_COLUMNS = [
    "id",
    "positionName",
    "projectId",
    "positionTypeName",
    "workPlaceName",
    "interviewCityName",
    "positionDescription",
    "positionRequirement",
    "isHot",
    "tagList",
    "updateTime",
]

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Origin": "https://campus.game.163.com",
    "Referer": ENTRY_URL,
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
}


class CrawlError(RuntimeError):
    pass


def flatten_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def column_order(jobs: list[dict[str, Any]]) -> list[str]:
    seen = set(PREFERRED_COLUMNS)
    columns = list(PREFERRED_COLUMNS)
    for job in jobs:
        for key in job:
            if key not in seen:
                columns.append(key)
                seen.add(key)
    return columns


def request_page(session: requests.Session, page: int, page_size: int, retries: int = 4) -> dict[str, Any]:
    params = {
        "pageSize": page_size,
        "currentPage": page,
        "projectId": PROJECT_ID,
        "timeStamp": int(time.time() * 1000),
    }
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = session.get(LIST_API, headers=HEADERS, params=params, timeout=30)
            if response.status_code in (401, 403):
                raise CrawlError(
                    f"NetEase Games campus list API returned HTTP {response.status_code}. "
                    "The public endpoint may now require a login session; "
                    "this crawler does not embed cookies or other credentials."
                )
            response.raise_for_status()
            try:
                body = response.json()
            except ValueError as error:
                raise CrawlError("NetEase Games campus list API did not return JSON") from error
            if not isinstance(body, dict):
                raise CrawlError("NetEase Games campus list API JSON was not an object")
            if body.get("code") != 200:
                raise CrawlError(
                    f"NetEase Games campus list API error code={body.get('code')!r} msg={body.get('msg')!r}"
                )
            data = body.get("data")
            if not isinstance(data, dict):
                raise CrawlError("NetEase Games campus list API response is missing the data object")
            return data
        except CrawlError:
            raise
        except requests.RequestException as error:
            last_error = error
            if attempt == retries:
                break
            time.sleep(1 + attempt)
    raise CrawlError(f"Failed to fetch page {page}: {last_error}") from last_error


def page_count(data: dict[str, Any], page_size: int) -> int | None:
    pages = data.get("pages")
    if isinstance(pages, int) and pages >= 0:
        return pages
    if isinstance(pages, str) and pages.isdigit():
        return int(pages)
    total = data.get("total")
    if isinstance(total, str) and total.isdigit():
        total = int(total)
    if isinstance(total, int) and total >= 0 and page_size > 0:
        return (total + page_size - 1) // page_size
    return None


def total_jobs(data: dict[str, Any]) -> int | None:
    total = data.get("total")
    if isinstance(total, int) and total >= 0:
        return total
    if isinstance(total, str) and total.isdigit():
        return int(total)
    return None


def sleep_between_pages(min_delay: float, max_delay: float) -> None:
    delay = random.uniform(min_delay, max_delay)
    print(f"sleep {delay:.2f}s before next page", flush=True)
    time.sleep(delay)


def crawl(
    page_size: int,
    max_pages: int | None,
    min_delay: float,
    max_delay: float,
    max_passes: int,
) -> list[dict[str, Any]]:
    session = requests.Session()
    jobs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    expected_total: int | None = None
    pages_fetched = 0

    for pass_no in range(1, max_passes + 1):
        current_page = 1
        known_pages: int | None = None
        added_this_pass = 0
        print(f"pass {pass_no}/{max_passes}", flush=True)

        while True:
            data = request_page(session, current_page, page_size)
            pages_fetched += 1
            latest_pages = page_count(data, page_size)
            if latest_pages is not None:
                known_pages = latest_pages
            latest_total = total_jobs(data)
            if latest_total is not None:
                expected_total = latest_total

            raw_list = data.get("list")
            if raw_list is None:
                raw_list = []
            if not isinstance(raw_list, list):
                raise CrawlError(f"Page {current_page} did not return a job list")

            added = 0
            for item in raw_list:
                if not isinstance(item, dict):
                    raise CrawlError(f"Page {current_page} contained a non-object job")
                job_id = item.get("id")
                if job_id is None or job_id == "":
                    raise CrawlError(f"Page {current_page} contained a job without id")
                key = str(job_id)
                if key in seen_ids:
                    continue
                seen_ids.add(key)
                jobs.append(item)
                added += 1
            added_this_pass += added

            pages_label = known_pages if known_pages is not None else "?"
            print(
                f"pass {pass_no}  page {current_page}/{pages_label}  "
                f"listed={len(raw_list)}  new={added}  collected={len(jobs)}"
                + (f"  api_total={expected_total}" if expected_total is not None else ""),
                flush=True,
            )

            last_page_flag = data.get("lastPage") is True
            reached_known_last = known_pages is not None and current_page >= known_pages
            empty_page = len(raw_list) == 0
            hit_max = max_pages is not None and pages_fetched >= max_pages
            complete = expected_total is not None and len(jobs) >= expected_total
            done = last_page_flag or reached_known_last or empty_page or hit_max

            # Extra completeness passes can stop once every API job id is in hand.
            if pass_no > 1 and complete:
                print(
                    f"collected all {len(jobs)} jobs after pass {pass_no} page {current_page}",
                    flush=True,
                )
                return jobs

            if done:
                if hit_max and not (last_page_flag or reached_known_last or empty_page):
                    print(f"stopped after --max-pages {max_pages}; this is not a full crawl", flush=True)
                    return jobs
                break

            sleep_between_pages(min_delay, max_delay)
            current_page += 1

        if max_pages is not None:
            return jobs
        if expected_total is not None and len(jobs) >= expected_total:
            print(f"collected all {len(jobs)} jobs after pass {pass_no}", flush=True)
            return jobs
        if added_this_pass == 0:
            break
        if pass_no < max_passes:
            print(
                f"pass {pass_no} ended with {len(jobs)} unique jobs"
                + (f" of {expected_total}" if expected_total is not None else "")
                + "; starting another pass because the list API repeated ids across pages",
                flush=True,
            )
            sleep_between_pages(min_delay, max_delay)

    if expected_total is not None and len(jobs) != expected_total:
        print(
            f"warning: collected {len(jobs)} unique jobs, API total was {expected_total}",
            file=sys.stderr,
            flush=True,
        )
    return jobs


def write_csv(path: Path, jobs: list[dict[str, Any]]) -> list[str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = column_order(jobs)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for job in jobs:
            writer.writerow({column: flatten_value(job.get(column)) for column in columns})
    return columns


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Crawl NetEase Games campus-recruitment jobs into a local CSV.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="CSV output path")
    parser.add_argument("--page-size", type=int, default=DEFAULT_PAGE_SIZE, help="List API pageSize")
    parser.add_argument("--max-pages", type=int, default=None, help="Optional page cap for a short run")
    parser.add_argument(
        "--max-passes",
        type=int,
        default=DEFAULT_MAX_PASSES,
        help="Full listing passes used to union ids when pageSize pagination repeats jobs",
    )
    parser.add_argument("--min-delay", type=float, default=1.0, help="Minimum seconds to sleep after each page")
    parser.add_argument("--max-delay", type=float, default=3.0, help="Maximum seconds to sleep after each page")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.page_size < 1:
        print("--page-size must be >= 1", file=sys.stderr)
        return 2
    if args.max_passes < 1:
        print("--max-passes must be >= 1", file=sys.stderr)
        return 2
    if args.min_delay < 1 or args.max_delay > 3 or args.min_delay > args.max_delay:
        print("--min-delay/--max-delay must stay inside the required 1 to 3 second window", file=sys.stderr)
        return 2

    print(f"entry {ENTRY_URL}", flush=True)
    print(f"GET {LIST_API} pageSize={args.page_size} projectId={PROJECT_ID}", flush=True)
    jobs = crawl(args.page_size, args.max_pages, args.min_delay, args.max_delay, args.max_passes)
    columns = write_csv(args.output, jobs)
    print(f"wrote {len(jobs)} jobs to {args.output}", flush=True)
    print("columns: " + ", ".join(columns), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
