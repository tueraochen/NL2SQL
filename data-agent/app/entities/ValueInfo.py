from dataclasses import dataclass

# 实体类
@dataclass
class ValueInfo:
    id: str
    value: str
    column_id: str
