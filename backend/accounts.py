import re
import time
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, abort, current_app, request, session
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .data import require, permitted_sources
from .store import (
    Audit,
    Invite,
    Member,
    Project,
    Registration,
    User,
    actor,
    audit,
    connection,
    discard,
    membership,
    resources,
    secret_hash,
)

bp = Blueprint("accounts", __name__, url_prefix="/api")


def payload():
    data = request.get_json(silent=True)
    require(isinstance(data, dict), "Expected a JSON object.")
    return data


def email_address(data):
    email = str(data.get("email", "")).strip().lower()
    require(
        len(email) <= 254 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email), "Enter a valid email."
    )
    return email


def password_hash(data):
    password = data.get("password")
    require(
        isinstance(password, str) and 12 <= len(password) <= 256,
        "Use a password with 12 to 256 characters.",
    )
    return generate_password_hash(password, method="scrypt:32768:8:3")


def login(user):
    session.clear()
    session.permanent = True
    session.update(user=user.id, revision=user.revision)


def bootstrap_operator(email, code):
    """Provision the first invitation once per secret, including across restarts."""
    if not email:
        return
    email = email_address({"email": email})
    current_app.config["OPERATOR_EMAIL"] = email
    if not code:
        return
    code = code.strip()
    if len(code) < 40 or len(set(code)) < 12:
        raise RuntimeError("Generate a long random operator invitation.")
    marker = secret_hash("registration:" + code)[:32]
    with connection() as db:
        if db.get(Audit, marker):
            return
        db.add(Audit(id=marker, action="Operator invitation initialized"))
        if db.scalar(select(User.id).where(User.email == email)) is None:
            db.execute(delete(Registration).where(Registration.email == email))
            db.add(Registration(email=email, code_hash=secret_hash(code), expires=int(time.time()) + 86400))


def issue_registration(address):
    email = email_address({"email": address})
    code = secrets.token_urlsafe(32)
    with connection() as db:
        if db.scalar(select(User.id).where(User.email == email)):
            raise ValueError("This email is already registered.")
        db.execute(delete(Registration).where(Registration.email == email))
        db.add(Registration(email=email, code_hash=secret_hash(code), expires=int(time.time()) + 86400))
    return code


def revoke_registration(address):
    email = email_address({"email": address})
    with connection() as db:
        return db.execute(delete(Registration).where(Registration.email == email)).rowcount


@bp.post("/account/registration-codes")
def registration_codes():
    data = payload()
    with connection() as db:
        user = actor(db)
        if not current_app.config.get("PRIVATE_HOST") or user.email != current_app.config.get("OPERATOR_EMAIL"):
            abort(403, "Only the service operator can issue registration codes.")
        password = data.get("password")
        if not (isinstance(password, str) and 12 <= len(password) <= 256
                and check_password_hash(user.password, password)):
            abort(403, "Confirm your current password.")
        email = email_address(data)
        require(email != user.email, "Enter the new researcher's email address.")
        if data.get("revoke") is True:
            revoke_registration(email)
            db.add(Audit(user=user.id, action="Registration code revoked"))
            return {"status": "success"}
        code = issue_registration(email)
        db.add(Audit(user=user.id, action="Registration code issued"))
        return {"status": "success", "code": code}, 201


def consume_registration(db, email, token):
    # One atomic conditional delete. Failed registration rolls it back with the account.
    if not isinstance(token, str) or not 1 <= len(token) <= 128:
        abort(403, "Enter your one-time registration code.")
    result = db.execute(delete(Registration).where(
        Registration.email == email,
        Registration.code_hash == secret_hash(token.strip()),
        Registration.expires > int(time.time()),
    ))
    if result.rowcount != 1:
        abort(403, "Check your registration code and email, or request a new code.")


@bp.post("/account/register")
def register():
    data = payload()
    with connection() as db:
        email = email_address(data)
        if current_app.config.get("PRIVATE_HOST"):
            consume_registration(db, email, data.get("registration_code"))
        password = password_hash(data)
        user = User(email=email, password=password)
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            abort(409, "Account unavailable. Try signing in or recovering access.")
        login(user)
        audit(db, "Registration")
    return {"status": "success"}, 201


@bp.post("/account/login")
def sign_in():
    data = payload()
    with connection() as db:
        user = db.scalar(select(User).where(User.email == email_address(data)))
        password = data.get("password")
        require(isinstance(password, str) and 0 < len(password) <= 256, "Enter your password.")
        stored = user.password if user else current_app.config["DUMMY_PASSWORD"]
        if not check_password_hash(stored, password) or not user:
            abort(401, "Incorrect email or password.")
        login(user)
        audit(db, "Signed in")
    return {"status": "success"}


@bp.post("/account/logout")
def logout():
    if session.get("user"):
        with connection() as db:
            user = actor(db)
            user.revision += 1
            audit(db, "Signed out all sessions")
    session.clear()
    return {"status": "success"}


def issue_reset(email):
    with connection() as db:
        user = db.scalar(select(User).where(User.email == email.lower().strip()))
        if user:
            token = secrets.token_urlsafe(32)
            user.reset_hash = secret_hash(token)
            user.expires = int(time.time()) + 900
            db.add(Audit(user=user.id, action="Recovery token issued"))
            return token


@bp.post("/account/reset")
def recover():
    data = payload()
    with connection() as db:
        query = (
            select(User)
            .where(User.reset_hash == secret_hash(str(data.get("token", ""))))
            .with_for_update()
        )
        user = db.scalar(query)
        require(user and user.expires > time.time(), "Invalid or expired recovery code.")
        user.password = password_hash(data)
        user.revision += 1
        user.reset_hash = user.expires = None
        db.add(Audit(user=user.id, action="Password reset"))
    session.clear()
    return {"status": "success"}


def remove_project(db, project):
    for item in resources(db, project.id):
        discard(db, item)
    for model in (Member, Invite, Audit):
        db.execute(delete(model).where(model.project == project.id))
    db.delete(project)


@bp.delete("/account")
def close_account():
    password = str(payload().get("password", ""))
    with connection() as db:
        user = actor(db)
        require(
            check_password_hash(user.password, password),
            "Confirm your password to delete your account.",
        )
        for project in db.scalars(select(Project).where(Project.owner == user.id)):
            remove_project(db, project)
        db.execute(delete(Member).where(Member.user == user.id))
        db.execute(delete(Invite).where(Invite.email == user.email))
        db.execute(delete(Audit).where(Audit.user == user.id))
        db.delete(user)
    session.clear()
    return {"status": "success"}


def change_project(pid):
    session.pop("dataset", None)
    session.pop("upload", None)
    session["project"] = pid


@bp.get("/workspace")
def workspace():
    enabled = current_app.config.get("ACCOUNTS_ENABLED", False)
    result = dict(
        status="success",
        enabled=enabled,
        invitation_only=bool(current_app.config.get("PRIVATE_HOST")),
        small_pilot=bool(current_app.config.get("DATABASE_FILES")),
        user=None,
        projects=[],
        current=None,
        version=session.get("dataset"),
        sources=[],
    )
    if not enabled or not session.get("user"):
        return result
    with connection() as db:
        user = actor(db)
        result["user"] = user.email
        result["operator"] = bool(current_app.config.get("PRIVATE_HOST") and current_app.config.get("OPERATOR_EMAIL") == user.email)
        rows = db.execute(
            select(Project, Member)
            .join(Member, Member.project == Project.id)
            .where(Member.user == user.id)
            .order_by(Project.created.desc())
        )
        for project, member in rows:
            summary = dict(
                id=project.id,
                name=project.name,
                role=member.role,
                owner=project.owner == user.id,
                retention=project.retention_days,
            )
            result["projects"].append(summary)
            if project.id != session.get("project"):
                continue
            members = db.execute(
                select(User.email, Member)
                .join(Member, Member.user == User.id)
                .where(Member.project == project.id)
            )
            logs = db.scalars(
                select(Audit)
                .where(Audit.project == project.id)
                .order_by(Audit.created.desc())
                .limit(100)
            )
            result["current"] = dict(
                summary,
                members=[
                    dict(email=email, id=m.user, role=m.role, owner=m.user == project.owner)
                    for email, m in members
                ],
                history=[
                    dict(
                        id=r.id,
                        name=r.name,
                        kind=r.kind,
                        created=r.created,
                        details=r.details,
                        parent=r.parent,
                    )
                    for r in resources(db, project.id)
                ],
                audit=[dict(at=r.created, action=r.action, user=r.user[:8]) for r in logs],
            )
            if member.role == "administrator":
                result["sources"] = permitted_sources(user.email)
        if session.get("project") and not result["current"]:
            change_project(None)
    return result


@bp.post("/projects")
def create_project():
    name = str(payload().get("name", "")).strip()
    require(1 <= len(name) <= 100, "Choose a project name of up to 100 characters.")
    with connection() as db:
        user = actor(db)
        project = Project(owner=user.id, name=name)
        db.add(project)
        db.flush()
        db.add(Member(project=project.id, user=user.id, role="administrator"))
        change_project(project.id)
        audit(db, "Created project")
    return {"status": "success", "id": project.id}, 201


@bp.post("/projects/select")
def select_project():
    pid = payload().get("id")
    with connection() as db:
        if pid:
            membership(db, pid)
        else:
            actor(db)
        change_project(pid)
        if pid:
            audit(db, "Opened project")
    return {"status": "success"}


@bp.delete("/projects/<pid>")
def delete_project(pid):
    with connection() as db:
        user, project, _ = membership(db, pid, admin=True)
        require(project.owner == user.id, "Only the project owner can delete it.")
        remove_project(db, project)
        if pid == session.get("project"):
            change_project(None)
    return {"status": "success"}


@bp.post("/projects/invite")
def create_invite():
    data = payload()
    role = data.get("role")
    require(role in ("researcher", "analyst", "administrator"), "Choose an authorized role.")
    with connection() as db:
        user, project, _ = membership(db, admin=True)
        email = email_address(data)
        require(email != user.email, "Choose a collaborator's email.")
        token = secrets.token_urlsafe(32)
        db.add(
            Invite(
                code_hash=secret_hash(token),
                project=project.id,
                email=email,
                role=role,
                expires=int(time.time()) + 86400,
            )
        )
        audit(db, "Created invitation for " + role)
    return {"status": "success", "code": token}


@bp.post("/projects/join")
def join():
    code = str(payload().get("code", "")).strip()
    with connection() as db:
        user = actor(db)
        invite = db.get(Invite, secret_hash(code), with_for_update=True)
        require(
            invite and invite.email == user.email and invite.expires > time.time(),
            "Invalid invitation, expired code or different email address.",
        )
        require(not db.get(Member, (invite.project, user.id)), "You already belong to this project.")
        db.add(Member(project=invite.project, user=user.id, role=invite.role))
        change_project(invite.project)
        db.delete(invite)
        audit(db, "Accepted invitation")
    return {"status": "success"}


@bp.delete("/projects/member/<user_id>")
def revoke(user_id):
    with connection() as db:
        _, project, _ = membership(db, admin=True)
        member = db.get(Member, (project.id, user_id))
        require(member and user_id != project.owner, "Cannot remove this member.")
        db.delete(member)
        db.execute(
            delete(Invite).where(
                Invite.project == project.id, Invite.email == db.get(User, user_id).email
            )
        )
        audit(db, "Removed project member")
        if user_id == session.get("user"):
            change_project(None)
    return {"status": "success"}


@bp.post("/projects/retention")
def retention():
    days = int(payload()["days"])
    require(days == 0 or 1 <= days <= 3650, "Use zero for manual retention or 1–3650 days.")
    with connection() as db:
        _, project, _ = membership(db, admin=True)
        project.retention_days = days
        audit(db, f"Changed retention to {days} days")
    return {"status": "success"}


def purge_expired():
    count = 0
    with connection() as db:
        for project in db.scalars(select(Project).where(Project.retention_days > 0)):
            cutoff = (datetime.now(timezone.utc) - timedelta(days=project.retention_days)).isoformat()
            for item in resources(db, project.id):
                if item.created < cutoff:
                    discard(db, item)
                    count += 1
        db.execute(delete(Invite).where(Invite.expires < int(time.time())))
        db.execute(delete(Registration).where(Registration.expires <= int(time.time())))
    return count
