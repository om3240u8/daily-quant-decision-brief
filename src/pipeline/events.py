"""
High-impact event calendar.
Dates are official release/meeting schedule (not market prices).
Refresh after each FOMC / when BLS-BEA calendars roll.
Last refreshed: 2026-12-17 from BLS / BEA / Fed official schedules (next FOMC Jan 26-27 2027).
"""

from datetime import datetime, timedelta

EVENTS = [
    {
        "date": "2026-12-23",
        "event": "GDP 3rd estimate (Q3) + PCE (Nov)",
        "region": "US",
        "impact": "High",
        "notes": "08:30 ET · BEA",
    },
    {
        "date": "2027-01-05",
        "event": "JOLTS (Nov)",
        "region": "US",
        "impact": "Med-High",
        "notes": "10:00 ET · BLS",
    },
    {
        "date": "2027-01-08",
        "event": "US Employment Report (NFP, Dec)",
        "region": "US",
        "impact": "High",
        "notes": "08:30 ET · BLS",
    },
    {
        "date": "2027-01-13",
        "event": "US CPI (December)",
        "region": "US",
        "impact": "High",
        "notes": "08:30 ET · BLS",
    },
    {
        "date": "2027-01-14",
        "event": "US PPI (December)",
        "region": "US",
        "impact": "Med-High",
        "notes": "08:30 ET · BLS",
    },
    {
        "date": "2027-01-15",
        "event": "Advance Retail Sales (Dec)",
        "region": "US",
        "impact": "Med",
        "notes": "08:30 ET · Census",
    },
    {
        "date": "2027-01-27",
        "event": "FOMC decision",
        "region": "US",
        "impact": "High",
        "notes": "14:00 ET · no SEP · Jan 26-27 meeting",
    },
]


def get_upcoming_events(days_ahead: int = 30) -> list:
    today = datetime.now().date()
    upcoming = []
    for e in EVENTS:
        try:
            d = datetime.strptime(e["date"], "%Y-%m-%d").date()
            if today <= d <= today + timedelta(days=days_ahead):
                upcoming.append(e)
        except Exception:
            continue
    return sorted(upcoming, key=lambda x: x["date"])


def events_to_html(events: list) -> str:
    if not events:
        return "<p style='color:var(--muted)'>No high-impact events in the immediate window.</p>"

    rows = ""
    for e in events:
        impact_color = "#f85149" if e["impact"] == "High" else "#d29922"
        rows += f"""
        <tr>
          <td>{e['date'][5:]}</td>
          <td>{e['event']}</td>
          <td>{e['region']}</td>
          <td style='color:{impact_color};font-weight:600'>{e['impact']}</td>
          <td style='color:var(--muted);font-size:0.8rem'>{e.get('notes','')}</td>
        </tr>"""
    return f"""
    <div class='table-scroll'>
    <table>
      <thead>
        <tr><th>Date</th><th>Event</th><th>Region</th><th>Impact</th><th>Notes</th></tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
    </div>
    """
