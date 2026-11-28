from datetime import date, datetime
from decimal import Decimal
import pytest
from app.admin_validation import AdminError, request_values, staffing_values

DAY = date(2026, 11, 28)
END = date(2027, 5, 15)

def request(**changes):
    args = dict(created=DAY, move=DAY, room_type="RT1", budget="3900.00",
                floor=None, buildings=["B1", "B2"], status="draft")
    args.update(changes)
    return request_values(**args)

def test_request_money_and_preference_order():
    assert request() == (Decimal("3900.00"), ("B1", "B2"))

@pytest.mark.parametrize("changes", [
    {"budget": "-1"}, {"budget": "NaN"}, {"budget": "10.123"},
    {"budget": "100000000"}, {"floor": 0}, {"floor": True},
    {"buildings": []}, {"buildings": ["B1", "B1"]}, {"status": "approved"},
    {"move": date(2026, 11, 27)}, {"move": datetime(2026, 11, 28)},
])
def test_invalid_request(changes):
    with pytest.raises(AdminError):
        request(**changes)

def test_staff_dates():
    staffing_values("S1", "F1", DAY, END, "active")
    with pytest.raises(AdminError):
        staffing_values("S1", "F1", DAY, DAY, "active")
    with pytest.raises(AdminError):
        staffing_values("S1", "F1", DAY, END, "pending")
