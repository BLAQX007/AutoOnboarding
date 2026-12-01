import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from database import get_conn, init_db
from engine import load_roles, offboard_employee, provision_employee


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AutoOnboard - Zero-Touch IAM Provisioning", lifespan=lifespan)


class OnboardPayload(BaseModel):
    full_name: str
    department: str


def render_page(banner_title: str = "", ticket_note: str = "", is_error: bool = False) -> str:
    roles = load_roles()
    dept_options = "".join(f'<option value="{d}">{d}</option>' for d in roles.keys())

    with get_conn() as conn:
        employees = conn.execute(
            "SELECT * FROM employees ORDER BY status ASC, updated_at DESC"
        ).fetchall()
        audits = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT 15"
        ).fetchall()

    emp_rows = ""
    for e in employees:
        groups = ", ".join(json.loads(e["ad_groups"])) or "None"
        licenses = ", ".join(json.loads(e["licenses"])) or "None"
        is_active = e["status"] == "Active"
        badge = (
            '<span class="badge active">Active</span>'
            if is_active
            else '<span class="badge disabled">Disabled</span>'
        )
        action_btn = (
            f'<form method="post" action="/ui/offboard" style="margin:0;">'
            f'<input type="hidden" name="username" value="{e["username"]}">'
            f'<button type="submit" class="btn-danger">Offboard & Revoke</button></form>'
            if is_active
            else '<span class="muted">Access Revoked</span>'
        )
        emp_rows += f"""
        <tr>
            <td><strong>{e['full_name']}</strong><br><span class="muted">{e['email']}</span></td>
            <td>{e['department']}<br><span class="muted">{e['ou_path']}</span></td>
            <td>{groups}</td>
            <td>{licenses}</td>
            <td>{badge}</td>
            <td>{action_btn}</td>
        </tr>
        """

    if not emp_rows:
        emp_rows = '<tr><td colspan="6" class="muted" style="text-align:center;">No employees provisioned yet. Submit a new hire above!</td></tr>'

    audit_rows = "".join(
        f"<tr><td class='muted'>{a['timestamp']}</td><td><strong>{a['action']}</strong></td>"
        f"<td>{a['username']}</td><td>{a['details']}</td></tr>"
        for a in audits
    ) or '<tr><td colspan="4" class="muted" style="text-align:center;">No audit events recorded yet.</td></tr>'

    banner_html = ""
    if banner_title:
        cls = "banner error" if is_error else "banner success"
        note_block = f"<pre>{ticket_note}</pre>" if ticket_note else ""
        banner_html = f'<div class="{cls}"><strong>{banner_title}</strong>{note_block}</div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>AutoOnboard - Zero-Touch IAM & RBAC Engine</title>
<style>
  body {{ background:#12161f; color:#e6edf3; font-family:'Segoe UI',sans-serif; margin:0; padding:24px; }}
  .container {{ max-width:1150px; margin:0 auto; }}
  h1 {{ color:#58a6ff; margin-bottom:4px; }}
  .sub {{ color:#8b949e; margin-top:0; margin-bottom:20px; font-size:14px; }}
  .card {{ background:#1c2230; border:1px solid #262f42; border-radius:8px; padding:18px; margin-bottom:20px; }}
  .row {{ display:flex; gap:12px; flex-wrap:wrap; align-items:end; }}
  label {{ display:block; font-size:12px; color:#8b949e; margin-bottom:4px; }}
  input, select {{ background:#0d1117; color:#e6edf3; border:1px solid #30363d; padding:8px 12px; border-radius:6px; font-size:14px; }}
  button {{ background:#238636; color:#fff; border:none; padding:9px 16px; border-radius:6px; font-weight:600; cursor:pointer; }}
  button:hover {{ background:#2ea043; }}
  .btn-danger {{ background:#da3633; padding:6px 12px; font-size:12px; }}
  .btn-danger:hover {{ background:#f85149; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ text-align:left; padding:10px; border-bottom:1px solid #262f42; vertical-align:top; }}
  th {{ color:#58a6ff; background:#262f42; }}
  .muted {{ color:#8b949e; font-size:12px; }}
  .badge {{ padding:3px 8px; border-radius:12px; font-size:11px; font-weight:700; }}
  .badge.active {{ background:rgba(126,231,135,0.15); color:#7ee787; }}
  .badge.disabled {{ background:rgba(248,81,73,0.15); color:#f85149; }}
  .banner {{ padding:14px; border-radius:8px; margin-bottom:20px; border:1px solid; }}
  .banner.success {{ background:#0d1117; border-color:#7ee787; color:#7ee787; }}
  .banner.error {{ background:#0d1117; border-color:#f85149; color:#f85149; }}
  pre {{ background:#161b22; color:#c9d1d9; padding:10px; border-radius:6px; overflow-x:auto; font-size:12px; margin-top:8px; }}
</style>
</head>
<body>
<div class="container">
  <h1>AutoOnboard</h1>
  <p class="sub">Zero-Touch User Provisioning, Declarative RBAC & One-Click Security Offboarding</p>

  {banner_html}

  <div class="card">
    <h3 style="margin-top:0;">HR New-Hire Provisioning Trigger</h3>
    <form method="post" action="/ui/onboard" class="row">
      <div>
        <label>Employee Full Name</label>
        <input type="text" name="full_name" placeholder="e.g. Elena Petrova" required>
      </div>
      <div>
        <label>Department (RBAC Profile)</label>
        <select name="department">{dept_options}</select>
      </div>
      <div>
        <button type="submit">Provision Account & Assign RBAC</button>
      </div>
    </form>
  </div>

  <div class="card">
    <h3 style="margin-top:0;">Directory & Access Registry</h3>
    <table>
      <thead>
        <tr>
          <th>Employee</th>
          <th>Department & AD OU</th>
          <th>Security Groups</th>
          <th>Assigned Licenses</th>
          <th>Status</th>
          <th>Lifecycle Action</th>
        </tr>
      </thead>
      <tbody>{emp_rows}</tbody>
    </table>
  </div>

  <div class="card">
    <h3 style="margin-top:0;">Immutable Security Audit Log</h3>
    <table>
      <thead>
        <tr><th>Timestamp</th><th>Action</th><th>Account</th><th>Details</th></tr>
      </thead>
      <tbody>{audit_rows}</tbody>
    </table>
  </div>
</div>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return render_page()


@app.post("/ui/onboard", response_class=HTMLResponse)
def ui_onboard(full_name: str = Form(...), department: str = Form(...)):
    try:
        res = provision_employee(full_name, department)
        title = (
            f"Provisioned {res['username']} (copy ticket summary below)"
            if res["mode"] == "created"
            else f"Idempotent Sync: {res['username']} already existed — RBAC verified safely"
        )
        return render_page(banner_title=title, ticket_note=res["ticket_note"])
    except ValueError as e:
        return render_page(banner_title=str(e), is_error=True)


@app.post("/ui/offboard", response_class=HTMLResponse)
def ui_offboard(username: str = Form(...)):
    try:
        res = offboard_employee(username)
        return render_page(
            banner_title=f"Offboarded {res['username']} — all access revoked",
            ticket_note=res["ticket_note"],
        )
    except ValueError as e:
        return render_page(banner_title=str(e), is_error=True)


# --- JSON Webhook Endpoints (for HR systems / curl / Swagger UI at /docs) ---
@app.post("/api/onboard")
def api_onboard(payload: OnboardPayload):
    try:
        return provision_employee(payload.full_name, payload.department)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/offboard/{username}")
def api_offboard(username: str):
    try:
        return offboard_employee(username)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
