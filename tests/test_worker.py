"""worker 的心跳：卡住太久就不再延長隱藏時間。不用 AWS，sqs 換成假的。"""

from __future__ import annotations

import threading

from app import worker


class FakeSqs:
    def __init__(self) -> None:
        self.calls = 0

    def change_message_visibility(self, **_: object) -> None:
        self.calls += 1


def test_heartbeat_gives_up_after_limit(monkeypatch):
    sqs = FakeSqs()
    monkeypatch.setattr(worker.c, "sqs", lambda: sqs)
    monkeypatch.setattr(worker.c, "queue_url", lambda: "q")
    monkeypatch.setattr(worker, "HEARTBEAT_SECONDS", 0.01)

    stop = threading.Event()                      # 模擬 worker 卡死：永遠不 set
    t = threading.Thread(target=worker.heartbeat, args=("r", stop, 0.1), daemon=True)
    t.start()
    t.join(timeout=3)
    assert not t.is_alive()                       # 超過期限就自己停了
    assert 1 <= sqs.calls <= 15                   # 期限內有延長，之後沒有


def test_heartbeat_stops_when_done(monkeypatch):
    sqs = FakeSqs()
    monkeypatch.setattr(worker.c, "sqs", lambda: sqs)
    monkeypatch.setattr(worker.c, "queue_url", lambda: "q")
    monkeypatch.setattr(worker, "HEARTBEAT_SECONDS", 0.01)

    stop = threading.Event()
    t = threading.Thread(target=worker.heartbeat, args=("r", stop, 60), daemon=True)
    t.start()
    stop.set()
    t.join(timeout=3)
    assert not t.is_alive()
