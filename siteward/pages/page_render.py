"""Page shell and grouped navigation for the local web interface."""

import html
import re
import secrets

CSS = """
body{font-family:system-ui,sans-serif;margin:0;color:#1c2733;background:#f6f7f8}
header{background:#14406b;color:#fff;padding:.7rem 1rem}
header nav,.links{display:flex;align-items:baseline;flex-wrap:wrap;gap:.2rem .8rem}
header nav{font-size:.9rem}
header a{color:#fff;text-decoration:none}
summary{cursor:pointer}
header summary,header a{display:block;padding:.4rem 0}
header summary{display:list-item}
header a:hover,summary:hover,[aria-current],.active{font-weight:700;
text-decoration:underline}
header details[open]{flex-basis:100%}
.links{padding:.4rem 0}
:focus-visible{outline:3px solid #ee9629;outline-offset:2px}
@media screen and (max-width:600px){
 header nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
 header summary{list-style-position:outside;margin-left:1rem}
 .today-actions,.today-actions tbody,.today-actions tr{display:block}
 .today-actions tr:first-child{position:absolute;clip-path:inset(100%)}
 .today-actions tr+tr{border-top:1px solid #d8dee4}
 .today-actions td{display:grid;grid-template-columns:5rem 1fr;border:none;
 padding:.25rem 0}
 .today-actions td:before{content:attr(data-label);color:#445367;font-weight:600}
 .card h2{margin-top:0}
 header details[open]{grid-column:1/-1}
 .links{display:grid}
 main{overflow-wrap:anywhere}
 .card{overflow-x:auto}
 h1{font-size:1.5rem}h2{font-size:1.15rem}
}
header b{font-size:1.2rem;margin-right:1.5rem}
main{max-width:1100px;margin:1rem auto;padding:0 1rem 3rem}
.card{background:#fff;border:1px solid 
#d8dee4;border-radius:8px;padding:1rem;margin:1rem 0}
table{border-collapse:collapse;width:100%;margin:.5rem 0}
th,td{border:1px solid #d8dee4;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:#eef2f6}
label{display:block;margin:.6rem 0 .2rem;font-weight:600}
input,select,textarea{width:100%;padding:.45rem;border:1px solid 
#b9c4cf;border-radius:4px;box-sizing:border-box}
input[type=checkbox],input[type=radio]{width:auto}
button{background:#14406b;color:#fff;border:0;border-radius:4px;padding:.55rem 
1.1rem;cursor:pointer;margin-top:.8rem}
.err{background:#fdecec;border:1px solid #d66;padding:.8rem;border-radius:8px}
.ok{background:#e8f5e9;border:1px solid #7a7;padding:.8rem;border-radius:8px}
.warn{background:#fff7e0;border:1px solid #d9b64a;padding:.8rem;border-radius:8px}
.overdue{color:#b00020;font-weight:700}
.small{color:#556;font-size:.9rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem}
img.photo{max-width:320px;border:1px solid #ccc;border-radius:6px}
@media print{header,form,.noprint{display:none}
body{background:#fff}main{max-width:none}}
"""


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


GROUPS = {
    "People": [
        ("/workers", "Workers"),
        ("/companies", "Companies"),
        ("/training", "Training"),
        ("/training-matrix", "Training matrix"),
        ("/toolbox", "Toolbox talks"),
        ("/subcontractor-orientation", "Subcontractor orientation"),
        ("/visitor-inductions", "Visitor inductions"),
        ("/visitors", "Visitors &amp; contractors"),
        ("/lone-workers", "Lone worker check-ins"),
        ("/ppe", "PPE issues"),
    ],
    "Inspections and actions": [
        ("/inspections", "Inspections"),
        ("/plan", "Inspection plan"),
        ("/actions", "Actions"),
        ("/safety-walk", "Safety walks"),
    ],
    "Incidents": [
        ("/incidents", "Injuries &amp; illnesses"),
        ("/hazards", "Near misses &amp; hazards"),
        ("/incident-followups", "Incident follow-ups"),
    ],
    "Permits and high-risk work": [
        ("/permits", "Permits"),
        ("/fire-watch", "Fire watch"),
        ("/confined-entries", "Confined-space entries"),
        ("/loto", "Lockout/tagout"),
        ("/jha", "Job hazard analyses"),
        ("/lifts", "Crane lift plans"),
        ("/excavations", "Excavations"),
        ("/scaffolds", "Scaffold tags"),
    ],
    "Equipment": [
        ("/equipment", "Equipment"),
        ("/ladders", "Ladders"),
        ("/gfci", "GFCI / assured grounding"),
        ("/first-aid", "First-aid kits"),
    ],
    "Site and emergency": [
        ("/sites", "Sites"),
        ("/chemicals", "Chemicals &amp; SDS"),
        ("/exposure", "Exposure monitoring"),
        ("/heat", "Heat readings"),
        ("/heat-plan", "Heat-plan checks"),
        ("/weather-stops", "Weather stoppages"),
        ("/emergency-card", "Emergency contacts"),
        ("/drills", "Emergency drills"),
        ("/committee", "Safety committee"),
    ],
    "Reports": [
        ("/hours", "Hours"),
        ("/reports", "Month-end"),
        ("/reports/quarter", "Quarterly report"),
        ("/reports/annual", "Annual report"),
        ("/reports/owner", "Owner report"),
        ("/year", "Year-end forms"),
    ],
    "Settings": [
        ("/settings", "Settings"),
        ("/import", "Import"),
        ("/corrections", "Corrections"),
    ],
}

BOARDS = {
    "/import": [
        ("/import-board", "Import board"),
        ("/pending-board", "Pending-import board"),
    ],
    "/workers": [("/worker-board", "Worker board")],
    "/companies": [("/company-board", "Company board")],
    "/inspections": [
        ("/inspection-board", "Inspection board"),
        ("/submitter-board", "Submitter board"),
        ("/returner-board", "Returner board"),
        ("/decision-board", "Decision board"),
        ("/evidence-board", "Evidence board"),
        ("/severity-board", "Severity board"),
        ("/location-board", "Location board"),
        ("/observer-board", "Observer board"),
    ],
    "/plan": [("/plan-board", "Plan board"), ("/completer-board", "Completer board")],
    "/actions": [
        ("/action-board", "Action board"),
        ("/owner-board", "Owner board"),
        ("/verifier-board", "Verifier board"),
        ("/action-history-board", "Action history board"),
    ],
    "/hazards": [
        ("/hazard-board", "Hazard board"),
        ("/reporter-board", "Reporter board"),
    ],
    "/training-matrix": [("/matrix-board", "Matrix board")],
    "/toolbox": [
        ("/toolbox-board", "Toolbox board"),
        ("/presenter-board", "Presenter board"),
        ("/topic-board", "Topic board"),
        ("/attendance-board", "Attendance board"),
    ],
    "/permits": [
        ("/permit-board", "Permit board"),
        ("/permit-events-board", "Permit events board"),
    ],
    "/fire-watch": [
        ("/fire-watch-board", "Fire-watch board"),
        ("/fire-watch-checker-board", "Fire-watch checker board"),
        ("/watcher-board", "Watcher board"),
    ],
    "/equipment": [
        ("/custody-board", "Custody board"),
        ("/inspector-board", "Inspector board"),
        ("/equipment-board", "Equipment board"),
        ("/equipment-kind-board", "Equipment kind board"),
        ("/electrical-board", "Electrical board"),
        ("/electrical-inspector-board", "Electrical inspector board"),
        ("/tool-board", "Tool board"),
    ],
    "/ladders": [("/ladder-board", "Ladder board")],
    "/jha": [
        ("/jha-board", "JHA board"),
        ("/reviewer-board", "Reviewer board"),
        ("/reviser-board", "Reviser board"),
        ("/signer-board", "Signer board"),
        ("/jha-history-board", "JHA history board"),
        ("/preparer-board", "Preparer board"),
        ("/fall-board", "Fall protection board"),
        ("/fall-checker-board", "Fall checker board"),
    ],
    "/chemicals": [
        ("/chemical-board", "Chemical storage board"),
        ("/sds-board", "SDS access board"),
        ("/label-board", "Container label board"),
    ],
    "/committee": [
        ("/committee-board", "Committee board"),
        ("/committee-decisions-board", "Committee decisions board"),
        ("/chair-board", "Chair board"),
        ("/attendee-board", "Attendee board"),
    ],
    "/drills": [
        ("/counter-board", "Counter board"),
        ("/muster-point-board", "Muster point board"),
        ("/assembly-point-board", "Assembly point board"),
        ("/drill-board", "Drill board"),
        ("/muster-board", "Muster roll board"),
        ("/scenario-board", "Scenario board"),
        ("/conductor-board", "Conductor board"),
    ],
    "/emergency-card": [
        ("/emergency-board", "Emergency board"),
        ("/contact-board", "Contact board"),
    ],
    "/subcontractor-orientation": [("/orientation-board", "Orientation board")],
    "/safety-walk": [
        ("/walk-board", "Safety walk board"),
        ("/walker-board", "Walker board"),
        ("/priority-board", "Priority board"),
        ("/finding-closer-board", "Finding closer board"),
    ],
    "/exposure": [
        ("/exposure-board", "Exposure board"),
        ("/sampler-board", "Sampler board"),
        ("/agent-board", "Agent board"),
        ("/exposure-history-board", "Exposure history board"),
    ],
    "/visitor-inductions": [
        ("/induction-board", "Induction board"),
        ("/inductor-board", "Inductor board"),
        ("/organisation-board", "Organisation board"),
    ],
    "/visitors": [
        ("/induction-confirmer-board", "Induction confirmer board"),
        ("/visitor-board", "Visitor board"),
        ("/gate-board", "Gate log board"),
        ("/host-board", "Host board"),
        ("/departure-recorder-board", "Departure recorder board"),
    ],
    "/lone-workers": [
        ("/lone-board", "Lone worker board"),
        ("/receiver-board", "Receiver board"),
    ],
    "/ppe": [("/ppe-board", "PPE board"), ("/ppe-item-board", "PPE item board")],
    "/confined-entries": [
        ("/confined-board", "Confined-space entry board"),
        ("/attendant-board", "Attendant board"),
        ("/exit-recorder-board", "Exit recorder board"),
        ("/entry-supervisor-board", "Entry supervisor board"),
        ("/readings-board", "Readings board"),
        ("/air-tester-board", "Air tester board"),
    ],
    "/loto": [
        ("/loto-board", "Lockout/tagout board"),
        ("/lock-owner-board", "Lock owner board"),
        ("/lock-releaser-board", "Lock releaser board"),
    ],
    "/first-aid": [
        ("/first-aid-board", "First-aid board"),
        ("/kit-checker-board", "Kit checker board"),
    ],
    "/gfci": [("/gfci-board", "GFCI board"), ("/tester-board", "Tester board")],
    "/lifts": [
        ("/lift-board", "Lift board"),
        ("/operator-board", "Operator board"),
        ("/crane-board", "Crane board"),
        ("/lift-director-board", "Lift director board"),
    ],
    "/excavations": [
        ("/excavation-board", "Excavation board"),
        ("/excavation-competent-board", "Excavation competent board"),
    ],
    "/heat": [("/heat-board", "Heat board"), ("/measurer-board", "Measurer board")],
    "/heat-plan": [
        ("/heat-plan-board", "Heat-plan board"),
        ("/heat-plan-checker-board", "Heat-plan checker board"),
    ],
    "/scaffolds": [
        ("/scaffold-board", "Scaffold board"),
        ("/scaffold-competent-board", "Scaffold competent person board"),
    ],
    "/weather-stops": [
        ("/weather-board", "Weather board"),
        ("/decider-board", "Decider board"),
    ],
    "/incident-followups": [
        ("/followup-board", "Follow-up board"),
        ("/followup-doer-board", "Follow-up doer board"),
    ],
    "/reports": [
        ("/issued-board", "Issued-reports board"),
        ("/issuer-board", "Issuer board"),
    ],
    "/year": [
        ("/year-board", "Year board"),
        ("/certifier-board", "Certifier board"),
        ("/ita-board", "ITA board"),
    ],
    "/sites": [("/site-board", "Site board")],
    "/settings": [("/manager-board", "Manager board")],
    "/corrections": [("/corrections-board", "Corrections board")],
    "/training": [
        ("/training-board", "Training board"),
        ("/trainer-board", "Trainer board"),
    ],
    "/incidents": [
        ("/case-board", "Case board"),
        ("/treatment-facility-board", "Treatment facility board"),
    ],
    "/hours": [("/hours-board", "Hours board")],
}


def navigation(path: str) -> tuple[str, str]:
    """Keep related boards with their register, including on detail pages."""
    current = "/" + path.strip("/").split("/")[0]
    if current in ("/forms", "/ita"):
        current = "/year"
    if path.startswith("/reports/"):
        current = next(
            (
                url
                for url, _ in GROUPS["Reports"]
                if path.split("/")[:3] == url.split("/")
            ),
            current,
        )
    parent = next(
        (
            url
            for url, items in BOARDS.items()
            if any(current == board for board, _ in items)
        ),
        current,
    )

    def link(url: str, label: str) -> str:
        mark = ' aria-current="page"' if url == current else ""
        return f'<a href="{url}"{mark}>{label}</a>'

    nav = '<nav aria-label="Main"><b>Siteward</b>' + link("/", "Today")
    boards = ""
    for group, items in GROUPS.items():
        active = ""
        for url, label in items:
            if url != parent:
                continue
            active = ' class="active"'
            if url in BOARDS:
                related = "".join(link(*item) for item in BOARDS[url])
                back = link(url, label) if current != parent else ""
                boards = (
                    f'<details class="noprint"><summary>{label} boards</summary>'
                    f'<div class="links">{back}{related}</div></details>'
                )
        links = "".join(link(*item) for item in items)
        nav += (
            f'<details name="menu"><summary{active}>{group}</summary>'
            f'<div class="links">{links}</div></details>'
        )
    return nav + "</nav>", boards


def page(title: str, body: str, csrf_token: str = "", path: str = "") -> bytes:
    if csrf_token:
        # Every rendered POST form also carries its own one-time
        # submit token: resubmitting the same page (refresh, back
        # button, double click) is refused by name instead of
        # recording twice. A fresh rendering gets a fresh token.
        def _form_fields(match: re.Match[str]) -> str:
            return (
                match.group(1)
                + '<input type="hidden" name="csrf_token" value="'
                + csrf_token
                + '"><input type="hidden" name="submit_token" value="'
                + secrets.token_hex(16)
                + '">'
            )

        body = re.sub(
            r"(<form\b[^>]*method=['\"]post['\"][^>]*>)",
            _form_fields,
            body,
            flags=re.I,
        )
    nav, boards = navigation(path)
    return (
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{esc(title)} — Siteward</title><style>{CSS}</style></head>"
        f"<body><header>{nav}</header><main>{boards}{body}"
        f"</main></body></html>"
    ).encode()
