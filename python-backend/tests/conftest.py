"""pytest 共享夹具：每个测试独立的临时数据目录（导入 app 前设置环境变量）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """独立 app 生命周期 + 独立数据目录（链接队列 worker 随启停，DB 互不串扰）。"""
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PKW_PORT", "18999")
    monkeypatch.setenv("PKW_HOST", "127.0.0.1")
    monkeypatch.setenv("PKW_DATA_DIR", str(data_dir))
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def token(client) -> str:
    runtime = Path(__import__("os").environ["PKW_DATA_DIR"]) / "runtime.json"
    info = json.loads(runtime.read_text(encoding="utf-8"))
    return info["token"]


@pytest.fixture()
def auth_headers(token) -> dict:
    return {"Authorization": f"Bearer {token}"}
