#!/usr/bin/env python3
"""
get-agent-report.py
====================
Retrieve all Instana host agents with their properties and open monitoring
issues, matching the output of the "Agents & collectors → Instana Agents"
dashboard.

Usage:
    pip install requests
    python3 get-agent-report.py --host https://myco.instana.io --token <API_TOKEN>
    python3 get-agent-report.py --host https://myco.instana.io --token <API_TOKEN> --window 7200000

Arguments:
    --host      Instana backend URL (required), e.g. https://myco-prod.instana.io
    --token     Instana API token (required)
    --window    Query window in milliseconds (optional, default: 3600000 = 1 hour)
    --output    Output JSON file path (optional, default: agent_report_YYYYMMDD_HHMMSS.json)

Output:
    - Table printed to stdout
    - JSON report written to specified or default timestamped file

See companion note: list-agents-with-monitoring-issues.md
"""
import argparse
import json
import sys
import time
import threading
import requests
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

MAX_WORKERS = 5   # parallel HTTP workers for detail / related-hosts calls
_RATE_LIMIT_LOCK = threading.Lock()

# SIZE_MAX: maximum number of results to retrieve per list call.
# The API returns 400 for very large size values; 2000 is the safe upper bound
# confirmed against the Instana backend.
SIZE_MAX = 2000

# mode integer → string (empirically confirmed; not documented in OpenAPI spec)
MODE_MAP = {0: "OFF", 1: "INFRASTRUCTURE", 2: "APM", 3: "AWS"}

# Module-level placeholders — populated by parse_args() before any API call
INSTANA_HOST: str = ""
API_TOKEN:    str = ""
WINDOW_MS:    int = 3600000
OUTPUT_FILE:  str = ""
HEADERS:      dict = {}


def parse_args():
    global INSTANA_HOST, API_TOKEN, WINDOW_MS, OUTPUT_FILE, HEADERS
    parser = argparse.ArgumentParser(
        description="List Instana agents with monitoring issues."
    )
    parser.add_argument(
        "--host", required=True, metavar="URL",
        help="Instana backend URL, e.g. https://myco-prod.instana.io",
    )
    parser.add_argument(
        "--token", required=True, metavar="TOKEN",
        help="Instana API token",
    )
    parser.add_argument(
        "--window", type=int, default=3600000, metavar="MS",
        help="Query window in milliseconds (default: 3600000 = 1 hour)",
    )
    parser.add_argument(
        "--output", "-o", metavar="FILE",
        help="Output JSON file path (default: agent_report_YYYYMMDD_HHMMSS.json)",
    )
    args = parser.parse_args()
    INSTANA_HOST = args.host.rstrip("/")
    API_TOKEN    = args.token
    WINDOW_MS    = args.window
    OUTPUT_FILE  = args.output or f"agent_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    HEADERS      = {
        "Authorization": f"apiToken {API_TOKEN}",
        "Accept": "application/json",
    }


def ts_to_str(ms):
    if not ms:
        return "N/A"
    return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")


# ── Rate-limiting HTTP Request Helper ─────────────────────────────────────────

def request_with_retry(method: str, url: str, **kwargs) -> requests.Response:
    """
    Wrap requests to inspect X-RateLimit-* headers and handle 429 backoff gracefully.
    """
    max_retries = 5
    for attempt in range(max_retries):
        resp = requests.request(method, url, **kwargs)

        # Inspect rate limit headers
        remaining_str = resp.headers.get("X-RateLimit-Remaining")
        reset_str = resp.headers.get("X-RateLimit-Reset")

        if remaining_str is not None:
            try:
                remaining = int(remaining_str)
                # When remaining calls are very low, proactively throttle
                if remaining <= 10:
                    with _RATE_LIMIT_LOCK:
                        reset_ts = int(reset_str) if reset_str else int(time.time()) + 60
                        wait_seconds = max(1, reset_ts - int(time.time()) + 1)
                        print(f"\n[RateLimit] Warning: remaining API calls low ({remaining}). "
                              f"Pausing for {wait_seconds}s until reset...")
                        time.sleep(wait_seconds)
            except (ValueError, TypeError):
                pass

        if resp.status_code == 429:
            retry_after_str = resp.headers.get("Retry-After")
            if retry_after_str:
                try:
                    wait_seconds = int(retry_after_str)
                except ValueError:
                    wait_seconds = 5
            elif reset_str:
                try:
                    wait_seconds = max(1, int(reset_str) - int(time.time()) + 1)
                except ValueError:
                    wait_seconds = 5
            else:
                wait_seconds = 2 ** (attempt + 1)

            print(f"\n[RateLimit] 429 Too Many Requests hit for {url}. Waiting {wait_seconds}s (attempt {attempt+1}/{max_retries})...")
            time.sleep(wait_seconds)
            continue

        return resp

    # Final attempt if loop exhausted
    resp.raise_for_status()
    return resp


# ── API helpers ───────────────────────────────────────────────────────────────

def get_all_agents(window_ms=None):
    """
    GET /api/host-agent
    Returns all agent snapshots (online + offline) within the window.
    SnapshotItem.to == null  → reporting; != null → not reporting.

    size=INT32_MAX: these endpoints have no pagination cursor; passing the
    largest int32 value retrieves all results in a single call.
    """
    resp = request_with_retry(
        "GET",
        f"{INSTANA_HOST}/api/host-agent",
        headers=HEADERS,
        params={"windowSize": window_ms or WINDOW_MS, "size": SIZE_MAX},
    )
    resp.raise_for_status()
    return resp.json().get("items", [])


def get_all_host_snapshots(window_ms=None):
    """
    GET /api/infrastructure-monitoring/snapshots?plugin=host
    Used to resolve host FQDN via: agent.host == host_snapshot.host (MAC key).
    host_snapshot.label is always the FQDN.
    """
    resp = request_with_retry(
        "GET",
        f"{INSTANA_HOST}/api/infrastructure-monitoring/snapshots",
        headers=HEADERS,
        params={"plugin": "host", "windowSize": window_ms or WINDOW_MS, "size": SIZE_MAX},
    )
    resp.raise_for_status()
    return resp.json().get("items", [])


def get_agent_detail(snapshot_id, window_ms=None):
    """
    GET /api/host-agent/{id}
    Returns full agent snapshot including data.* fields.
    Returns None on 404.
    """
    resp = request_with_retry(
        "GET",
        f"{INSTANA_HOST}/api/host-agent/{snapshot_id}",
        headers=HEADERS,
        params={"windowSize": window_ms or WINDOW_MS},
    )
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


def get_related_hosts(snapshot_id, window_ms=None):
    """
    GET /api/infrastructure-monitoring/graph/related-hosts/{snapshotId}
    Given any entity snapshotId, returns the list of host snapshotIds
    that the entity runs on.  Returns [] on 404.
    """
    resp = request_with_retry(
        "GET",
        f"{INSTANA_HOST}/api/infrastructure-monitoring/graph/related-hosts/{snapshot_id}",
        headers=HEADERS,
        params={"windowSize": window_ms or WINDOW_MS},
    )
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    return resp.json()  # string[]


def get_all_monitoring_events(window_ms=None):
    """
    GET /api/events/agent-monitoring-events
    Returns [] on 404 (no events in window).
    """
    resp = request_with_retry(
        "GET",
        f"{INSTANA_HOST}/api/events/agent-monitoring-events",
        headers=HEADERS,
        params={"windowSize": window_ms or WINDOW_MS},
    )
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    return resp.json()


# ── Correlation logic ─────────────────────────────────────────────────────────

def build_host_maps(agents, host_snapshots):
    """
    Correlation 1: agent.host == host_snapshot.host  (both are MAC/entity IDs)

    Returns:
        mac_to_fqdn          : host_mac → FQDN string (host_snapshot.label)
        agent_sid_to_host_sid: agent snapshotId → host snapshotId
        host_sid_to_agent_sid: host snapshotId  → agent snapshotId
    """
    host_by_mac = {hs["host"]: hs for hs in host_snapshots if hs.get("host")}

    mac_to_fqdn           = {}
    agent_sid_to_host_sid = {}

    for agent in agents:
        mac       = agent.get("host", "")
        agent_sid = agent.get("snapshotId", "")
        if mac and mac in host_by_mac:
            hs = host_by_mac[mac]
            mac_to_fqdn[mac]                    = hs.get("label", "")
            agent_sid_to_host_sid[agent_sid]    = hs["snapshotId"]

    host_sid_to_agent_sid = {v: k for k, v in agent_sid_to_host_sid.items()}
    return mac_to_fqdn, agent_sid_to_host_sid, host_sid_to_agent_sid


def resolve_events_to_agents(open_events, host_sid_to_agent_sid, window_ms=None):
    """
    Correlation 2: event.snapshotId → related-hosts → host snapshotId → agent snapshotId

    For each unique entity snapshotId in open_events, calls related-hosts in
    parallel.  Skips the call when the snapshotId is already a known host
    snapshot (entityName == "Host" fast-path).

    Returns: dict  eventId → agent snapshotId
    """
    entity_sids = {e["snapshotId"] for e in open_events if e.get("snapshotId")}

    def resolve_one(entity_sid):
        # Fast-path: entity is already a host snapshot
        if entity_sid in host_sid_to_agent_sid:
            return entity_sid, [entity_sid]
        return entity_sid, get_related_hosts(entity_sid, window_ms or WINDOW_MS)

    entity_to_host_sids = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = {ex.submit(resolve_one, sid): sid for sid in entity_sids}
        for future in as_completed(futures):
            entity_sid, host_sids = future.result()
            entity_to_host_sids[entity_sid] = host_sids

    event_to_agent_sid = {}
    for e in open_events:
        entity_sid = e.get("snapshotId")
        if not entity_sid:
            continue
        for host_sid in entity_to_host_sids.get(entity_sid, []):
            if host_sid in host_sid_to_agent_sid:
                event_to_agent_sid[e["eventId"]] = host_sid_to_agent_sid[host_sid]
                break  # take first matching host

    return event_to_agent_sid


def group_events_by_agent(open_events, event_to_agent_sid):
    grouped = {}
    for e in open_events:
        agent_sid = event_to_agent_sid.get(e["eventId"])
        if agent_sid:
            grouped.setdefault(agent_sid, []).append(e)
    return grouped


# ── Field extraction ──────────────────────────────────────────────────────────

def extract_fields(detail, fqdn):
    if not detail:
        return {"fqdn": fqdn or "N/A"}
    data = detail.get("data", {})
    java = data.get("java", {})

    mode_int = data.get("mode")
    mode_str = (MODE_MAP.get(mode_int, f"UNKNOWN({mode_int})")
                if isinstance(mode_int, int) else str(mode_int or "N/A"))

    java_runtime = " ".join(
        filter(None, [java.get("vmvendor", ""), java.get("version", "")])
    ) or "N/A"

    return {
        "fqdn":           fqdn or data.get("hostname", "N/A"),
        "sensorsVersion": data.get("agentVersion", "N/A"),
        "agentVersion":   data.get("boot", "N/A"),
        "origin":         data.get("origin", "N/A"),
        "updateMode":     data.get("updateMode", "N/A"),
        "mode":           mode_str,
        "loglevel":       data.get("loglevel", "N/A"),
        "javaRuntime":    java_runtime,
    }


# ── Main ──────────────────────────────────────────────────────────────────────

def build_report():
    print("[1/5] Fetching agent list...")
    agents = get_all_agents()
    print(f"      {len(agents)} agents.")

    print("[2/5] Fetching host snapshots (for FQDN)...")
    host_snapshots = get_all_host_snapshots()
    print(f"      {len(host_snapshots)} host snapshots.")

    print("[3/5] Fetching agent monitoring events...")
    events     = get_all_monitoring_events()
    open_events = [e for e in events if e.get("state") == "open"]
    print(f"      {len(events)} total, {len(open_events)} open.")

    print("[4/5] Building correlation maps...")
    mac_to_fqdn, agent_sid_to_host_sid, host_sid_to_agent_sid = \
        build_host_maps(agents, host_snapshots)

    event_to_agent_sid = resolve_events_to_agents(
        open_events, host_sid_to_agent_sid
    )
    events_by_agent = group_events_by_agent(open_events, event_to_agent_sid)

    print(f"[5/5] Fetching agent details (parallel, {MAX_WORKERS} workers)...")
    details = {}
    sids = [a["snapshotId"] for a in agents if a.get("snapshotId")]
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = {ex.submit(get_agent_detail, sid): sid for sid in sids}
        for future in as_completed(futures):
            sid = futures[future]
            details[sid] = future.result()
    print(f"      {len(details)} details fetched.\n")

    # ── Table output ──────────────────────────────────────────────────────────
    col_w  = [45, 16, 10, 14, 10, 14, 8, 30, 36]
    header = ["Host name (FQDN)", "Sensors ver", "Agent ver", "Origin",
              "Upd mode", "Mode", "LogLvl", "Java runtime", "Status"]
    print("  ".join(f"{h:<{w}}" for h, w in zip(header, col_w)))
    print("  ".join("-" * w for w in col_w))

    report = []
    for agent in agents:
        sid        = agent.get("snapshotId", "N/A")
        is_offline = (agent.get("to") is not None)
        fqdn       = mac_to_fqdn.get(agent.get("host", ""), "")
        fields     = extract_fields(details.get(sid), fqdn)
        open_iss   = events_by_agent.get(sid, [])
        n          = len(open_iss)

        if is_offline:
            status = "not reporting"
        elif n == 0:
            status = "reporting"
        elif n == 1:
            status = "reporting, 1 monitoring issue"
        else:
            status = f"reporting, {n} monitoring issues"

        row = [fields.get("fqdn"), fields.get("sensorsVersion"),
               fields.get("agentVersion"), fields.get("origin"),
               fields.get("updateMode"), fields.get("mode"),
               fields.get("loglevel"), fields.get("javaRuntime"), status]
        print("  ".join(f"{str(v or 'N/A'):<{w}}" for v, w in zip(row, col_w)))

        for issue in open_iss:
            sev = "CRIT" if issue.get("severity", 0) >= 10 else "WARN"
            print(f"    ↳ [{sev}] {issue.get('problem', '')}  "
                  f"({issue.get('entityName', '')}/{issue.get('entityLabel', '')})")

        report.append({
            "snapshotId": sid, "isReporting": not is_offline,
            **fields, "status": status, "openIssues": open_iss,
        })

    with open(OUTPUT_FILE, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\nSaved {len(report)} agents → {OUTPUT_FILE}")
    return report


if __name__ == "__main__":
    parse_args()
    build_report()
