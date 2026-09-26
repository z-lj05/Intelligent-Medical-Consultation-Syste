from enum import Enum

from passlib.context import CryptContext
from sqlalchemy import Boolean, Column, Integer, String
from sqlalchemy.orm import relationship

from .base import BaseModel

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class UserRole(str, Enum):
    """后台账号角色。

    注意这里要的 `Enum` 是**标准库的 enum.Enum**，不是 SQLAlchemy 的 Enum 列类型。
    两者同名但完全不同：SQLAlchemy 的 Enum 是给 Column 用的列类型定义，
    拿它当基类（`class UserRole(str, Enum)`）不会生成真正的枚举——
    成员会退化成普通字符串，`.value` 直接 AttributeError。
    因为声明成了 str 子类、且全项目的角色比较都写字符串字面量（`role != "doctor"`），
    这个错误一直被掩盖着，只在调用 `.value` 时才会暴露。
    """
    ADMIN = "admin"
    SUPERADMIN = "superadmin"
    DOCTOR = "doctor"
    PHARMACIST = "pharmacist"
    CASHIER = "cashier"
    LAB = "lab"


class Admin(BaseModel):
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    role = Column(String(20), default=UserRole.ADMIN, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)

    @staticmethod
    def get_password_hash(password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str) -> bool:
        return pwd_context.verify(plain_password, self.password)
