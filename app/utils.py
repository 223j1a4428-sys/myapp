from __future__ import annotations

from datetime import date


def infer_movement_types(sap_order_number: str, location_type: str, is_issue: bool) -> str:
    # Determine movement type based on order pattern and Plant/Township and issue/return
    # 51000xxxxx: Capital -> Issue Z17, Return Z18 (both Plant/Township)
    # 52000xxxxx: Service one-time revenue -> Issue Z19 Plant / Z13 Township; Return Z20 Plant / Z14 Township
    # 53000xxxxx: Service repetitive continuous revenue -> same as 52000
    # 54000xxxxx: Service repetitive intermittent revenue -> same as 52000
    prefix = sap_order_number[:2]
    first_three = sap_order_number[:3]

    if sap_order_number.startswith("51"):
        return "Z17" if is_issue else "Z18"

    if sap_order_number.startswith(("52", "53", "54")):
        if is_issue:
            return "Z19" if location_type == "Plant" else "Z13"
        return "Z20" if location_type == "Plant" else "Z14"

    # Default fallback
    return "Z19" if is_issue else "Z20"


def is_within_period(current_date: date, start_date: date, end_date: date) -> bool:
    return start_date <= current_date <= end_date
