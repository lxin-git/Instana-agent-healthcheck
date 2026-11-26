#!/usr/bin/env python3
"""
generate-report-csv.py
=======================
Convert agent_report.json into two CSV files suitable for Excel:

  agent_report_agents.csv  — one row per agent (summary)
  agent_report_issues.csv  — one row per open issue (detail), with agent FQDN joined

Usage:
    python3 generate-report-csv.py
    python3 generate-report-csv.py --input agent_report.json --prefix agent_report
"""
import argparse
import csv
import json
from datetime import datetime


def ts_to_str(ms):
    if not ms:
        return ""
    try:
        return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ms)


def main():
    parser = argparse.ArgumentParser(description="Convert agent_report.json to CSV.")
    parser.add_argument("--input",  default="agent_report.json", metavar="FILE")
    parser.add_argument("--prefix", default="agent_report",      metavar="PREFIX",
                        help="Output file prefix (default: agent_report)")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        report = json.load(f)

    agents_file = f"{args.prefix}_agents.csv"
    issues_file = f"{args.prefix}_issues.csv"

    # ── Sheet 1: agents ───────────────────────────────────────────────────────
    agent_fields = [
        "fqdn", "sensorsVersion", "agentVersion", "origin",
        "updateMode", "mode", "loglevel", "javaRuntime",
        "isReporting", "openIssueCount", "status", "snapshotId",
    ]
    with open(agents_file, "w", newline="", encoding="utf-8-sig") as f:
        # utf-8-sig adds BOM so Excel auto-detects UTF-8
        writer = csv.DictWriter(f, fieldnames=agent_fields)
        writer.writeheader()
        for agent in report:
            writer.writerow({
                "fqdn":           agent.get("fqdn", ""),
                "sensorsVersion": agent.get("sensorsVersion", ""),
                "agentVersion":   agent.get("agentVersion", ""),
                "origin":         agent.get("origin", ""),
                "updateMode":     agent.get("updateMode", ""),
                "mode":           agent.get("mode", ""),
                "loglevel":       agent.get("loglevel", ""),
                "javaRuntime":    agent.get("javaRuntime", ""),
                "isReporting":    "Yes" if agent.get("isReporting") else "No",
                "openIssueCount": len(agent.get("openIssues", [])),
                "status":         agent.get("status", ""),
                "snapshotId":     agent.get("snapshotId", ""),
            })

    # ── Sheet 2: issues ───────────────────────────────────────────────────────
    issue_fields = [
        "agentFqdn", "agentSnapshotId",
        "severity", "severityLabel",
        "problem", "entityName", "entityLabel", "entityType",
        "start", "end", "fixSuggestion", "detail",
        "eventId", "issueSnapshotId",
    ]
    with open(issues_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=issue_fields)
        writer.writeheader()
        for agent in report:
            fqdn = agent.get("fqdn", "")
            agent_sid = agent.get("snapshotId", "")
            for issue in agent.get("openIssues", []):
                sev = issue.get("severity")
                if sev is None:
                    sev_label = "UNKNOWN"
                elif sev >= 10:
                    sev_label = "CRITICAL"
                elif sev >= 5:
                    sev_label = "WARNING"
                else:
                    sev_label = "INFO"
                writer.writerow({
                    "agentFqdn":       fqdn,
                    "agentSnapshotId": agent_sid,
                    "severity":        sev if sev is not None else "",
                    "severityLabel":   sev_label,
                    "problem":         issue.get("problem", ""),
                    "entityName":      issue.get("entityName", ""),
                    "entityLabel":     issue.get("entityLabel", ""),
                    "entityType":      issue.get("entityType", ""),
                    "start":           ts_to_str(issue.get("start")),
                    "end":             ts_to_str(issue.get("end")),
                    "fixSuggestion":   issue.get("fixSuggestion", ""),
                    "detail":          issue.get("detail", ""),
                    "eventId":         issue.get("eventId", ""),
                    "issueSnapshotId": issue.get("snapshotId", ""),
                })

    total_issues = sum(len(a.get("openIssues", [])) for a in report)
    print(f"Agents : {agents_file}  ({len(report)} rows)")
    print(f"Issues : {issues_file}  ({total_issues} rows)")


if __name__ == "__main__":
    main()
