"""
report_generator.py
Renders compliance check results as a screenshot-worthy HTML report card.
"""

import json
import sys
from jinja2 import Environment, BaseLoader

from compliance_checker import ComplianceChecker

RING_CIRCUMFERENCE = 326.7  # 2 * pi * r, where r = 52

STATUS_PALETTE = {
    "COMPLIANT":     {"bg": "#dcfce7", "text": "#15803d", "ring": "#22c55e"},
    "NEEDS WORK":    {"bg": "#fef9c3", "text": "#a16207", "ring": "#eab308"},
    "NON-COMPLIANT": {"bg": "#fee2e2", "text": "#b91c1c", "ring": "#ef4444"},
}


def _status(score: float) -> str:
    if score >= 80:
        return "COMPLIANT"
    if score >= 60:
        return "NEEDS WORK"
    return "NON-COMPLIANT"


def _ring_dasharray(score: float) -> str:
    """Returns SVG stroke-dasharray value for a progress ring at the given score."""
    filled = (score / 100) * RING_CIRCUMFERENCE
    return f"{filled:.1f} {RING_CIRCUMFERENCE:.1f}"


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>EU AI Act Compliance Report</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: #f1f5f9;
      color: #0f172a;
      padding: 48px 24px;
    }

    .page { max-width: 980px; margin: 0 auto; }

    /* ── Header ── */
    .header { margin-bottom: 28px; }
    .eyebrow {
      font-size: 11px; font-weight: 600; letter-spacing: 0.12em;
      text-transform: uppercase; color: #64748b; margin-bottom: 6px;
    }
    .title { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
    .query-box {
      margin-top: 14px; background: white;
      border-left: 4px solid #3b82f6; border-radius: 0 8px 8px 0;
      padding: 12px 16px; font-size: 13.5px; color: #475569; line-height: 1.5;
      box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }
    .query-label { font-weight: 600; color: #334155; margin-right: 6px; }

    /* ── Overall card ── */
    .overall-card {
      background: white; border-radius: 20px; padding: 32px 36px;
      margin-bottom: 20px; display: flex; align-items: center; gap: 36px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.07), 0 6px 24px rgba(0,0,0,0.04);
    }
    .overall-score-wrap { display: flex; align-items: baseline; gap: 6px; }
    .overall-score-num {
      font-size: 84px; font-weight: 800; letter-spacing: -0.05em; line-height: 1;
      color: {{ overall_palette.text }};
    }
    .overall-score-denom { font-size: 24px; font-weight: 600; color: #94a3b8; }
    .overall-right { flex: 1; }
    .overall-badge {
      display: inline-flex; align-items: center; gap: 7px;
      padding: 5px 14px; border-radius: 999px; margin-bottom: 10px;
      font-size: 11px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase;
      background: {{ overall_palette.bg }}; color: {{ overall_palette.text }};
    }
    .badge-dot {
      width: 7px; height: 7px; border-radius: 50%;
      background: {{ overall_palette.text }};
    }
    .overall-label { font-size: 18px; font-weight: 700; margin-bottom: 5px; }
    .overall-sub { font-size: 13px; color: #64748b; line-height: 1.6; }

    /* ── Pillar cards ── */
    .pillars { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 20px; }

    .pillar-card {
      background: white; border-radius: 20px; padding: 24px;
      box-shadow: 0 1px 3px rgba(0,0,0,0.07), 0 6px 24px rgba(0,0,0,0.04);
    }
    .pillar-top {
      display: flex; align-items: center; gap: 14px;
      margin-bottom: 16px; padding-bottom: 16px;
      border-bottom: 1px solid #f1f5f9;
    }
    .ring-bg   { fill: none; stroke: #f1f5f9; stroke-width: 9; }
    .ring-fill {
      fill: none; stroke-width: 9; stroke-linecap: round;
      transform: rotate(-90deg); transform-origin: 50% 50%;
    }
    .ring-text {
      font-size: 26px; font-weight: 800;
      fill: #0f172a; text-anchor: middle; dominant-baseline: central;
    }
    .pillar-meta { flex: 1; min-width: 0; }
    .pillar-name { font-size: 13px; font-weight: 700; line-height: 1.3; margin-bottom: 6px; }
    .pillar-badge {
      display: inline-block; padding: 3px 10px; border-radius: 999px;
      font-size: 10px; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase;
    }
    .pillar-counts { font-size: 11.5px; color: #94a3b8; margin-top: 5px; }

    /* ── Check items ── */
    .checks { list-style: none; }
    .check-item {
      display: flex; align-items: flex-start; gap: 9px;
      padding: 7px 0; font-size: 12.5px; line-height: 1.45;
      border-bottom: 1px solid #f8fafc;
    }
    .check-item:last-child { border-bottom: none; }
    .check-icon {
      flex-shrink: 0; width: 17px; height: 17px; border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      font-size: 9px; font-weight: 800; margin-top: 1px;
    }
    .pass .check-icon { background: #dcfce7; color: #15803d; }
    .fail .check-icon { background: #fee2e2; color: #b91c1c; }
    .pass .check-text { color: #334155; }
    .fail .check-text { color: #94a3b8; }

    /* ── Footer ── */
    .footer { text-align: center; font-size: 11px; color: #94a3b8; padding-top: 4px; line-height: 1.9; }
    .footer strong { color: #64748b; }
  </style>
</head>
<body>
<div class="page">

  <!-- Header -->
  <div class="header">
    <div class="eyebrow">pharma-ai-compliance-checker</div>
    <h1 class="title">EU AI Act Compliance Report</h1>
    <div class="query-box">
      <span class="query-label">Query:</span>{{ query }}
    </div>
  </div>

  <!-- Overall score -->
  <div class="overall-card">
    <div>
      <div class="overall-score-wrap">
        <span class="overall-score-num">{{ overall_score }}</span>
        <span class="overall-score-denom">/100</span>
      </div>
    </div>
    <div class="overall-right">
      <div class="overall-badge">
        <div class="badge-dot"></div>{{ overall_status }}
      </div>
      <div class="overall-label">Overall Compliance Score</div>
      <div class="overall-sub">
        Assessed against EU AI Act (Regulation 2024/1689)<br>
        3 pillars &mdash; {{ total_checks }} individual compliance checks
      </div>
    </div>
  </div>

  <!-- Pillar cards -->
  <div class="pillars">
    {% for p in pillars %}
    <div class="pillar-card">
      <div class="pillar-top">
        <svg width="72" height="72" viewBox="0 0 120 120" style="flex-shrink:0">
          <circle class="ring-bg"  cx="60" cy="60" r="52"/>
          <circle class="ring-fill" cx="60" cy="60" r="52"
            stroke="{{ p.palette.ring }}"
            stroke-dasharray="{{ p.ring }}"/>
          <text class="ring-text" x="60" y="60">{{ p.score|int }}</text>
        </svg>
        <div class="pillar-meta">
          <div class="pillar-name">{{ p.name }}</div>
          <span class="pillar-badge" style="background:{{ p.palette.bg }};color:{{ p.palette.text }}">
            {{ p.status }}
          </span>
          <div class="pillar-counts">{{ p.passed }}/{{ p.total }} checks passed</div>
        </div>
      </div>
      <ul class="checks">
        {% for name, passed in p.checks.items() %}
        <li class="check-item {{ 'pass' if passed else 'fail' }}">
          <div class="check-icon">{{ "&#10003;" if passed else "&#10007;" }}</div>
          <span class="check-text">{{ name }}</span>
        </li>
        {% endfor %}
      </ul>
    </div>
    {% endfor %}
  </div>

  <!-- Footer -->
  <div class="footer">
    Generated by <strong>pharma-ai-compliance-checker</strong> &nbsp;&bull;&nbsp;
    EU AI Act Regulation 2024/1689<br>
    Art.&nbsp;9 Risk Management &middot; Art.&nbsp;14 Human Oversight &middot; Art.&nbsp;13 Transparency
  </div>

</div>
</body>
</html>"""


def generate_report(
    report_data: dict,
    output_path: str = "sample_outputs/sample_report.html",
) -> str:
    # Pre-compute all display data in Python — template stays logic-free
    pillar_display = []
    for p in report_data["pillars"]:
        st = _status(p.score)
        pillar_display.append({
            "name":    p.name,
            "score":   p.score,
            "status":  st,
            "palette": STATUS_PALETTE[st],
            "checks":  p.checks,
            "passed":  p.passed,
            "total":   p.total,
            "ring":    _ring_dasharray(p.score),
        })

    overall_status = report_data["overall_status"]
    total_checks = sum(p["total"] for p in pillar_display)

    env = Environment(loader=BaseLoader())
    tmpl = env.from_string(TEMPLATE)
    html = tmpl.render(
        query=report_data["query"],
        overall_score=int(report_data["overall_score"]),
        overall_status=overall_status,
        overall_palette=STATUS_PALETTE[overall_status],
        pillars=pillar_display,
        total_checks=total_checks,
    )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"  Report written: {output_path}")
    return output_path


if __name__ == "__main__":
    input_path  = sys.argv[1] if len(sys.argv) > 1 else "sample_outputs/pharma_rag_output.json"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "sample_outputs/sample_report.html"

    with open(input_path) as f:
        data = json.load(f)

    checker = ComplianceChecker()
    report  = checker.check(data)
    generate_report(report, output_path)
