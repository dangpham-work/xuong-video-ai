"""T2.1: bảng Postgres và ràng buộc của Kế hoạch 2, mục 3.1."""

import uuid

import pytest
from sqlalchemy import inspect, update
from sqlalchemy.exc import IntegrityError

from app.xvai.saas.models import CreditLedger, Payment, User, Wallet

TABLES = {"users", "sessions", "workspaces", "memberships", "wallets", "credit_ledger", "jobs", "payments"}


def test_all_tables_exist(db):
    assert TABLES <= set(inspect(db.get_bind()).get_table_names())


def test_wallet_balance_cannot_go_negative(db, make_workspace):
    ws = make_workspace()
    with pytest.raises(IntegrityError):
        db.execute(update(Wallet).where(Wallet.workspace_id == ws.id).values(balance=-1))
        db.flush()


def test_ledger_hold_unique_per_job(db, make_job):
    job = make_job()
    db.add(CreditLedger(workspace_id=job.workspace_id, job_id=job.id, kind="hold", delta=-5))
    db.flush()
    with pytest.raises(IntegrityError):
        db.add(CreditLedger(workspace_id=job.workspace_id, job_id=job.id, kind="hold", delta=-5))
        db.flush()


def test_ledger_topups_without_job_not_unique(db, make_workspace):
    ws = make_workspace()
    db.add_all([CreditLedger(workspace_id=ws.id, kind="topup", delta=50),
                CreditLedger(workspace_id=ws.id, kind="topup", delta=50)])
    db.flush()


def test_ledger_kind_checked(db, make_workspace):
    ws = make_workspace()
    with pytest.raises(IntegrityError):
        db.add(CreditLedger(workspace_id=ws.id, kind="free_money", delta=1))
        db.flush()


def test_payment_provider_tx_unique(db, make_workspace):
    ws = make_workspace()
    for code in ("XVAAAAAA", "XVBBBBBB"):
        db.add(Payment(workspace_id=ws.id, code=code, amount_vnd=50000, credits=50, provider_tx_id="tx-1"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_email_unique_case_insensitive(db, make_user):
    make_user("Shop@Vidu.vn")
    with pytest.raises(IntegrityError):
        make_user("shop@vidu.vn")


def test_ids_are_uuid(db, make_user):
    assert isinstance(make_user().id, uuid.UUID)


def test_migration_downgrade_then_upgrade(database_url):
    from alembic import command

    from app.xvai.saas.db import alembic_config

    cfg = alembic_config(database_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_user_role_default(db, make_user):
    assert make_user().role == "user"
    assert User.__tablename__ == "users"
