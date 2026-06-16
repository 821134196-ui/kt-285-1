from .order import router as order_router
from .engineer import router as engineer_router
from .dispatch import router as dispatch_router
from .fulfillment import router as fulfillment_router
from .sla import router as sla_router
from .spares import router as spares_router
from .settlement import router as settlement_router

__all__ = [
    "order_router",
    "engineer_router",
    "dispatch_router",
    "fulfillment_router",
    "sla_router",
    "spares_router",
    "settlement_router",
]
