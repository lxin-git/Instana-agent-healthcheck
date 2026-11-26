#!/usr/bin/env python3
"""
generate-report-html.py
========================
Convert agent_report.json into a readable HTML dashboard.

Usage:
    python3 generate-report-html.py
    python3 generate-report-html.py --input agent_report.json --output agent_report.html
"""
import argparse
import json
import sys
from datetime import datetime
from html import escape


def ts_to_str(ms):
    if not ms:
        return "N/A"
    try:
        return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ms)


def severity_label(sev):
    if sev is None:
        return "UNKNOWN", "sev-unknown"
    if sev >= 10:
        return "CRITICAL", "sev-critical"
    if sev >= 5:
        return "WARNING", "sev-warning"
    return "INFO", "sev-info"


def build_html(report):
    total = len(report)
    reporting = sum(1 for a in report if a.get("isReporting"))
    not_reporting = total - reporting
    with_issues = sum(1 for a in report if a.get("openIssues"))
    total_issues = sum(len(a.get("openIssues", [])) for a in report)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rows_html = []
    for idx, agent in enumerate(report):
        sid = escape(agent.get("snapshotId", "N/A"))
        fqdn = escape(agent.get("fqdn") or "N/A")
        sensors_ver = escape(str(agent.get("sensorsVersion") or "N/A"))
        agent_ver = escape(str(agent.get("agentVersion") or "N/A"))
        origin = escape(str(agent.get("origin") or "N/A"))
        update_mode = escape(str(agent.get("updateMode") or "N/A"))
        mode = escape(str(agent.get("mode") or "N/A"))
        loglevel = escape(str(agent.get("loglevel") or "N/A"))
        java_runtime = escape(str(agent.get("javaRuntime") or "N/A"))
        is_reporting = agent.get("isReporting", False)
        open_issues = agent.get("openIssues", [])
        n_issues = len(open_issues)

        status_class = "status-ok" if is_reporting and n_issues == 0 else \
                       "status-issue" if is_reporting and n_issues > 0 else \
                       "status-offline"
        status_text = escape(agent.get("status", "N/A"))

        issue_badge = f'<span class="badge">{n_issues}</span>' if n_issues > 0 else ""
        expand_btn = f'<button class="expand-btn" onclick="toggleIssues({idx})" id="btn-{idx}">▶ {n_issues} issue{"s" if n_issues != 1 else ""}</button>' if n_issues > 0 else ""

        issues_html = ""
        if n_issues > 0:
            issue_rows = []
            for issue in open_issues:
                sev_val = issue.get("severity")
                sev_text, sev_cls = severity_label(sev_val)
                problem = escape(str(issue.get("problem") or ""))
                detail = escape(str(issue.get("detail") or ""))
                entity_name = escape(str(issue.get("entityName") or ""))
                entity_label = escape(str(issue.get("entityLabel") or ""))
                fix = escape(str(issue.get("fixSuggestion") or ""))
                start_str = ts_to_str(issue.get("start"))
                end_str = ts_to_str(issue.get("end"))
                issue_rows.append(f"""
                <tr>
                  <td><span class="sev-badge {sev_cls}">{sev_text}</span></td>
                  <td>{problem}</td>
                  <td>{entity_name}</td>
                  <td>{entity_label}</td>
                  <td>{start_str}</td>
                  <td>{end_str}</td>
                  <td>{fix if fix else '<span class="muted">—</span>'}</td>
                  <td>{detail if detail else '<span class="muted">—</span>'}</td>
                </tr>""")
            issues_html = f"""
        <tr id="issues-{idx}" class="issues-row" style="display:none;">
          <td colspan="11">
            <div class="issues-panel">
              <table class="issues-table">
                <thead>
                  <tr>
                    <th>Severity</th><th>Problem</th><th>Entity Type</th>
                    <th>Entity Label</th><th>Start</th><th>End</th>
                    <th>Fix Suggestion</th><th>Detail</th>
                  </tr>
                </thead>
                <tbody>{''.join(issue_rows)}</tbody>
              </table>
            </div>
          </td>
        </tr>"""

        rows_html.append(f"""
        <tr class="agent-row" onclick="rowClick(event, {idx})">
          <td class="fqdn-cell">{fqdn}</td>
          <td>{sensors_ver}</td>
          <td>{agent_ver}</td>
          <td>{origin}</td>
          <td>{update_mode}</td>
          <td>{mode}</td>
          <td>{loglevel}</td>
          <td class="java-cell">{java_runtime}</td>
          <td><span class="{status_class}">{status_text}</span></td>
          <td class="issues-cell">{expand_btn}</td>
        </tr>{issues_html}""")

    rows_joined = "\n".join(rows_html)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Instana Agent Report</title>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, "Segoe UI", system-ui, sans-serif; font-size: 13px; background: #f0f2f5; color: #1f2328; }}
  header {{ background: #1c1c1c; color: #fff; padding: 16px 24px; display: flex; align-items: center; gap: 12px; }}
  header h1 {{ font-size: 18px; font-weight: 600; }}
  header .sub {{ font-size: 12px; color: #aaa; margin-top: 2px; }}
  .stats {{ display: flex; gap: 12px; padding: 16px 24px; flex-wrap: wrap; }}
  .stat-card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 6px; padding: 12px 20px; min-width: 140px; }}
  .stat-card .num {{ font-size: 28px; font-weight: 700; line-height: 1; }}
  .stat-card .label {{ font-size: 11px; color: #57606a; margin-top: 4px; }}
  .stat-card.red .num {{ color: #d73a49; }}
  .stat-card.orange .num {{ color: #e36209; }}
  .stat-card.green .num {{ color: #2da44e; }}
  .toolbar {{ padding: 0 24px 12px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
  .toolbar input {{ border: 1px solid #d0d7de; border-radius: 4px; padding: 6px 10px; font-size: 13px; width: 280px; outline: none; }}
  .toolbar input:focus {{ border-color: #3b82d4; box-shadow: 0 0 0 2px rgba(59,130,212,0.2); }}
  .toolbar select {{ border: 1px solid #d0d7de; border-radius: 4px; padding: 6px 8px; font-size: 13px; outline: none; }}
  .table-wrap {{ overflow-x: auto; margin: 0 24px 24px; background: #fff; border: 1px solid #e5e7eb; border-radius: 6px; }}
  table {{ width: 100%; border-collapse: collapse; }}
  thead tr {{ background: #f6f8fa; }}
  th {{ padding: 9px 10px; text-align: left; font-size: 12px; font-weight: 600; color: #57606a; border-bottom: 1px solid #e5e7eb; white-space: nowrap; cursor: pointer; user-select: none; }}
  th:hover {{ color: #1f2328; }}
  th .sort-icon {{ margin-left: 4px; opacity: 0.4; font-size: 10px; }}
  th.sorted .sort-icon {{ opacity: 1; }}
  td {{ padding: 8px 10px; border-bottom: 1px solid #f0f2f5; vertical-align: middle; }}
  .agent-row:hover > td {{ background: #f6f8fa; cursor: default; }}
  .fqdn-cell {{ font-weight: 500; max-width: 260px; word-break: break-all; }}
  .java-cell {{ max-width: 200px; word-break: break-word; color: #57606a; font-size: 12px; }}
  .status-ok {{ color: #2da44e; font-weight: 500; }}
  .status-issue {{ color: #e36209; font-weight: 500; }}
  .status-offline {{ color: #57606a; }}
  .badge {{ display: inline-block; background: #d73a49; color: #fff; border-radius: 10px; font-size: 10px; padding: 1px 6px; margin-left: 4px; }}
  .expand-btn {{ background: none; border: 1px solid #d0d7de; border-radius: 4px; padding: 3px 8px; font-size: 11px; cursor: pointer; color: #57606a; transition: all .15s; white-space: nowrap; }}
  .expand-btn:hover {{ background: #f0f2f5; border-color: #3b82d4; color: #3b82d4; }}
  .expand-btn.open {{ background: #dbeafe; border-color: #3b82d4; color: #1d4ed8; }}
  .issues-row td {{ padding: 0; background: #f6f8fa; }}
  .issues-panel {{ padding: 12px 16px; border-top: 2px solid #3b82d4; }}
  .issues-table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  .issues-table th {{ background: #eef2ff; color: #3730a3; font-size: 11px; padding: 6px 8px; border-bottom: 1px solid #c7d2fe; }}
  .issues-table td {{ padding: 6px 8px; border-bottom: 1px solid #e5e7eb; vertical-align: top; }}
  .issues-table tr:last-child td {{ border-bottom: none; }}
  .sev-badge {{ display: inline-block; border-radius: 3px; font-size: 10px; font-weight: 700; padding: 1px 5px; }}
  .sev-critical {{ background: #ffeef0; color: #b91c1c; }}
  .sev-warning {{ background: #fff8e1; color: #92400e; }}
  .sev-info {{ background: #e0f2fe; color: #0369a1; }}
  .sev-unknown {{ background: #f3f4f6; color: #6b7280; }}
  .muted {{ color: #aaa; }}
  .hidden {{ display: none !important; }}
  .issues-cell {{ min-width: 120px; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Instana Agent Report</h1>
    <div class="sub">Generated: {now}</div>
  </div>
</header>

<div class="stats">
  <div class="stat-card"><div class="num">{total}</div><div class="label">Total Agents</div></div>
  <div class="stat-card green"><div class="num">{reporting}</div><div class="label">Reporting</div></div>
  <div class="stat-card red"><div class="num">{not_reporting}</div><div class="label">Not Reporting</div></div>
  <div class="stat-card orange"><div class="num">{with_issues}</div><div class="label">Agents with Issues</div></div>
  <div class="stat-card red"><div class="num">{total_issues}</div><div class="label">Total Open Issues</div></div>
</div>

<div class="toolbar">
  <input type="text" id="search" placeholder="Search by hostname, version, mode…" oninput="filterTable()">
  <select id="filter-status" onchange="filterTable()">
    <option value="">All Status</option>
    <option value="reporting">Reporting (no issues)</option>
    <option value="issue">Reporting with issues</option>
    <option value="offline">Not reporting</option>
  </select>
</div>

<div class="table-wrap">
  <table id="agent-table">
    <thead>
      <tr>
        <th onclick="sortTable(0)">Host FQDN <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(1)">Sensors Ver <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(2)">Agent Ver <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(3)">Origin <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(4)">Update Mode <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(5)">Mode <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(6)">Log Level <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(7)">Java Runtime <span class="sort-icon">↕</span></th>
        <th onclick="sortTable(8)">Status <span class="sort-icon">↕</span></th>
        <th>Issues</th>
      </tr>
    </thead>
    <tbody id="table-body">
{rows_joined}
    </tbody>
  </table>
</div>

<script>
function toggleIssues(idx) {{
  var row = document.getElementById('issues-' + idx);
  var btn = document.getElementById('btn-' + idx);
  if (!row) return;
  var hidden = row.style.display === 'none';
  row.style.display = hidden ? 'table-row' : 'none';
  btn.classList.toggle('open', hidden);
  btn.textContent = (hidden ? '▼' : '▶') + btn.textContent.slice(1);
}}
function rowClick(e, idx) {{
  if (e.target.tagName === 'BUTTON') return;
}}
function filterTable() {{
  var q = document.getElementById('search').value.toLowerCase();
  var sf = document.getElementById('filter-status').value;
  var rows = document.querySelectorAll('#table-body .agent-row');
  rows.forEach(function(row) {{
    var text = row.textContent.toLowerCase();
    var statusEl = row.querySelector('td:nth-child(9) span');
    var cls = statusEl ? statusEl.className : '';
    var matchQ = !q || text.includes(q);
    var matchS = !sf ||
      (sf === 'reporting' && cls === 'status-ok') ||
      (sf === 'issue' && cls === 'status-issue') ||
      (sf === 'offline' && cls === 'status-offline');
    var show = matchQ && matchS;
    row.style.display = show ? '' : 'none';
    // also hide the associated issues row
    var next = row.nextElementSibling;
    if (next && next.classList.contains('issues-row')) {{
      next.style.display = show ? (next.style.display === 'table-row' ? 'table-row' : 'none') : 'none';
    }}
  }});
}}
var sortDir = {{}};
function sortTable(col) {{
  var tbody = document.getElementById('table-body');
  var pairs = [];
  var rows = tbody.querySelectorAll('.agent-row');
  rows.forEach(function(row) {{
    var next = row.nextElementSibling;
    var issueRow = (next && next.classList.contains('issues-row')) ? next : null;
    pairs.push({{ agent: row, issues: issueRow }});
  }});
  var asc = !sortDir[col];
  sortDir = {{}};
  sortDir[col] = asc;
  // update header icons
  document.querySelectorAll('th').forEach(function(th, i) {{
    th.classList.remove('sorted');
    var icon = th.querySelector('.sort-icon');
    if (icon) icon.textContent = '↕';
  }});
  var ths = document.querySelectorAll('th');
  if (ths[col]) {{
    ths[col].classList.add('sorted');
    var icon = ths[col].querySelector('.sort-icon');
    if (icon) icon.textContent = asc ? '↑' : '↓';
  }}
  pairs.sort(function(a, b) {{
    var at = a.agent.querySelectorAll('td')[col];
    var bt = b.agent.querySelectorAll('td')[col];
    var av = at ? at.textContent.trim() : '';
    var bv = bt ? bt.textContent.trim() : '';
    return asc ? av.localeCompare(bv) : bv.localeCompare(av);
  }});
  pairs.forEach(function(p) {{
    tbody.appendChild(p.agent);
    if (p.issues) tbody.appendChild(p.issues);
  }});
}}
</script>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(description="Convert agent_report.json to HTML.")
    parser.add_argument("--input", default="agent_report.json", metavar="FILE")
    parser.add_argument("--output", default="agent_report.html", metavar="FILE")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        report = json.load(f)

    html = build_html(report)

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Generated {args.output}  ({len(report)} agents)")


if __name__ == "__main__":
    main()
