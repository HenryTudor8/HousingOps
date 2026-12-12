"""Pure input validation for administrator request and RA forms."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

class AdminError(ValueError):
    """Safe, user-facing validation or business-rule error."""

def identifier(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise AdminError("Select a valid record identifier.")
    return value

def dates(start, end, *, allow_equal=False):
    if any(not isinstance(x, date) or isinstance(x, datetime) for x in (start, end)):
        raise AdminError("Choose valid calendar dates.")
    if end < start or (end == start and not allow_equal):
        raise AdminError("End or move date must follow the start date." if not allow_equal
                         else "Move date cannot precede the request creation date.")

def request_values(created, move, room_type, budget, floor, buildings, status):
    dates(created, move, allow_equal=True)
    identifier(room_type)
    try:
        amount = Decimal(str(budget))
        if not amount.is_finite() or amount < 0 or amount > Decimal("99999999.99"):
            raise AdminError("Enter a nonnegative budget within the database currency range.")
        if amount != amount.quantize(Decimal("0.01")):
            raise AdminError("Budget must have at most two decimal places.")
    except (InvalidOperation, TypeError):
        raise AdminError("Enter a valid budget.") from None
    if floor is not None and (type(floor) is not int or not 1 <= floor <= 2147483647):
        raise AdminError("Preferred floor must be a positive integer or unspecified.")
    if not buildings or len(set(buildings)) != len(buildings):
        raise AdminError("Choose at least one building; each ranked preference must be unique.")
    for item in buildings:
        identifier(item)
    if status not in ("draft", "pending", "cancelled"):
        raise AdminError("Use the separate transfer service for approval.")
    return amount, tuple(buildings)

def staffing_values(staff_id, floor_id, start, end, status):
    identifier(staff_id)
    identifier(floor_id)
    dates(start, end)
    if status not in ("active", "inactive", "cancelled"):
        raise AdminError("Invalid staffing status.")
