"""
Fetches section data from UMN Schedule Builder's JSON API and converts each
section to the same dict shape parser.parse_sections() produces
(plus src="sb" so monitor.py knows where it came from).
"""

import requests

API = "https://schedulebuilder.umn.edu/api.php"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}
CHUNK_SIZE = 50  # class numbers per type=sections request


def _extract_class_nbrs(course_json: dict) -> list[int]:
    nbrs = course_json.get("sections") or []
    if not nbrs:
        raise RuntimeError("Schedule Builder course response had no sections list")
    return nbrs


def _normalize(s: dict) -> dict:
    meetings = s.get("meetings") or []
    instructors = sorted({
        i["label_name"] for m in meetings for i in m.get("instructors", [])
    })
    return {
        "class_nbr": str(s["id"]),
        "section_number": str(s["section_number"]),
        "component": s["component_short"],
        "days_times": " / ".join(
            f'{m["pattern"]} {m["start_time_string"]}-{m["end_time_string"]}'
            for m in meetings
        ) or None,
        "room": " / ".join(m["room"]["description"] for m in meetings) or None,
        "instructor": " / ".join(instructors) or None,
        "meeting_dates": " / ".join(
            f'{m["start_date_string"]} - {m["end_date_string"]}' for m in meetings
        ) or None,
        "status": s["status_string"],
        "src": "sb",
    }


def fetch_sections(page_url: str, term: str, subject: str, catalog_nbr: str,
                   institution: str = "UMNTC") -> list[dict]:
    session = requests.Session()
    session.headers.update(HEADERS)
    session.headers["Referer"] = page_url
    session.get(page_url, timeout=30)  #SB2 cookie if it's required

    base = {"institution": institution, "campus": institution, "term": term}

    r = session.get(
        API,
        params={**base, "type": "course", "subject": subject, "catalog_nbr": catalog_nbr},
        timeout=30,
    )
    r.raise_for_status()
    nbrs = _extract_class_nbrs(r.json())

    out = []
    for i in range(0, len(nbrs), CHUNK_SIZE):
        chunk = nbrs[i:i + CHUNK_SIZE]
        r = session.get(
            API,
            params={**base, "type": "sections", "class_nbrs": ",".join(map(str, chunk))},
            timeout=30,
        )
        r.raise_for_status()
        out += [_normalize(x) for x in r.json() if not x.get("canceled")]
    return out