"""Project metadata and encrypted file storage. No user-controlled paths."""

import hashlib
import io
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
from flask import current_app, g, session, abort
from sqlalchemy import JSON, Column, Integer, LargeBinary, String, Text, create_engine, func, select, delete
from sqlalchemy.orm import DeclarativeBase, Session


def uid():
    return uuid4().hex


def now():
    return datetime.now(timezone.utc).isoformat()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id = Column(String(32), primary_key=True, default=uid)
    email = Column(String(254), unique=True, nullable=False)
    password = Column(Text, nullable=False)
    revision = Column(Integer, nullable=False, default=1)
    reset_hash = Column(String(64), unique=True)
    expires = Column(Integer)


class Project(Base):
    __tablename__ = "projects"
    id = Column(String(32), primary_key=True, default=uid)
    owner = Column(String(32), index=True, nullable=False)
    name = Column(String(100), nullable=False)
    created = Column(String(40), default=now)
    retention_days = Column(Integer, default=0)


class Member(Base):
    __tablename__ = "members"
    project = Column(String(32), primary_key=True)
    user = Column(String(32), primary_key=True)
    role = Column(String(16), nullable=False)


class Registration(Base):
    """Independent of project invitations. Keep only a digest of each operator-issued code."""
    __tablename__ = "registration_codes"
    email = Column(String(254), primary_key=True)
    code_hash = Column(String(64), nullable=False, unique=True)
    expires = Column(Integer, nullable=False)


class EncryptedFile(Base):
    """Small hosted pilots can keep encrypted objects in the same transactional database."""
    __tablename__ = "encrypted_files"
    id = Column(String(32), primary_key=True)
    payload = Column(LargeBinary, nullable=False)
    size = Column(Integer, nullable=False)


class Invite(Base):
    __tablename__ = "invitations"
    code_hash = Column(String(64), primary_key=True)
    email = Column(String(254), nullable=False)
    role = Column(String(16), nullable=False)
    project = Column(String(32), index=True, nullable=False)
    expires = Column(Integer)


class Resource(Base):
    __tablename__ = "resources"
    id = Column(String(32), primary_key=True, default=uid)
    project = Column(String(32), index=True, nullable=False)
    kind = Column(String(32), nullable=False)
    name = Column(String(160), nullable=False)
    user = Column(String(32), nullable=False)
    created = Column(String(40), default=now)
    details = Column(JSON, nullable=False, default=dict)
    parent = Column(String(32))


class Audit(Base):
    __tablename__ = "audit"
    id = Column(String(32), primary_key=True, default=uid)
    project = Column(String(32), index=True)
    user = Column(String(32))
    created = Column(String(40), default=now)
    action = Column(String(100))


def configure(app, root, url=None, key=None):
    from cryptography.fernet import Fernet
    from werkzeug.security import generate_password_hash

    app.config["DUMMY_PASSWORD"] = generate_password_hash("unused", method="scrypt:32768:8:3")
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not key:
        key_path = root / "storage.key"
        if not key_path.exists():
            with os.fdopen(os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
                f.write(Fernet.generate_key())
        key = key_path.read_bytes()
    engine = create_engine(
        url or f"sqlite:///{(root / 'workspace.sqlite3').as_posix()}", pool_pre_ping=True
    )
    if not url:
        Base.metadata.create_all(engine)
    else:
        from sqlalchemy import inspect

        if not set(Base.metadata.tables) <= set(inspect(engine).get_table_names()):
            raise RuntimeError("Run the database migrations before starting the service.")
    app.extensions["workspace"] = dict(engine=engine, root=root, cipher=Fernet(key))
    app.config["ACCOUNTS_ENABLED"] = True


@contextmanager
def connection():
    if not current_app.config.get("ACCOUNTS_ENABLED"):
        abort(403, "Accounts are disabled in this public demonstration.")
    with Session(current_app.extensions["workspace"]["engine"], expire_on_commit=False) as db:
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            for path in db.info.get("created", []):
                path.unlink(missing_ok=True)
            raise
        for path in db.info.get("removed", []):
            path.unlink(missing_ok=True)


def actor(db):
    identity = session.get("user")
    user = db.get(User, identity) if identity else None
    if not user or session.get("revision") != user.revision:
        session.clear()
        abort(401, "Please sign in again.")
    return user


def membership(db, project=None, admin=False, write=False):
    user = actor(db)
    pid = project or session.get("project")
    project = db.get(Project, pid) if pid else None
    member = db.get(Member, (pid, user.id)) if project else None
    if not member or (admin and member.role != "administrator"):
        abort(403, "Project access denied.")
    if write and member.role == "analyst":
        abort(403, "Dataset changes require a researcher or administrator.")
    return user, project, member


def audit(db, action, pid=None):
    db.add(Audit(project=pid or session.get("project"), user=session.get("user"), action=action))


def encrypted_path(item):
    return current_app.extensions["workspace"]["root"] / (item.id + ".bin")


def secret_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def add_file(db, kind, name, data, details=None, parent=None):
    user, project, _ = membership(db, write=kind in {"dataset", "raw"})
    item = Resource(
        id=uid(),
        project=project.id,
        user=user.id,
        kind=kind,
        name=name[:160],
        details=details or {},
        parent=parent,
    )
    blob = current_app.extensions["workspace"]["cipher"].encrypt(data)
    if current_app.config.get("DATABASE_FILES"):
        if db.get_bind().dialect.name == "postgresql":
            # Serialize quota checks across requests in the same transaction.
            db.execute(select(func.pg_advisory_xact_lock(8476201)))
        limit = current_app.config["FILE_BUDGET"]
        used = db.scalar(select(func.sum(EncryptedFile.size))) or 0
        if len(blob) > limit - used:
            abort(413, "The pilot has reached its file limit. Contact the operator.")
        db.add(EncryptedFile(id=item.id, payload=blob, size=len(blob)))
    else:
        path = encrypted_path(item)
        with path.open("xb") as f:
            db.info.setdefault("created", []).append(path)
            f.write(blob)
    db.add(item)
    audit(db, "Saved " + kind + " " + item.id)
    return item


def file_bytes(item):
    space = current_app.extensions["workspace"]
    if current_app.config.get("DATABASE_FILES"):
        with connection() as db:
            get_item(db, item.id)
            stored = db.get(EncryptedFile, item.id)
            if stored is None:
                abort(404, "Stored file unavailable.")
            blob = stored.payload
    else:
        blob = encrypted_path(item).read_bytes()
    return space["cipher"].decrypt(blob)


def discard(db, item):
    if current_app.config.get("DATABASE_FILES"):
        db.execute(delete(EncryptedFile).where(EncryptedFile.id == item.id))
    else:
        db.info.setdefault("removed", []).append(encrypted_path(item))
    db.delete(item)


def get_item(db, rid, kind=None):
    _, project, _ = membership(db)
    item = db.get(Resource, rid) if rid else None
    if not item or item.project != project.id or (kind and item.kind != kind):
        abort(404, "This item is unavailable in your current project.")
    return item


def add_version(db, name, frame, parent, detail):
    data = frame.to_parquet(index=False, engine="pyarrow", compression="zstd")
    item = add_file(
        db,
        "dataset",
        name,
        data,
        dict(
            detail,
            records=len(frame),
            columns=len(frame.columns),
            checksum=hashlib.sha256(data).hexdigest(),
        ),
        parent,
    )
    session["dataset"] = item.id
    session.pop("upload", None)
    return item


def version():
    if not session.get("dataset"):
        return None
    if "active_version" not in g:
        with connection() as db:
            g.active_version = get_item(db, session["dataset"], "dataset")
    return g.active_version


def active_frame():
    if "project_data" not in g:
        g.project_data = pd.read_parquet(io.BytesIO(file_bytes(version())), engine="pyarrow")
    return g.project_data.copy()


def resources(db, pid):
    return db.scalars(
        select(Resource).where(Resource.project == pid).order_by(Resource.created.desc())
    ).all()
