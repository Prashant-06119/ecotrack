"""Pytest fixtures for EcoTrack test suite."""

import pytest
from app import create_app
from app.extensions import db as _db


@pytest.fixture(scope="session")
def app():
    """Create application with TestingConfig (SQLite in-memory, CSRF off)."""
    flask_app = create_app("testing")
    yield flask_app


@pytest.fixture(scope="session")
def db(app):
    """Create all tables once per test session and seed test users."""
    with app.app_context():
        _db.create_all()
        _seed_test_users(_db)
        yield _db
        _db.session.remove()  # Release read locks before teardown on PostgreSQL.
        _db.drop_all()


def _seed_test_users(db):
    """Create fixed test accounts if they don't exist."""
    from app.models import User

    accounts = [
        dict(full_name="Test Admin", email="testadmin@ecotrack.org",
             role="admin", phone="0000000001", address="Test Address", password="Admin@123"),
        dict(full_name="Test Citizen", email="testcitizen@ecotrack.org",
             role="citizen", phone="0000000002", address="Test Citizen Address", password="Citizen@123"),
        dict(full_name="Test Staff", email="teststaff@ecotrack.org",
             role="staff", phone="0000000003", address="Test Staff Address", password="Staff@123"),
    ]
    for acc in accounts:
        if not User.query.filter_by(email=acc["email"]).first():
            u = User(
                full_name=acc["full_name"],
                email=acc["email"],
                role=acc["role"],
                phone=acc["phone"],
                address=acc["address"],
            )
            u.set_password(acc["password"])
            db.session.add(u)
    db.session.commit()


@pytest.fixture()
def client(app, db):
    """Provide a test client with a fresh request context per test."""
    with app.test_client() as c:
        with app.app_context():
            yield c


# Keep individual user fixtures for backwards compat — they just return the
# already-seeded users from the session DB.
@pytest.fixture()
def admin_user(app, db):
    with app.app_context():
        from app.models import User
        return User.query.filter_by(email="testadmin@ecotrack.org").first()


@pytest.fixture()
def citizen_user(app, db):
    with app.app_context():
        from app.models import User
        return User.query.filter_by(email="testcitizen@ecotrack.org").first()


@pytest.fixture()
def staff_user(app, db):
    with app.app_context():
        from app.models import User
        return User.query.filter_by(email="teststaff@ecotrack.org").first()
