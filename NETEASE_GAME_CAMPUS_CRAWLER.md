# NetEase Games campus-recruitment crawler

Standalone script for every NetEase Games 2027 campus-recruitment job (`projectId` 102). It is separate from the multi-company SQLite pipeline in `run.py` and from `netease_society_crawler.py`, and does not write to that database.

## Requirements

Python 3.10+ and `requests` (already listed in `requirements.txt`).

```bash
python3 -m pip install -r requirements.txt
```

## Run

From the repository root:

```bash
python3 netease_game_campus_crawler.py
```

Default output:

```text
output/netease_game_campus_jobs.csv
```

`output/` is gitignored. Open the CSV in Excel; the file is UTF-8 with BOM so Chinese text displays correctly.

Optional flags:

```bash
python3 netease_game_campus_crawler.py --output output/netease_game_campus_jobs.csv --page-size 10
python3 netease_game_campus_crawler.py --max-pages 3
```

`--max-pages` is only for a short check. Omit it to paginate until the API last page.

## Behavior

- Entry page: https://campus.game.163.com/app/job/position?id=102
- List API: `GET https://campus.game.163.com/api/campuspc/position/getJobList`
- Query uses `pageSize` (default 10), `currentPage`, `projectId` `102`, and a millisecond `timeStamp`.
- Page count comes from the response (`pages`, or `total` divided by `pageSize`). The crawl stops on the last page or an empty page. This API currently leaves `lastPage` false even on the last page, so `pages` and an empty list are the reliable stop signals.
- Jobs are unioned by `id`. If `pageSize` 10 repeats ids across pages and unique jobs are still below `total` after the last page, the script starts another full pass, up to 5 passes. An extra pass stops as soon as the unique count matches `total`.
- After each page, including between passes, the script sleeps a random 1 to 3 seconds.
- Nested list fields such as `tagList` are stored as JSON strings in one CSV cell.
- Requests use ordinary browser-like headers. The public list API currently works without login cookies; this script does not store cookies, session ids, or other personal values.

## Progress

The script prints the current page, total pages, and jobs collected after each page.
