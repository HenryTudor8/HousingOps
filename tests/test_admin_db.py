"""Offline contract checks; live database CRUD still requires manual verification."""
from contextlib import contextmanager
from datetime import date
import pytest
from app import admin_db, repository, demand
from app.admin_validation import AdminError

DAY = date(2026, 11, 28)
END = date(2027, 5, 15)

def test_development_switch(monkeypatch):
    monkeypatch.setattr(repository, "load_dotenv", lambda *_: None)
    monkeypatch.delenv("HOUSINGOPS_ENABLE_WRITES", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@ep-baseline.us-east-2.aws.neon.tech/neondb")
    assert not repository.writes_enabled()
    with pytest.raises(repository.DatabaseNotConfigured):
        repository.write_database_url()
    monkeypatch.setenv("HOUSINGOPS_ENABLE_WRITES", "1")
    monkeypatch.setenv("HOUSINGOPS_DEV_DATABASE_URL", "postgresql://u:p@ep-baseline-pooler.us-east-2.aws.neon.tech/neondb")
    with pytest.raises(repository.DatabaseNotConfigured):
        repository.write_database_url()
    dev = "postgresql://u:p@ep-dev.us-east-2.aws.neon.tech/neondb?sslmode=require"
    monkeypatch.setenv("HOUSINGOPS_DEV_DATABASE_URL", dev)
    assert repository.write_database_url() == dev
    assert repository.database_url() == dev

def test_create_request_and_preferences(monkeypatch):
    calls = []
    class Cursor:
        def execute(self, sql, params=()):
            calls.append((sql, params))
    @contextmanager
    def transaction():
        yield Cursor()
    monkeypatch.setattr(admin_db, "write_cursor", transaction)
    monkeypatch.setattr(admin_db, "_validate_references", lambda *args: None)
    key = admin_db.create_request("RES", DAY, DAY, "RT", 3900, None, ["B2", "B1"], "draft")
    assert key.startswith("REQ_APP_")
    assert "INSERT INTO room_change_requests" in calls[0][0]
    assert calls[0][1][0] == key
    assert calls[2][1][1:4] == (key, "B2", 1)
    assert calls[3][1][1:4] == (key, "B1", 2)

def test_approval_not_available_via_request_crud(monkeypatch):
    monkeypatch.setattr(admin_db, "write_cursor", lambda: pytest.fail("Should not write"))
    with pytest.raises(AdminError):
        admin_db.create_request("RES", DAY, DAY, "RT", 3900, None, ["B1"], "approved")

def test_demand_counts_distinct_supply(monkeypatch):
    calls = []
    def fetch(sql, params):
        calls.append((sql, params))
        return [{"interested_requests": 7, "distinct_eligible_beds": 3}]
    monkeypatch.setattr(demand, "fetch_all", fetch)
    assert demand.demand_by_building(DAY, END)[0]["pressure_gap"] == 4
    assert "COUNT(DISTINCT c.bed_id)" in calls[0][0]
    assert calls[0][1] == (DAY, END, END)

def test_demand_rejects_invalid_date_window():
    with pytest.raises(ValueError):
        demand.demand_by_building(END, END)
