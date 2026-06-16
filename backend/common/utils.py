import hashlib
import math
import random
import string
from datetime import datetime
from typing import Optional, Tuple

from geopy.distance import geodesic


def generate_order_no() -> str:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    random_str = "".join(random.choices(string.digits, k=6))
    return f"ORD{timestamp}{random_str}"


def generate_transaction_no(prefix: str = "TXN") -> str:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    random_str = "".join(random.choices(string.digits, k=6))
    return f"{prefix}{timestamp}{random_str}"


def generate_idempotent_key(*args) -> str:
    content = "|".join(str(arg) for arg in args if arg is not None)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def calculate_distance(
    lat1: float, lon1: float,
    lat2: float, lon2: float
) -> float:
    try:
        if None in [lat1, lon1, lat2, lon2]:
            return float("inf")
        return geodesic((lat1, lon1), (lat2, lon2)).kilometers
    except Exception:
        return float("inf")


def haversine_distance(
    lat1: float, lon1: float,
    lat2: float, lon2: float
) -> float:
    R = 6371.0
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    lon1_rad = math.radians(lon1)
    lon2_rad = math.radians(lon2)

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def normalize(value: float, min_val: float, max_val: float, invert: bool = False) -> float:
    if max_val == min_val:
        return 0.5
    result = (value - min_val) / (max_val - min_val)
    result = max(0.0, min(1.0, result))
    return 1.0 - result if invert else result


def generate_serial_no(prefix: str, length: int = 8) -> str:
    timestamp = datetime.now().strftime("%Y%m%d")
    random_str = "".join(random.choices(string.ascii_uppercase + string.digits, k=length))
    return f"{prefix}{timestamp}{random_str}"
