from fastapi import HTTPException, status


class BusinessException(HTTPException):
    def __init__(self, code: int, message: str, detail: dict = None):
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
        self.code = code
        self.detail_info = detail or {}


class OrderNotFoundException(BusinessException):
    def __init__(self, order_id: str):
        super().__init__(40001, f"订单不存在: {order_id}")


class OrderStatusInvalidException(BusinessException):
    def __init__(self, current_status: str, expected_status: str):
        super().__init__(
            40002,
            f"订单状态不匹配: 当前状态 {current_status}, 期望状态 {expected_status}",
            {"current": current_status, "expected": expected_status}
        )


class EngineerNotFoundException(BusinessException):
    def __init__(self, engineer_id: str):
        super().__init__(40101, f"工程师不存在: {engineer_id}")


class InsufficientStockException(BusinessException):
    def __init__(self, spare_id: str, required: int, available: int):
        super().__init__(
            40201,
            f"备件库存不足: {spare_id}, 需要 {required}, 可用 {available}",
            {"spare_id": spare_id, "required": required, "available": available}
        )


class DispatchConflictException(BusinessException):
    def __init__(self, order_id: str, message: str):
        super().__init__(
            40301,
            f"派单冲突: {order_id} - {message}",
            {"order_id": order_id, "message": message}
        )


class IdempotentViolationException(BusinessException):
    def __init__(self, request_id: str):
        super().__init__(
            40401,
            f"幂等冲突: 请求已处理 {request_id}",
            {"request_id": request_id}
        )
