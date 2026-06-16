from enum import Enum
from typing import Dict, Set


class FulfillmentStatus(str, Enum):
    PENDING = "pending"
    DEPARTED = "departed"
    ARRIVED = "arrived"
    WORKING = "working"
    QUOTING = "quoting"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CheckInType(str, Enum):
    DEPART = "depart"
    ARRIVE = "arrive"
    START = "start"
    COMPLETE = "complete"


FULFILLMENT_STATUS_FLOW: Dict[str, Set[str]] = {
    FulfillmentStatus.PENDING: {FulfillmentStatus.DEPARTED, FulfillmentStatus.CANCELLED},
    FulfillmentStatus.DEPARTED: {FulfillmentStatus.ARRIVED, FulfillmentStatus.CANCELLED},
    FulfillmentStatus.ARRIVED: {FulfillmentStatus.WORKING, FulfillmentStatus.CANCELLED},
    FulfillmentStatus.WORKING: {
        FulfillmentStatus.QUOTING,
        FulfillmentStatus.COMPLETED,
        FulfillmentStatus.CANCELLED,
    },
    FulfillmentStatus.QUOTING: {FulfillmentStatus.WORKING, FulfillmentStatus.CANCELLED},
    FulfillmentStatus.COMPLETED: set(),
    FulfillmentStatus.CANCELLED: set(),
}


def can_transition(current_status: str, target_status: str) -> bool:
    return target_status in FULFILLMENT_STATUS_FLOW.get(current_status, set())


CHECKIN_TO_STATUS = {
    CheckInType.DEPART: FulfillmentStatus.DEPARTED,
    CheckInType.ARRIVE: FulfillmentStatus.ARRIVED,
    CheckInType.START: FulfillmentStatus.WORKING,
    CheckInType.COMPLETE: FulfillmentStatus.COMPLETED,
}
