"""
Env vars:
    DISCORD_WEBHOOK_URL   - the webhook URL to post to
    STATE_FILE            (optional)  - defaults to state.json

To monitor a different course, change SUBJECT/COURSE_NUMBER below.

Sources: UMN class search (PeopleSoft) + Schedule Builder (which sometimes
updates first). A section counts as open if EITHER source says so.

 ats everyone when one of these changes:
  - a section is added
  - a priority section becomes open
"""

import json
import os
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from parser import parse_sections

# ----------------------------- CONFIG ---------------------------------
START_URL = (
    "https://www.myu.umn.edu/psp/psprd/EMPLOYEE/CAMP/c/"
    "SA_LEARNER_SERVICES.CLASS_SEARCH.GBL"
)
INSTITUTION_VALUE = "UMNTC"      #Twin Cities/Rochester
SUBJECT = "PHYS"
COURSE_NUMBER = "1302W"
TERM_VALUE = "1273" #CHANGE AS NEEDED
# e.g. CYYS, 1273
# C = the century (21st century)
# YY = the calendar year in which the term ends (2027)
# S = the specific semester identifier (3 for Spring, 5 for Summer, 9 for Fall)

# Schedule Builder page for the same course/term. CHANGE WITH THE TERM.
SB_PAGE_URL = "https://schedulebuilder.umn.edu/explore/2027Spring/PHYS/1302W/"
SB_API = "https://schedulebuilder.umn.edu/api.php"
SB_CHUNK_SIZE = 50  # class numbers per type=sections request


STATE_FILE = Path(os.environ.get("STATE_FILE", "state.json"))
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
DEBUG = os.environ.get("DEBUG") == "1"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SB_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
}


#PeopleSoft class search
def _extract_hidden_field(html: str, name: str) -> str | None:
    #direct regex on raw text. dont ask how it works. took like a million years to write :[
    m = re.search(rf"name=['\"]{re.escape(name)}['\"][^>]*value=['\"]([^'\"]*)['\"]", html)
    return m.group(1) if m else None


def _find_iframe_src(html: str, iframe_name: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    frame = soup.find("iframe", attrs={"name": iframe_name})
    if frame is None:
        frame = soup.find("iframe", attrs={"id": iframe_name})
    return frame.get("src") if frame else None


def _build_search_form(ic_state_num: str, ic_sid: str, ic_action: str) -> dict:
    #full PeopleSoft form payload
    return {
        "ICAJAX": "1",
        "ICNAVTYPEDROPDOWN": "0",
        "ICType": "Panel",
        "ICElementNum": "0",
        "ICStateNum": ic_state_num,
        "ICAction": ic_action,
        "ICModelCancel": "0",
        "ICXPos": "0",
        "ICYPos": "252",
        "ResponsetoDiffFrame": "-1",
        "TargetFrameName": "None",
        "FacetPath": "None",
        "TA_BuildChoices": "1",
        "SP_FldName": "",
        "SP_FldValues": "",
        "PrmtTbl": "",
        "PrmtTbl_fn": "",
        "PrmtTbl_fv": "",
        "TA_SkipFldNms": "",
        "ICFocus": "",
        "ICSaveWarningFilter": "0",
        "ICChanged": "-1",
        "ICSkipPending": "0",
        "ICAutoSave": "0",
        "ICResubmit": "0",
        "ICSID": ic_sid, #important
        "ICActionPrompt": "false",
        "EnableSmartPrompt": "0",
        "EnableSmartSelect": "0",
        "ICBcDomData": "UnknownValue",
        "ICPanelName": "",
        "ICFind": "",
        "ICAddCount": "",
        "ICAppClsData": "",
        "CLASS_SRCH_WRK2_INSTITUTION$31$": INSTITUTION_VALUE,
        "CLASS_SRCH_WRK2_STRM$35$": TERM_VALUE,
        "SSR_CLSRCH_WRK_SUBJECT$0": SUBJECT,
        "SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1": "E",
        "SSR_CLSRCH_WRK_CATALOG_NBR$1": COURSE_NUMBER,
        "SSR_CLSRCH_WRK_ACAD_CAREER$2": "",
        "SSR_CLSRCH_WRK_SESSION_CODE$3": "",
        "SSR_CLSRCH_WRK_CAMPUS$4": "",
        "SSR_CLSRCH_WRK_CRSE_ATTR$5": "",
        "SSR_CLSRCH_WRK_CRSE_ATTR_VALUE$5": "",
        "SSR_CLSRCH_WRK_SSR_OPEN_ONLY$chk$6": "N",
        "SSR_CLSRCH_WRK_SSR_START_TIME_OPR$7": "GE",
        "SSR_CLSRCH_WRK_MEETING_TIME_START$7": "",
        "SSR_CLSRCH_WRK_SSR_END_TIME_OPR$7": "LE",
        "SSR_CLSRCH_WRK_MEETING_TIME_END$7": "",
        "SSR_CLSRCH_WRK_INCLUDE_CLASS_DAYS$8": "I",
        "SSR_CLSRCH_WRK_SUN$chk$8": "",
        "SSR_CLSRCH_WRK_MON$chk$8": "",
        "SSR_CLSRCH_WRK_TUES$chk$8": "",
        "SSR_CLSRCH_WRK_WED$chk$8": "",
        "SSR_CLSRCH_WRK_THURS$chk$8": "",
        "SSR_CLSRCH_WRK_FRI$chk$8": "",
        "SSR_CLSRCH_WRK_SAT$chk$8": "",
        "SSR_CLSRCH_WRK_SSR_EXACT_MATCH2$9": "B",
        "SSR_CLSRCH_WRK_LAST_NAME$9": "",
        "SSR_CLSRCH_WRK_CLASS_NBR$10": "",
        "SSR_CLSRCH_WRK_DESCR$11": "",
        "SSR_CLSRCH_WRK_SSR_UNITS_MIN_OPR$12": "GE",
        "SSR_CLSRCH_WRK_UNITS_MINIMUM$12": "",
        "SSR_CLSRCH_WRK_SSR_UNITS_MAX_OPR$12": "LE",
        "SSR_CLSRCH_WRK_UNITS_MAXIMUM$12": "",
        "SSR_CLSRCH_WRK_SSR_COMPONENT$13": "",
        "SSR_CLSRCH_WRK_INSTRUCTION_MODE$14": "",
        "SSR_CLSRCH_WRK_LOCATION$15": "",
    }


def scrape() -> str:    #runs the 4 requests and returns the final results page HTML
    session = requests.Session()
    session.headers.update(HEADERS)

    resp1 = session.get(START_URL, allow_redirects=True, timeout=30)
    if DEBUG:
        Path("debug_1_start.html").write_text(resp1.text, encoding="utf-8")

    iframe_src = _find_iframe_src(resp1.text, "TargetContent")
    if iframe_src is None:
        raise RuntimeError("Could not find TargetContent iframe on bootstrap page")

    resp2 = session.get(iframe_src, headers={"Referer": resp1.url}, timeout=30)
    if DEBUG:
        Path("debug_2_form.html").write_text(resp2.text, encoding="utf-8")

    ic_state_num = _extract_hidden_field(resp2.text, "ICStateNum")
    ic_sid = _extract_hidden_field(resp2.text, "ICSID")
    if ic_state_num is None or ic_sid is None:
        raise RuntimeError("Could not find ICStateNum/ICSID on the search form page")

    post_headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Origin": "https://cs.myu.umn.edu",
        "Referer": resp2.url,
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
    }
    search_url = iframe_src.split("?")[0]

    search_form = _build_search_form(ic_state_num, ic_sid, "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH")
    resp3 = session.post(search_url, data=search_form, headers=post_headers, timeout=30)
    if DEBUG:
        Path("debug_3_search.html").write_text(resp3.text, encoding="utf-8")

    if "win0divMTG_CLASS_NBR$" in resp3.text:
        return resp3.text  #if confirmation dialog, then done

    is_warning = "#ICSave" in resp3.text and "PSPUSHBUTTONTBOK" in resp3.text
    if not is_warning:
        raise RuntimeError(
            "Search response was neither results nor the expected warning page. "
            "run w/ DEBUG=1 and inspect debug_3_search.html."
        )

    new_state_num = _extract_hidden_field(resp3.text, "ICStateNum")
    new_sid = _extract_hidden_field(resp3.text, "ICSID")
    if new_state_num is None or new_sid is None:
        raise RuntimeError("Could not find updated ICStateNum/ICSID on the warning page")

    ok_form = _build_search_form(new_state_num, new_sid, "#ICSave")
    resp4 = session.post(search_url, data=ok_form, headers=post_headers, timeout=30)
    if DEBUG:
        Path("debug_4_after_ok.html").write_text(resp4.text, encoding="utf-8")

    if "win0divMTG_CLASS_NBR$" not in resp4.text:
        raise RuntimeError(
            "Still no results table after clicking OK. Run with DEBUG=1 and inspect debug_4_after_ok.html."
        )

    return resp4.text


# SCHEDULE BUILDER searcj
def _sb_normalize(s: dict) -> dict:
    #convert one Schedule Builder section to the same dict shape parse_sections() makes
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


def fetch_sb_sections() -> list[dict]:
    session = requests.Session()
    session.headers.update(SB_HEADERS)
    session.headers["Referer"] = SB_PAGE_URL
    session.get(SB_PAGE_URL, timeout=30)  #picks up the SB2 cookie if it's required

    base = {"institution": INSTITUTION_VALUE, "campus": INSTITUTION_VALUE, "term": TERM_VALUE}

    r = session.get(
        SB_API,
        params={**base, "type": "course", "subject": SUBJECT, "catalog_nbr": COURSE_NUMBER},
        timeout=30,
    )
    r.raise_for_status()
    nbrs = r.json().get("sections") or []
    if not nbrs:
        raise RuntimeError("Schedule Builder course response had no sections list")

    out = []
    for i in range(0, len(nbrs), SB_CHUNK_SIZE):
        chunk = nbrs[i:i + SB_CHUNK_SIZE]
        r = session.get(
            SB_API,
            params={**base, "type": "sections", "class_nbrs": ",".join(map(str, chunk))},
            timeout=30,
        )
        r.raise_for_status()
        out += [_sb_normalize(x) for x in r.json() if not x.get("canceled")]
    return out


# state/diff
def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(sections: list[dict]) -> None:
    by_class_nbr = {s["class_nbr"]: s for s in sections}
    STATE_FILE.write_text(json.dumps(by_class_nbr, indent=2), encoding="utf-8")


FIELDS_TO_COMPARE = ["section_number", "component", "days_times", "room", "instructor", "meeting_dates", "status"]

#priority sections: these ping when become open
PRIORITY_COMPONENTS = ["LAB", "DIS"]
PRIORITY_PREFIXES = ["1", "2", "3"]


def _is_priority(section: dict) -> bool:
    return (
        section["component"].upper() in PRIORITY_COMPONENTS
        and str(section["section_number"]).startswith(tuple(PRIORITY_PREFIXES))
    )


def _is_open(section: dict) -> bool:
    return str(section.get("status") or "").strip().lower() == "open"


def merge_sources(cs: list[dict], sb: list[dict]) -> list[dict]:
    #Combine cs and sb
    #Each r.ecord keeps what each site said (cs_status & sb_status). merged status is open if either source says so
    merged = {}
    for s in cs:
        merged[s["class_nbr"]] = {**s, "cs_status": s["status"], "sb_status": None}
    for s in sb:
        n = s["class_nbr"]
        if n not in merged:
            merged[n] = {**s, "cs_status": None, "sb_status": s["status"]}
        else:
            merged[n]["sb_status"] = s["status"]
            if _is_open(s) and not _is_open(merged[n]):
                merged[n]["status"] = "Open"
    return list(merged.values())


def _sources(s: dict) -> str:
    cs = s.get("cs_status") or "not listed"
    sb = s.get("sb_status") or "not listed"
    return f"class search: {cs} · Schedule Builder: {sb}"


def diff_sections(old: dict, new_sections: list[dict]) -> list[tuple[str, bool]]:
    #Returns a list of (readable line, should_ping) tuples
    lines = []
    new_by_nbr = {s["class_nbr"]: s for s in new_sections}

    added = [nbr for nbr in new_by_nbr if nbr not in old]
    removed = [nbr for nbr in old if nbr not in new_by_nbr]
    common = [nbr for nbr in new_by_nbr if nbr in old]

    for nbr in added:
        s = new_by_nbr[nbr]
        lines.append((
            f"🟢 **NEW** section {s['section_number']}-{s['component']} "
            f"(class {nbr}) — status **{s['status']}** — {s['days_times']} — "
            f"{s['room']} — {s['instructor']} ({_sources(s)})",
            True, #always ping if new sections are added
        ))

    for nbr in removed:
        s = old[nbr]
        lines.append((
            f"🔴 **REMOVED** section {s['section_number']}-{s['component']} "
            f"(class {nbr}) — last known status was {s['status']}",
            False,
        ))

    for nbr in common:
        old_s, new_s = old[nbr], new_by_nbr[nbr]
        #the two sites format times/rooms differently, so if either record came from sb just  compare status
        fields = (["status"] if "sb" in (old_s.get("src"), new_s.get("src"))
                  else FIELDS_TO_COMPARE)
        changed_fields = [f for f in fields if old_s.get(f) != new_s.get(f)]
        if changed_fields:
            parts = ", ".join(
                f"{f} `{old_s.get(f)}` → `{new_s.get(f)}`" for f in changed_fields
            )
            if "status" in changed_fields:
                parts += f" ({_sources(new_s)})"
            #ping only when a priority section *becomes* open
            just_opened = _is_priority(new_s) and _is_open(new_s) and not _is_open(old_s)
            lines.append((
                f"🔄 Section {new_s['section_number']}-{new_s['component']} "
                f"(class {nbr}): {parts}",
                just_opened,
            ))

    return lines


def send_discord(lines: list[tuple[str, bool]]) -> None:
    if not lines:
        return
    has_ping = any(should_ping for _, should_ping in lines)
    ping = "@everyone " if has_ping else ""
    header = f"**{ping}{SUBJECT} {COURSE_NUMBER} — update:**\n"
    message = header + "\n".join(text for text, _ in lines)


    if not DISCORD_WEBHOOK_URL:
        print("DISCORD_WEBHOOK_URL not set - skipping notification. Message would have been:")
        print(message)
        return

    #discord limits ot 2000 chars per message
    chunks = []
    while message:
        if len(message) <= 2000:
            chunks.append(message)
            break
        split_at = message.rfind("\n", 0, 2000)
        if split_at == -1:
            split_at = 2000
        chunks.append(message[:split_at])
        message = message[split_at:]

    for chunk in chunks:
        resp = requests.post(
            DISCORD_WEBHOOK_URL,
            json={
                "content": chunk,
                "allowed_mentions": {"parse": ["everyone"]},
            },
        )
        resp.raise_for_status()


def main():
    print(f"Scraping {SUBJECT} {COURSE_NUMBER}, term {TERM_VALUE}...")
    html = scrape()

    all_sections = parse_sections(html)
    print(f"Parsed {len(all_sections)} unique classes.")

    old_state = load_state()


    if not all_sections and old_state:
        Path("debug_zero_sections.html").write_text(html, encoding="utf-8")
        warning = (
            f"⚠️ {SUBJECT} {COURSE_NUMBER} monitor got **0 sections** this run "
            f"but had {len(old_state)} previously known - this looks like an "
            f"error, rather than real data. Skipping this update (state.json "
            f"left untouched); will try again next scheduled run. "
            f"(raw response saved to debug_zero_sections.html)"
        )
        print(warning)
        if DISCORD_WEBHOOK_URL:
            requests.post(DISCORD_WEBHOOK_URL, json={"content": warning})
        else:
            print("(DISCORD_WEBHOOK_URL not set, printed above instead)")
        return

    try:
        sb_sections = fetch_sb_sections()
        print(f"Schedule Builder returned {len(sb_sections)} sections.")
    except Exception as e:
        print(f"Schedule Builder fetch failed: {e}")
        #carry over SB-only sections we already knew about so a failed fetch doesn't look like removals, and re-adds next run
        cs_nbrs = {s["class_nbr"] for s in all_sections}
        sb_sections = [
            s for s in old_state.values()
            if s.get("src") == "sb" and s["class_nbr"] not in cs_nbrs
        ]

    all_sections = merge_sources(all_sections, sb_sections)

    changes = diff_sections(old_state, all_sections)

    if changes:
        print(f"{len(changes)} change(s) detected:")
        for text, should_ping in changes:
            marker = " [PING]" if should_ping else ""
            print(f"  {text}{marker}")
    else:
        print("No changes since last poll.")

    send_discord(changes)
    save_state(all_sections)


if __name__ == "__main__":
    main()