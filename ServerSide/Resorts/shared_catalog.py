"""Shared catalog baseline. Roi owns future resort and forecast extensions."""
import re
from Common.uca_core import ApiError, resorts, scan_all

def validate_resort_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) or len(value) > 100:
        raise ApiError(400, "Use a valid resort_id.")
    return value

def get_resort(resort_id):
    validate_resort_id(resort_id)
    item = resorts.get_item(Key={"resort_id": resort_id}, ConsistentRead=True).get("Item")
    if not item or not item.get("active", True):
        raise ApiError(404, "Resort not found.")
    return item

# F-2.5, F-1.10 — common catalog; the recommendation/filter engine is still Roi's task.
def list_catalog():
    return sorted((item for item in scan_all(resorts) if item.get("active", True)),
                  key=lambda item: item["name"].casefold())
