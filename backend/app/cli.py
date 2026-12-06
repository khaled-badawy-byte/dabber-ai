"""Small operational CLI: python -m app.cli <command>."""
from __future__ import annotations

import argparse
import subprocess
import sys

from app.core.config import settings
from app.core.security import hash_password
from app.core.utils import utcnow
from app.database.session import create_all, session_scope
from app.models.user import User
from app.services import auth as auth_service
from app.services import subscriptions
from app.workers import scheduler


def cmd_init_db() -> None:
    if settings.is_sqlite:
        create_all()
        print("tables created (sqlite)")
    subprocess.run(["alembic", "upgrade", "head"], check=True)


def cmd_seed() -> None:
    with session_scope() as session:
        plans = subscriptions.seed_plans(session)
        admin = auth_service.bootstrap_admin(session)
        print(f"plans: {[p.code for p in plans]}")
        print(f"admin: {admin.email if admin else 'skipped (ADMIN_PASSWORD not set)'}")


def cmd_create_admin() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args(sys.argv[2:])
    with session_scope() as session:
        user = session.query(User).filter(User.email == args.email.lower()).one_or_none()
        if user is None:
            user = User(email=args.email.lower(), full_name="مدير المنصة")
            session.add(user)
        user.password_hash = hash_password(args.password)
        user.is_platform_admin = True
        print(f"admin ready: {user.email}")


def cmd_demo() -> None:
    """Development-only sample data. Refuses to run in production."""
    if settings.env == "production":
        raise SystemExit("demo data is disabled in production")
    from app.services import crm, inventory, sales
    from app.models.user import Workspace

    with session_scope() as session:
        user = session.query(User).filter(User.email == "demo@dabber.local").one_or_none()
        if user is None:
            user, workspace = auth_service.register(
                session, full_name="تاجر تجريبي", password="demo12345",
                email="demo@dabber.local", workspace_name="متجر النور",
            )
        else:
            workspace = session.query(Workspace).filter(Workspace.owner_id == user.id).first()
        subscriptions.activate_plan(session, workspace.id, "pro", days=30, note="demo")
        if not inventory.list_products(session, workspace.id)[0]:
            p1 = inventory.create_product(
                session, workspace.id, user_id=user.id, name="تيشيرت قطن أسود",
                sale_price=250, cost_price=150, quantity=40, min_quantity=10,
            )
            inventory.create_product(
                session, workspace.id, user_id=user.id, name="كاب رياضي",
                sale_price=120, cost_price=60, quantity=15, min_quantity=5,
            )
            customer = crm.create_customer(
                session, workspace.id, user_id=user.id, name="أحمد سالم", phone="01000000000"
            )
            sales.create_sale(
                session, workspace=workspace, user_id=user.id, role="owner",
                items=[{"product_id": p1.id, "quantity": 3}], customer_id=customer.id,
            )
        print(f"demo ready: login demo@dabber.local / demo12345 (workspace {workspace.id})")


def cmd_demo_login() -> None:
    """Create the demo owner account for a hosted demo.

    Only runs when DEMO_EMAIL and DEMO_PASSWORD are set, so a normal production
    boot never creates an account nobody asked for. Idempotent.
    """
    import os

    email = (os.getenv("DEMO_EMAIL") or "").strip().lower()
    password = os.getenv("DEMO_PASSWORD") or ""
    if not email or not password:
        print("demo-login: skipped (DEMO_EMAIL / DEMO_PASSWORD not set)")
        return
    from app.services import crm, inventory, sales

    with session_scope() as session:
        user = session.query(User).filter(User.email == email).one_or_none()
        if user is not None:
            print(f"demo-login: {email} already exists")
            return
        user, workspace = auth_service.register(
            session, full_name="خالد", password=password,
            email=email, workspace_name="متجر دَبِّر",
        )
        p1 = inventory.create_product(
            session, workspace.id, user_id=user.id, name="تيشيرت قطن أسود",
            sale_price=250, cost_price=150, quantity=40, min_quantity=10,
        )
        inventory.create_product(
            session, workspace.id, user_id=user.id, name="كاب رياضي",
            sale_price=120, cost_price=60, quantity=12, min_quantity=5,
        )
        customer = crm.create_customer(
            session, workspace.id, user_id=user.id, name="أحمد سالم", phone="01000000000"
        )
        sales.create_sale(
            session, workspace=workspace, user_id=user.id, role="owner",
            items=[{"product_id": p1.id, "quantity": 3}], customer_id=customer.id,
        )
        print(f"demo-login: created {email} (workspace {workspace.id})")


def cmd_expire() -> None:
    print(scheduler.run_once())


def main() -> None:
    parser = argparse.ArgumentParser(description="DABBER AI CLI")
    parser.add_argument(
        "command",
        choices=["init-db", "seed", "create-admin", "demo", "demo-login", "expire"],
    )
    args = parser.parse_args(sys.argv[1:2] or ["seed"])
    {
        "init-db": cmd_init_db,
        "seed": cmd_seed,
        "create-admin": cmd_create_admin,
        "demo": cmd_demo,
        "demo-login": cmd_demo_login,
        "expire": cmd_expire,
    }[args.command]()


if __name__ == "__main__":
    main()
