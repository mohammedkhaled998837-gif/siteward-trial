"""Page shell rendering, split from common.py move-only."""

import html
import re
import secrets

CSS = """
body{font-family:system-ui,sans-serif;margin:0;color:#1c2733;background:#f6f7f8}
header{background:#14406b;color:#fff;padding:.7rem 1rem}
header a{color:#fff;margin-right:1rem;text-decoration:none}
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


def page(title: str, body: str, csrf_token: str = "") -> bytes:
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
    nav = "".join(
        f'<a href="{href}">{label}</a>'
        for href, label in [
            ("/", "Today"),
            ("/import", "Import"),
            ("/import-board", "Import board"),
            ("/pending-board", "Pending-import board"),
            ("/readings-board", "Readings board"),
            ("/air-tester-board", "Air tester board"),
            ("/workers", "Workers"),
            ("/worker-board", "Worker board"),
            ("/companies", "Companies"),
            ("/company-board", "Company board"),
            ("/inspections", "Inspections"),
            ("/inspection-board", "Inspection board"),
            ("/submitter-board", "Submitter board"),
            ("/returner-board", "Returner board"),
            ("/decision-board", "Decision board"),
            ("/plan", "Inspection plan"),
            ("/plan-board", "Plan board"),
            ("/completer-board", "Completer board"),
            ("/actions", "Actions"),
            ("/action-board", "Action board"),
            ("/owner-board", "Owner board"),
            ("/verifier-board", "Verifier board"),
            ("/action-history-board", "Action history board"),
            ("/hazards", "Near misses &amp; hazards"),
            ("/hazard-board", "Hazard board"),
            ("/incidents", "Injuries &amp; illnesses"),
            ("/training", "Training"),
            ("/training-matrix", "Training matrix"),
            ("/matrix-board", "Matrix board"),
            ("/toolbox", "Toolbox talks"),
            ("/toolbox-board", "Toolbox board"),
            ("/permits", "Permits"),
            ("/permit-board", "Permit board"),
            ("/permit-events-board", "Permit events board"),
            ("/fire-watch", "Fire watch"),
            ("/fire-watch-board", "Fire-watch board"),
            ("/fire-watch-checker-board", "Fire-watch checker board"),
            ("/watcher-board", "Watcher board"),
            ("/equipment", "Equipment"),
            ("/equipment-board", "Equipment board"),
            ("/equipment-kind-board", "Equipment kind board"),
            ("/ladders", "Ladders"),
            ("/ladder-board", "Ladder board"),
            ("/jha", "Job hazard analyses"),
            ("/jha-board", "JHA board"),
            ("/reviewer-board", "Reviewer board"),
            ("/reviser-board", "Reviser board"),
            ("/signer-board", "Signer board"),
            ("/jha-history-board", "JHA history board"),
            ("/preparer-board", "Preparer board"),
            ("/chemicals", "Chemicals &amp; SDS"),
            ("/chemical-board", "Chemical storage board"),
            ("/sds-board", "SDS access board"),
            ("/label-board", "Container label board"),
            ("/committee", "Safety committee"),
            ("/committee-board", "Committee board"),
            ("/committee-decisions-board", "Committee decisions board"),
            ("/chair-board", "Chair board"),
            ("/drills", "Emergency drills"),
            ("/drill-board", "Drill board"),
            ("/scenario-board", "Scenario board"),
            ("/emergency-card", "Emergency contacts"),
            ("/emergency-board", "Emergency board"),
            ("/subcontractor-orientation", "Subcontractor orientation"),
            ("/orientation-board", "Orientation board"),
            ("/safety-walk", "Safety walks"),
            ("/walk-board", "Safety walk board"),
            ("/walker-board", "Walker board"),
            ("/priority-board", "Priority board"),
            ("/finding-closer-board", "Finding closer board"),
            ("/exposure", "Exposure monitoring"),
            ("/exposure-board", "Exposure board"),
            ("/sampler-board", "Sampler board"),
            ("/agent-board", "Agent board"),
            ("/exposure-history-board", "Exposure history board"),
            ("/visitor-inductions", "Visitor inductions"),
            ("/induction-board", "Induction board"),
            ("/inductor-board", "Inductor board"),
            ("/organisation-board", "Organisation board"),
            ("/visitors", "Visitors &amp; contractors"),
            ("/visitor-board", "Visitor board"),
            ("/gate-board", "Gate log board"),
            ("/muster-board", "Muster roll board"),
            ("/lone-workers", "Lone worker check-ins"),
            ("/lone-board", "Lone worker board"),
            ("/receiver-board", "Receiver board"),
            ("/ppe", "PPE issues"),
            ("/ppe-board", "PPE board"),
            ("/ppe-item-board", "PPE item board"),
            ("/confined-entries", "Confined-space entries"),
            ("/confined-board", "Confined-space entry board"),
            ("/attendant-board", "Attendant board"),
            ("/exit-recorder-board", "Exit recorder board"),
            ("/entry-supervisor-board", "Entry supervisor board"),
            ("/loto", "Lockout/tagout"),
            ("/loto-board", "Lockout/tagout board"),
            ("/lock-owner-board", "Lock owner board"),
            ("/lock-releaser-board", "Lock releaser board"),
            ("/first-aid", "First-aid kits"),
            ("/first-aid-board", "First-aid board"),
            ("/kit-checker-board", "Kit checker board"),
            ("/gfci", "GFCI / assured grounding"),
            ("/gfci-board", "GFCI board"),
            ("/tester-board", "Tester board"),
            ("/training-board", "Training board"),
            ("/trainer-board", "Trainer board"),
            ("/case-board", "Case board"),
            ("/treatment-facility-board", "Treatment facility board"),
            ("/electrical-board", "Electrical board"),
            ("/electrical-inspector-board", "Electrical inspector board"),
            ("/tool-board", "Tool board"),
            ("/lifts", "Crane lift plans"),
            ("/lift-board", "Lift board"),
            ("/operator-board", "Operator board"),
            ("/crane-board", "Crane board"),
            ("/lift-director-board", "Lift director board"),
            ("/excavations", "Excavations"),
            ("/excavation-board", "Excavation board"),
            ("/excavation-competent-board", "Excavation competent board"),
            ("/fall-board", "Fall protection board"),
            ("/fall-checker-board", "Fall checker board"),
            ("/heat", "Heat readings"),
            ("/heat-board", "Heat board"),
            ("/measurer-board", "Measurer board"),
            ("/heat-plan", "Heat-plan checks"),
            ("/heat-plan-board", "Heat-plan board"),
            ("/heat-plan-checker-board", "Heat-plan checker board"),
            ("/hours-board", "Hours board"),
            ("/scaffolds", "Scaffold tags"),
            ("/scaffold-board", "Scaffold board"),
            ("/scaffold-competent-board", "Scaffold competent person board"),
            ("/weather-stops", "Weather stoppages"),
            ("/weather-board", "Weather board"),
            ("/decider-board", "Decider board"),
            ("/incident-followups", "Incident follow-ups"),
            ("/followup-board", "Follow-up board"),
            ("/followup-doer-board", "Follow-up doer board"),
            ("/reports", "Month-end"),
            ("/issued-board", "Issued-reports board"),
            ("/issuer-board", "Issuer board"),
            ("/year", "Year-end forms"),
            ("/year-board", "Year board"),
            ("/certifier-board", "Certifier board"),
            ("/ita-board", "ITA board"),
            ("/sites", "Sites"),
            ("/site-board", "Site board"),
            ("/manager-board", "Manager board"),
            ("/evidence-board", "Evidence board"),
            ("/custody-board", "Custody board"),
            ("/severity-board", "Severity board"),
            ("/location-board", "Location board"),
            ("/observer-board", "Observer board"),
            ("/presenter-board", "Presenter board"),
            ("/topic-board", "Topic board"),
            ("/attendee-board", "Attendee board"),
            ("/reporter-board", "Reporter board"),
            ("/attendance-board", "Attendance board"),
            ("/contact-board", "Contact board"),
            ("/conductor-board", "Conductor board"),
            ("/assembly-point-board", "Assembly point board"),
            ("/host-board", "Host board"),
            ("/departure-recorder-board", "Departure recorder board"),
            ("/induction-confirmer-board", "Induction confirmer board"),
            ("/muster-point-board", "Muster point board"),
            ("/counter-board", "Counter board"),
            ("/inspector-board", "Inspector board"),
            ("/corrections", "Corrections"),
            ("/corrections-board", "Corrections board"),
            ("/settings", "Settings"),
        ]
    )
    return (
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{esc(title)} — Siteward</title><style>{CSS}</style></head>"
        f"<body><header><b>Siteward</b>{nav}</header><main>{body}"
        f"</main></body></html>"
    ).encode()
