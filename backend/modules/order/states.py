from enum import Enum
from typing import Dict, Set


class OrderStatus(str, Enum):
    PENDING = "pending"
    DISPATCHING = "dispatching"
    DISPATCHED = "dispatched"
    ACCEPTED = "accepted"
    DEPARTED = "departed"
    ARRIVED = "arrived"
    WORKING = "working"
    QUOTING = "quoting"
    COMPLETED = "completed"
    SETTLED = "settled"
    CANCELLED = "cancelled"
    REASSIGNING = "reassigning"


ORDER_STATUS_FLOW: Dict[str, Set[str]] = {
    OrderStatus.PENDING: {OrderStatus.DISPATCHING, OrderStatus.CANCELLED},
    OrderStatus.DISPATCHING: {OrderStatus.DISPATCHED, OrderStatus.CANCELLED, OrderStatus.REASSIGNING},
    OrderStatus.DISPATCHED: {OrderStatus.ACCEPTED, OrderStatus.REASSIGNING, OrderStatus.CANCELLED},
    OrderStatus.ACCEPTED: {OrderStatus.DEPARTED, OrderStatus.REASSIGNING, OrderStatus.CANCELLED},
    OrderStatus.DEPARTED: {OrderStatus.ARRIVED, OrderStatus.REASSIGNING},
    OrderStatus.ARRIVED: {OrderStatus.WORKING, OrderStatus.REASSIGNING},
    OrderStatus.WORKING: {OrderStatus.QUOTING, OrderStatus.COMPLETED, OrderStatus.REASSIGNING},
    OrderStatus.QUOTING: {OrderStatus.WORKING, OrderStatus.REASSIGNING},
    OrderStatus.COMPLETED: {OrderStatus.SETTLED, OrderStatus.REASSIGNING},
    OrderStatus.SETTLED: set(),
    OrderStatus.CANCELLED: set(),
    OrderStatus.REASSIGNING: {OrderStatus.DISPATCHING, OrderStatus.DISPATCHED, OrderStatus.CANCELLED},
}


def can_transition(current_status: str, target_status: str) -> bool:
    return target_status in ORDER_STATUS_FLOW.get(current_status, set())


VALID_CANCEL_STATUS = {
    OrderStatus.PENDING,
    OrderStatus.DISPATCHING,
    OrderStatus.DISPATCHED,
    OrderStatus.ACCEPTED,
}
