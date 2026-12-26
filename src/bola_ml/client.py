"""HTTP client mỏng, có đăng nhập và ghi log mọi request/response.

Mọi lời gọi đi qua đây để phục vụ tái lập: lưu lại method, url, status,
và một bản rút gọn của body nhằm so khớp dữ liệu nạn nhân trong oracle.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import requests


@dataclass
class Exchange:
    """Một cặp request/response đã được ghi lại."""
    actor: str
    method: str
    url: str
    status: int
    elapsed_ms: float
    req_body: Any = None
    resp_json: Any = None
    resp_text: str = ""

    def to_dict(self) -> dict:
        return {
            "actor": self.actor,
            "method": self.method,
            "url": self.url,
            "status": self.status,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "req_body": self.req_body,
            "resp_json": self.resp_json,
        }


@dataclass
class Client:
    """Client gắn với một danh tính (actor). Tự đính kèm Bearer token."""
    base_url: str
    actor: str = "anon"
    token: str | None = None
    log: list[Exchange] = field(default_factory=list)

    def _headers(self) -> dict:
        h = {"Accept": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def request(self, method: str, path: str, *, json_body: Any = None,
                data: Any = None) -> Exchange:
        url = self.base_url.rstrip("/") + path
        t0 = time.perf_counter()
        resp = requests.request(
            method, url, headers=self._headers(),
            json=json_body, data=data, timeout=15,
        )
        elapsed = (time.perf_counter() - t0) * 1000
        try:
            parsed = resp.json()
        except ValueError:
            parsed = None
        ex = Exchange(
            actor=self.actor, method=method, url=url, status=resp.status_code,
            elapsed_ms=elapsed, req_body=json_body if json_body is not None else data,
            resp_json=parsed, resp_text=resp.text[:2000],
        )
        self.log.append(ex)
        return ex

    def login(self, username: str, password: str) -> bool:
        """Đăng nhập OAuth2 password flow; lưu token nếu thành công."""
        url = self.base_url.rstrip("/") + "/token"
        t0 = time.perf_counter()
        resp = requests.post(
            url, data={"username": username, "password": password}, timeout=15
        )
        elapsed = (time.perf_counter() - t0) * 1000
        self.log.append(Exchange(
            actor=self.actor, method="POST", url=url, status=resp.status_code,
            elapsed_ms=elapsed, req_body={"username": username, "password": "***"},
            resp_json={"token": "***"} if resp.ok else None,
        ))
        if resp.ok:
            self.token = resp.json().get("access_token")
            return self.token is not None
        return False
