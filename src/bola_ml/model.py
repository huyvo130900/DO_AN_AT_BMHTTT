"""Mô hình users/objects: thiết lập danh tính và gieo (seed) object cho nạn nhân.

Đây là bước "model users/objects" trong yêu cầu đề tài. Mỗi object-level
operation cần một object CÓ THẬT, do nạn nhân sở hữu, để kẻ tấn công thử truy cập.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from .client import Client


@dataclass
class Identity:
    name: str
    username: str
    password: str
    role: str


class World:
    """Giữ các client đã đăng nhập và các object đã gieo cho nạn nhân."""

    def __init__(self, base_url: str, identities: dict[str, dict]):
        self.base_url = base_url
        self.identities: dict[str, Identity] = {
            k: Identity(name=k, **v) for k, v in identities.items()
        }
        self.clients: dict[str, Client] = {}
        self.exchanges: list = []

    def login_all(self) -> dict[str, bool]:
        """Đăng nhập toàn bộ danh tính; trả về trạng thái từng tài khoản."""
        status = {}
        for name, idt in self.identities.items():
            c = Client(self.base_url, actor=name)
            ok = c.login(idt.username, idt.password)
            self.clients[name] = c
            self.exchanges.extend(c.log)
            status[name] = ok
        return status

    def client(self, name: str) -> Client:
        return self.clients[name]

    # ---- Gieo object cho nạn nhân -----------------------------------------
    def seed_order(self, owner: str = "victim") -> dict:
        """Nạn nhân tạo một đơn hàng; trả về {id, marker} để oracle so khớp."""
        c = self.client(owner)
        marker = f"SEED-{uuid.uuid4().hex[:8]}"
        ex = c.request("POST", "/orders", json_body={
            "delivery_address": marker,          # dấu vết để nhận ra dữ liệu nạn nhân
            "phone_number": "000-victim",
            "items": [],
        })
        self.exchanges.append(ex)
        if ex.status == 201 and isinstance(ex.resp_json, dict):
            return {"id": ex.resp_json.get("id"), "marker": marker,
                    "user_id": ex.resp_json.get("user_id")}
        raise RuntimeError(f"Không gieo được order (status {ex.status})")

    def victim_profile(self, owner: str = "victim") -> dict:
        """Lấy hồ sơ nạn nhân để biết username và giá trị hiện tại."""
        c = self.client(owner)
        ex = c.request("GET", "/profile")
        self.exchanges.append(ex)
        return ex.resp_json or {}
