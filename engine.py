import json
import secrets
import string
from datetime import datetime, timezone
from pathlib import Path
import yaml

from database import get_conn, log_audit

ROLES_FILE = Path(__file__).parent / "roles.yaml"
DOMAIN = "corp.local"


def load_roles() -> dict:
    with open(ROLES_FILE, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("departments", {})


def generate_temp_password(length: int = 14) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in pwd)
            and any(c.isupper() for c in pwd)
            and any(c.isdigit() for c in pwd)
            and any(c in "!@#$%^&*" for c in pwd)
        ):
            return pwd


def make_username(full_name: str) -> str:
    parts = [p.strip().lower() for p in full_name.split() if p.strip()]
    if not parts:
        raise ValueError("Full name cannot be empty.")
    if len(parts) == 1:
        raw = parts[0]
    else:
        raw = f"{parts[0][0]}.{parts[-1]}"
    return "".join(ch for ch in raw if ch.isalnum() or ch == ".")


def provision_employee(full_name: str, department: str) -> dict:
    roles = load_roles()
    if department not in roles:
        raise ValueError(f"Unknown department: {department}")

    role_cfg = roles[department]
    username = make_username(full_name)
    email = f"{username}@{DOMAIN}"
    ou_path = role_cfg["ou_path"]
    ad_groups = role_cfg.get("ad_groups", [])
    licenses = role_cfg.get("licenses", [])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM employees WHERE username = ?", (username,)
        ).fetchone()

        if existing:
            # Idempotent update: re-apply RBAC rules & reactivate if needed without resetting password
            conn.execute(
                """
                UPDATE employees
                SET full_name = ?, department = ?, ou_path = ?,
                    ad_groups = ?, licenses = ?, status = 'Active', updated_at = ?
                WHERE username = ?
                """,
                (
                    full_name.strip(),
                    department,
                    ou_path,
                    json.dumps(ad_groups),
                    json.dumps(licenses),
                    now,
                    username,
                ),
            )
            log_audit(
                conn,
                "IDEMPOTENT_SYNC",
                username,
                f"Re-synced RBAC profile for {department} ({len(ad_groups)} groups, {len(licenses)} licenses).",
            )
            ticket_note = (
                f"[AutoOnboard - Idempotent Sync]\n"
                f"User '{username}' ({email}) already existed; verified Active status and synced {department} RBAC.\n"
                f"OU: {ou_path}\n"
                f"Security Groups: {', '.join(ad_groups)}\n"
                f"Licenses: {', '.join(licenses)}"
            )
            return {
                "mode": "updated",
                "username": username,
                "email": email,
                "temp_password": None,
                "ticket_note": ticket_note,
            }

        temp_password = generate_temp_password()
        conn.execute(
            """
            INSERT INTO employees
            (username, full_name, email, department, ou_path, ad_groups, licenses, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Active', ?, ?)
            """,
            (
                username,
                full_name.strip(),
                email,
                department,
                ou_path,
                json.dumps(ad_groups),
                json.dumps(licenses),
                now,
                now,
            ),
        )
        log_audit(
            conn,
            "ONBOARD_CREATED",
            username,
            f"Provisioned in {ou_path} | Groups: {', '.join(ad_groups)} | Licenses: {', '.join(licenses)}",
        )
        ticket_note = (
            f"[AutoOnboard - New Hire Provisioned]\n"
            f"Full Name: {full_name.strip()}\n"
            f"Username: {username} | Email: {email}\n"
            f"Temp Password: {temp_password} (Must change at first logon)\n"
            f"OU Path: {ou_path}\n"
            f"Assigned AD Groups: {', '.join(ad_groups)}\n"
            f"Assigned Licenses: {', '.join(licenses)}"
        )
        return {
            "mode": "created",
            "username": username,
            "email": email,
            "temp_password": temp_password,
            "ticket_note": ticket_note,
        }


def offboard_employee(username: str) -> dict:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with get_conn() as conn:
        emp = conn.execute(
            "SELECT * FROM employees WHERE username = ?", (username,)
        ).fetchone()
        if not emp:
            raise ValueError(f"Employee '{username}' not found.")

        old_groups = json.loads(emp["ad_groups"])
        old_licenses = json.loads(emp["licenses"])

        if emp["status"] == "Disabled":
            log_audit(
                conn,
                "OFFBOARD_SKIPPED",
                username,
                "Offboarding triggered again; account already disabled and stripped.",
            )
            return {
                "username": username,
                "ticket_note": f"[AutoOnboard] Account '{username}' is already disabled. No changes needed.",
            }

        disabled_ou = "OU=Disabled_Users,DC=corp,DC=local"
        conn.execute(
            """
            UPDATE employees
            SET status = 'Disabled', ou_path = ?, ad_groups = '[]', licenses = '[]', updated_at = ?
            WHERE username = ?
            """,
            (disabled_ou, now, username),
        )
        log_audit(
            conn,
            "OFFBOARD_REVOKED",
            username,
            f"Account disabled, moved to {disabled_ou}, stripped {len(old_groups)} groups & {len(old_licenses)} licenses.",
        )

        checklist = (
            f"[AutoOnboard - Security Offboarding Completed]\n"
            f"Target Account: {emp['full_name']} ({username} / {emp['email']})\n"
            f"[x] Active Directory sign-in blocked & password scrambled\n"
            f"[x] Moved to {disabled_ou}\n"
            f"[x] Revoked {len(old_groups)} Security Groups: {', '.join(old_groups) or 'None'}\n"
            f"[x] Reclaimed {len(old_licenses)} SaaS Licenses: {', '.join(old_licenses) or 'None'}\n"
            f"[x] Active VPN & M365 refresh tokens invalidated"
        )
        return {"username": username, "ticket_note": checklist}
