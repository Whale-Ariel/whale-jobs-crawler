# NetEase social-recruitment crawler

Standalone script for every NetEase social-recruitment job (`workType` 0). It is separate from the multi-company SQLite pipeline in `run.py` and does not write to that database.

## Requirements

Python 3.10+ and `requests` (already listed in `requirements.txt`).

```bash
python3 -m pip install -r requirements.txt
```

## Run

From the repository root:

```bash
python3 netease_society_crawler.py
```

Default output:

```text
output/netease_society_jobs.csv
```

`output/` is gitignored. Open the CSV in Excel; the file is UTF-8 with BOM so Chinese text displays correctly.

Optional flags:

```bash
python3 netease_society_crawler.py --output output/netease_society_jobs.csv --page-size 10
python3 netease_society_crawler.py --max-pages 3
```

`--max-pages` is only for a short check. Omit it to paginate until the API last page.

## Behavior

- Entry page: https://hr.163.com/job-list.html?workType=0
- List API: `POST https://hr.163.com/api/hr163/position/queryPage`
- Request body uses `currentPage`, `pageSize` (default 10), and `workType` `"0"`.
- Page count comes from the response (`pages`, or `total` divided by `pageSize`). The crawl stops on the last page or an empty page.
- With the example `pageSize` of 10, the public list API can repeat job ids across pages and omit others. If unique jobs are still below `total` after the last page, the script starts another full pass and unions by id, up to 5 passes. An extra pass stops as soon as the unique count matches `total`.
- After each page, including between passes, the script sleeps a random 1 to 3 seconds.
- Nested list fields such as `workPlaceList` and `workPlaceNameList` are stored as JSON strings in one CSV cell.
- Requests use ordinary browser-like headers. The public list API currently works without login cookies; this script does not store cookies, session ids, or other personal values.

## Progress

The script prints the current page, total pages, and jobs collected after each page.
