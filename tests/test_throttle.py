import httpx

from ingest.http import HostThrottle


class FakeClock:
    def __init__(self):
        self.t = 100.0
        self.slept: list[float] = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(round(s, 3))
        self.t += s


def test_throttle_spaces_requests_per_host():
    clock = FakeClock()
    hook = HostThrottle(1.0, clock=clock.now, sleep=clock.sleep)
    a = httpx.Request("GET", "https://a.example/x")
    b = httpx.Request("GET", "https://b.example/x")
    hook(a)            # first call to a: no wait
    clock.t += 0.25
    hook(b)            # other host: no wait
    hook(a)            # 0.25 s after the last call to a: wait 0.75 s
    clock.t += 5
    hook(a)            # long gap: no wait
    assert clock.slept == [0.75]
