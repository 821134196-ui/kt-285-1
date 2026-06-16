# 改派一致性方案设计文档

## 一、问题背景

现场服务调度中，改派是一个高频且复杂的操作，涉及：
- 原工程师的任务取消
- 新工程师的任务分配
- 订单状态的正确流转
- SLA的重新计算
- 库存预留的转移
- 并发操作下的数据一致性

如果处理不当，会出现：
❌ 重复派单（同一订单派给多位工程师）
❌ 订单状态混乱（已取消的订单仍在进行中）
❌ 库存扣减错误（重复扣减或未正确回退）
❌ 结算纠纷（两位工程师都要求结算）

## 二、设计原则

### 2.1 核心原则

1. **幂等性**：同一改派请求重复提交，结果一致
2. **原子性**：改派操作要么全部成功，要么全部失败
3. **可追溯**：完整记录改派全过程，支持审计
4. **可回滚**：改派失败或取消时，能正确恢复到之前状态
5. **并发安全**：多操作同时发起时，保证数据一致

### 2.2 改派触发场景

| 场景 | 触发方 | 说明 |
|------|--------|------|
| 工程师拒单 | 工程师 | 派单后工程师在规定时间内拒绝 |
| SLA超时自动升级 | 系统 | 接单超时/到达超时等自动触发 |
| 工程师无法履约 | 工程师 | 突发情况无法完成服务 |
| 运营人工改派 | 运营人员 | 协调资源、客户投诉等 |
| 客户要求换人 | 客户 | 对服务不满意要求更换 |

## 三、幂等性设计

### 3.1 幂等键生成规则

每个写操作生成唯一的幂等键（[common/utils.py](file:///c:/0601solocoder/kt-285-1/backend/common/utils.py)）：

```python
def generate_idempotent_key(prefix: str, *args) -> str:
    """
    生成幂等键
    规则: SHA256(prefix + ":" + ":".join(args))
    """
    raw = f"{prefix}:{':'.join(str(a) for a in args)}"
    return hashlib.sha256(raw.encode()).hexdigest()
```

### 3.2 改派幂等键组成

```python
idempotent_key = generate_idempotent_key(
    "reassignment",
    request_id,           # 客户端请求ID（UUID）
    order_id,             # 订单ID
    to_engineer_id,       # 新工程师ID
)
```

**去重逻辑**：
1. 操作前查询 `reassignment_records` 表是否存在该幂等键
2. 存在则直接返回已有记录，不重复处理
3. 不存在则创建新记录，使用数据库唯一索引保证并发安全

### 3.3 数据库唯一约束

```sql
-- 幂等键唯一索引
CREATE UNIQUE INDEX idx_reassignment_idempotent_key 
ON reassignment_records(idempotent_key) 
WHERE is_deleted = false;

-- 同一订单同一时刻只能有一个待处理改派
CREATE UNIQUE INDEX idx_reassignment_pending_order 
ON reassignment_records(order_id) 
WHERE status = 'pending' AND is_deleted = false;
```

## 四、改派状态机

### 4.1 改派状态流转

```
                    ┌─────────────┐
                    │   PENDING   │  待审批
                    └──────┬──────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌──────────┐    ┌──────────┐    ┌──────────┐
    │ APPROVED │    │ REJECTED │    │CANCELLED │  审批通过/拒绝/用户取消
    └──────┬───┘    └──────────┘    └──────────┘
           │
           ▼
    ┌──────────┐
    │ COMPLETED│  新工程师接单完成
    └──────────┘
```

### 4.2 状态合法性校验

所有状态变更前必须校验流转合法性（核心代码 [modules/sla/service.py](file:///c:/0601solocoder/kt-285-1/backend/modules/sla/service.py)）：

```python
REASSIGNMENT_STATUS_FLOW = {
    ReassignmentStatus.PENDING: {
        ReassignmentStatus.APPROVED,
        ReassignmentStatus.REJECTED,
        ReassignmentStatus.CANCELLED,
    },
    ReassignmentStatus.APPROVED: {
        ReassignmentStatus.COMPLETED,
        ReassignmentStatus.FAILED,
    },
    # 终态不可变更
    ReassignmentStatus.REJECTED: set(),
    ReassignmentStatus.CANCELLED: set(),
    ReassignmentStatus.COMPLETED: set(),
    ReassignmentStatus.FAILED: set(),
}
```

## 五、操作序列号与一致性

### 5.1 操作序列号 (Operation Sequence)

每次改派操作分配一个递增的序列号，用于：
- 保证操作顺序（先发生的操作序列号更小）
- 检测乱序请求（拒绝序列号小于当前最大值的请求）
- 乐观锁控制

```python
# 获取当前最大序列号
max_sequence = db.query(func.max(ReassignmentRecord.operation_sequence)) \
    .filter(ReassignmentRecord.order_id == order_id) \
    .scalar() or 0

# 创建改派记录
reassignment = ReassignmentRecord(
    idempotent_key=idempotent_key,
    operation_sequence=max_sequence + 1,  # 序列号递增
    previous_order_status=previous_status,  # 保存改派前状态
    new_order_status=OrderStatus.REASSIGNING,
    # ... 其他字段
)
```

### 5.2 状态快照机制

每次状态变更时保存**之前状态**，用于回滚：

| 字段 | 说明 |
|------|------|
| previous_order_status | 改派前订单状态 |
| previous_engineer_id | 改派前负责工程师 |
| previous_dispatch_id | 改派前派单记录ID |
| snapshot_data | JSON格式的完整快照 |

### 5.3 回滚机制

改派取消或失败时，根据快照回滚：

```python
def rollback_reassignment(self, reassignment: ReassignmentRecord) -> None:
    """
    回滚改派操作
    """
    # 1. 恢复订单状态
    order = self.order_service.get_by_id(reassignment.order_id)
    order.status = reassignment.previous_order_status
    order.assigned_engineer_id = reassignment.previous_engineer_id
    
    # 2. 恢复原派单状态
    if reassignment.previous_dispatch_id:
        dispatch = self.db.query(DispatchRecord).filter(
            DispatchRecord.id == reassignment.previous_dispatch_id
        ).first()
        if dispatch:
            dispatch.status = DispatchStatus.ACCEPTED
    
    # 3. 释放新工程师负载
    if reassignment.to_engineer_id:
        self.engineer_service.adjust_load(
            reassignment.to_engineer_id, -1
        )
    
    # 4. 库存回滚（如有预留）
    self._rollback_stock_reservation(reassignment)
    
    # 5. SLA重置
    self._reset_sla(reassignment)
    
    self.db.commit()
```

## 六、改派全流程原子操作

### 6.1 改派审批通过流程

```
事务边界 ────────────────────────────────────────────────────┐
│                                                           │
│  1. 幂等键检查                                             │
│     └─ 存在则直接返回，不存在则继续                        │
│                                                           │
│  2. 改派记录状态更新：PENDING → APPROVED                   │
│     └─ 使用乐观锁（operation_sequence）防止并发            │
│                                                           │
│  3. 原工程师处理：                                         │
│     ├─ 原派单状态更新：ACCEPTED → REASSIGNED               │
│     ├─ 原工程师负载 -1                                     │
│     └─ 通知原工程师改派消息                                │
│                                                           │
│  4. 新工程师处理：                                         │
│     ├─ 创建新派单记录（DISPATCHED）                        │
│     ├─ 新工程师负载 +1                                     │
│     └─ 通知新工程师派单消息                                │
│                                                           │
│  5. 订单状态更新：REASSIGNING → DISPATCHED                 │
│     └─ 更新 assigned_engineer_id                          │
│                                                           │
│  6. 库存预留转移（如有）：                                 │
│     ├─ 释放原工程师的库存预留                              │
│     └─ 为新工程师创建库存预留                              │
│                                                           │
│  7. SLA重置：                                             │
│     ├─ 关闭原SLA记录                                      │
│     └─ 创建新SLA记录（重新计时）                           │
│                                                           │
└───────────────────────────────────────────────────────────┘
          所有步骤在一个数据库事务中，全部成功或全部失败
```

### 6.2 并发冲突处理

**场景**：运营A和运营B同时对同一订单发起改派

**解决方案**：
1. 数据库唯一索引阻止同一订单同时有多个待处理改派
2. 操作序列号检查拒绝乱序请求
3. 乐观锁版本号控制（`updated_at` 字段）

```python
# 乐观锁更新示例
updated = db.query(ReassignmentRecord) \
    .filter(
        ReassignmentRecord.id == reassignment_id,
        ReassignmentRecord.updated_at == current_updated_at,  # 版本号校验
        ReassignmentRecord.is_deleted == False
    ) \
    .update({
        "status": new_status,
        "updated_at": datetime.utcnow(),
    })

if updated == 0:
    raise BusinessException("记录已被其他操作修改，请刷新后重试")
```

## 七、改派相关数据模型

### 7.1 ReassignmentRecord 表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | String | 主键 |
| order_id | String | 关联订单 |
| from_engineer_id | String | 原工程师 |
| to_engineer_id | String | 新工程师 |
| previous_dispatch_id | String | 原派单ID |
| new_dispatch_id | String | 新派单ID |
| status | Enum | 改派状态 |
| operation_sequence | Integer | 操作序列号 |
| idempotent_key | String | 幂等键（唯一） |
| reason | String | 改派原因 |
| reason_type | Enum | 改派原因类型 |
| previous_order_status | Enum | 改派前订单状态 |
| new_order_status | Enum | 改派后订单状态 |
| snapshot_data | JSON | 状态快照 |
| operator_id | String | 操作人 |
| operator_name | String | 操作人姓名 |
| handled_at | DateTime | 处理时间 |

### 7.2 改派原因类型

```python
class ReassignmentReasonType(str, Enum):
    ENGINEER_REJECT = "engineer_reject"      # 工程师拒单
    SLA_TIMEOUT = "sla_timeout"              # SLA超时
    ENGINEER_UNAVAILABLE = "engineer_unavailable"  # 工程师无法履约
    CUSTOMER_REQUEST = "customer_request"    # 客户要求换人
    OPERATOR_ADJUST = "operator_adjust"      # 运营调整
    OTHER = "other"                          # 其他
```

## 八、取消操作的幂等处理

### 8.1 订单取消流程

取消同样需要幂等性和一致性保证：

```python
def cancel_order(
    self,
    order_id: str,
    cancel_reason: str,
    operator: str,
    idempotent_key: Optional[str] = None,
) -> Order:
    
    # 1. 幂等键检查
    if idempotent_key:
        existing = self.db.query(OrderCancelRecord).filter(
            OrderCancelRecord.idempotent_key == idempotent_key
        ).first()
        if existing:
            return self.get_by_id(order_id)
    
    # 2. 状态机校验（只有特定状态可取消）
    self._validate_cancel_status(order)
    
    # 事务开始
    with self.db.begin_nested():
        
        # 3. 更新订单状态
        order.status = OrderStatus.CANCELLED
        order.cancel_reason = cancel_reason
        order.cancelled_at = datetime.utcnow()
        order.cancelled_by = operator
        
        # 4. 取消相关派单
        self._cancel_related_dispatches(order_id)
        
        # 5. 释放工程师负载
        self._release_engineer_load(order)
        
        # 6. 释放库存预留
        self._release_stock_reservation(order_id)
        
        # 7. 关闭SLA
        self._close_sla_records(order_id)
        
        # 8. 记录取消日志（带幂等键）
        if idempotent_key:
            cancel_record = OrderCancelRecord(
                order_id=order_id,
                idempotent_key=idempotent_key,
                cancel_reason=cancel_reason,
                operator=operator,
            )
            self.db.add(cancel_record)
    
    self.db.commit()
    return order
```

## 九、一致性校验机制

### 9.1 定时对账任务

每日凌晨运行一致性校验，检测不一致数据：

```python
def check_consistency(self) -> List[dict]:
    """
    数据一致性检查
    返回不一致的记录列表
    """
    issues = []
    
    # 检查1: 改派中但订单状态不对
    pending_reassignments = self.db.query(ReassignmentRecord).filter(
        ReassignmentRecord.status == ReassignmentStatus.PENDING,
        ReassignmentRecord.is_deleted == False,
    ).all()
    
    for ra in pending_reassignments:
        order = self.order_service.get_by_id(ra.order_id)
        if order.status != OrderStatus.REASSIGNING:
            issues.append({
                "type": "order_status_mismatch",
                "reassignment_id": ra.id,
                "order_id": ra.order_id,
                "expected": OrderStatus.REASSIGNING,
                "actual": order.status,
            })
    
    # 检查2: 工程师负载与实际订单数不符
    # 检查3: 库存预留与订单状态不符
    # 检查4: 重复派单检测
    
    return issues
```

### 9.2 自动修复机制

对检测到的不一致，根据严重程度自动修复或告警：

| 问题类型 | 处理方式 |
|----------|---------|
| 状态不一致 | 自动回滚到正确状态 |
| 负载计数错误 | 重新计算并修正 |
| 库存预留泄漏 | 自动释放过期预留 |
| 重复派单 | 人工介入处理 |

## 十、相关代码参考

- 改派服务：[modules/sla/service.py](file:///c:/0601solocoder/kt-285-1/backend/modules/sla/service.py)
- 数据模型：[common/models/sla.py](file:///c:/0601solocoder/kt-285-1/backend/common/models/sla.py)
- 幂等键工具：[common/utils.py](file:///c:/0601solocoder/kt-285-1/backend/common/utils.py)
- 订单状态机：[modules/order/states.py](file:///c:/0601solocoder/kt-285-1/backend/modules/order/states.py)
- API接口：[api/routes/sla.py](file:///c:/0601solocoder/kt-285-1/backend/api/routes/sla.py)
