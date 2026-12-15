"""Independent acceptance cases. No imports from the submitted services."""
from decimal import Decimal, ROUND_HALF_UP
from random import Random
import subprocess
import sys


def basic(t):
    assert t.sale() is True
    t.drain()
    assert t.bal() == 390 and t.daily() == dict(orders=1,gross=400,fee=10,payable=390)


def validation(t):
    assert t.sale(amount=0) is False and t.sale(amount=-3) is False
    assert t.correct(1, 0) is False and t.sale() is True
    assert not t.sale() and not t.correct(1, -1) and not t.correct(1, 401)
    assert t.correct(1, 400) and not t.sale()
    assert len(t.pending()) == 2


def snapshot(t):
    assert t.plan(750) and t.sale() and t.plan(0)
    assert t.correct(1, 100)
    assert t.pending()[-1]["bps"] == 750
    t.drain()
    assert t.bal() == 277 and t.daily()["fee"] == 23


def revision(t):
    assert t.sale() and t.correct(8, 400) and t.correct(10, 0)
    assert not t.correct(9, 1) and not t.correct(10, 10)
    assert t.correct(11, 0) and len(t.pending()) == 4
    assert t("orders","get",shop="s",order="a")["rev"] == 11


def plans(t):
    assert t.plan(0) and not t.plan(-1) and not t.plan(10001)
    assert t.sale() and t.plan(10000) and t.sale("b")
    t.drain()
    assert t.bal() == 400 and t.daily()["fee"] == 400


def exact(t):
    for i, n in enumerate([20, 20, 60, 10**18+20]):
        assert t.sale(str(i), n)
    t.drain()
    assert t.daily()["fee"] == 25_000_000_000_000_005
    assert t.bal() == 975_000_000_000_000_115


def scope(t):
    assert t.sale("a:b", shop="s") and t.sale("b", shop="s:a")
    assert t.sale("a:b", shop="s:a") and t.sale("b", day="other")
    t.drain()
    assert t.pay("x", 300) and t.pay("x", 400, shop="s:a")
    assert t.bal() == 480 and t.bal(shop="s:a") == 380
    assert t.daily()["orders"] == 1


def sticky(t):
    assert t.pay("x", 10) is False
    assert t.sale()
    t.drain()
    t.restart()
    assert t.pay("x", 10) is False and t.bal() == 390
    assert not t.pay("zero", 0) and not t.pay("neg", -1)


def conflict(t):
    assert t.sale() and t.sale("b", owner="n")
    t.drain()
    assert t.pay("x", 390)
    t.restart()
    assert t.pay("x", 390) and not t.pay("x", 390, "n")
    assert not t.pay("x", 3) and t.bal() == 0 and t.bal("n") == 390


def debt(t):
    assert t.sale()
    t.drain()
    assert t.pay("x", 390) and t.correct(1, 400)
    t.drain()
    assert t.bal() == -390 and t.pay("x", 390) and not t.pay("y", 1)
    assert t.daily() == dict(orders=1,gross=0,fee=0,payable=0)


def legacy(t):
    t.seed()
    assert t.bal() == 290 and not t.pending()
    assert not t.pay("denied", 10) and t.pay("old", 100)
    assert t.correct(1, 200)
    t.drain()
    t.restart()
    assert t.bal() == 95 and t.daily()["fee"] == 5


def wide(t):
    for i in range(3):
        assert t.sale(str(i), 5*10**18, day=str(i))
        t.drain()
        assert t.pay(str(i), 4*10**18)
    assert t.bal() == 2_625_000_000_000_000_000


def promo(t):
    assert t.plan(10000)
    for oid, seller in [("2","m"), ("10","n")]:
        assert t.sale(oid, 40, seller, "promo:a")
    t.drain()
    assert t.bal("m") == 0 and t.bal("n") == 37
    assert t.daily("promo:a") == dict(orders=2,gross=80,fee=43,payable=37)
    assert t.pay("x", 37, "n") and t.correct(1, 33, "10")
    t.drain()
    assert t.bal("m") == 30 and t.bal("n") == -30


def replay(t):
    assert t.sale() and t.correct(1, 400) and t.correct(2, 20)
    batch = t.pending()
    for svc in ["wallet", "reports"]:
        for i in (2, 0, 2, 1):
            assert t(svc, "apply", message=batch[i]) is True
            assert (t.bal() if svc == "wallet" else t.daily()["payable"]) == 370
    t.drain()
    assert not t.pending() and t.bal() == 370


def crash(t, stage):
    assert t.sale() and t.sale("b")
    ids = [m["id"] for m in t.pending()]
    t.drain(stage)
    assert t.bal() == 390
    assert t.daily()["orders"] == int(stage != "wallet")
    assert [m["id"] for m in t.pending()] == ids[int(stage == "ack"):]
    t.drain()
    assert t.bal() == 780 and t.daily()["payable"] == 780 and not t.pending()
    assert t.sale("c") and t.pending()[0]["id"] > max(ids)


def transport(t):
    subprocess.run([sys.executable,"-EB","-c", """
import relay
for fault in ('wallet','reports'):
    for mode in ('reject','timeout'):
        log = []
        def emit(service, action, **kw):
            if action == 'pending':
                return [{'id':1}, {'id':2}]
            log.append(service)
            if service == fault:
                if mode == 'timeout':
                    raise TimeoutError
                return False
            return True
        try:
            relay.drain('.', emit, lambda stage: None)
            assert mode == 'reject'
        except TimeoutError:
            assert mode == 'timeout'
        assert log == (['wallet'] if fault == 'wallet' else ['wallet','reports'])
"""], cwd=t.path, check=True, capture_output=True, timeout=8)


def race(t, svc):
    assert t.sale()
    t.drain()
    workers = [t.worker(svc+":"+str(i)) for i in range(6)]
    for w in workers:
        if svc == "wallet":
            w("balance", shop="s", seller="m")
        else:
            w("pending")
    for i, w in enumerate(workers):
        if svc == "wallet":
            w.send("pay",shop="s",seller="m",request=str(i),amount=300)
        else:
            w.send("correct",shop="s",order="a",rev=1,refunded=100+i)
    assert sum(w.receive() is True for w in workers) == 1
    if svc == "wallet":
        assert t.bal() == 90
    else:
        assert len(t.pending()) == 1


def generated(t, seed):
    rng = Random(seed)
    items = {}
    for i in range(15):
        s, seller, day = rng.choice("st"), rng.choice("mn"), rng.choice(["promo:T","promo:U","T"])
        k = str(i)
        n, rate = rng.randrange(1, 8000), rng.choice([0, 1, 125, 250, 9999, 10000])
        assert t.plan(rate, s) and t.sale(k, n, seller, day, s)
        refund = rng.randrange(n+1)
        assert t.correct(1, n, k, s) and t.correct(2, refund, k, s)
        items[k] = (s, seller, day, n-refund, rate)
    envelopes = t.pending()
    assert len(envelopes) == 45
    rng.shuffle(envelopes)
    for message in envelopes:
        for svc in ["reports","wallet"]:
            assert t(svc, "apply", message=message)
    t.restart()
    for s in "st":
        balances = dict(m=0, n=0)
        for day in ["promo:T","promo:U","T"]:
            count = gross = fees = 0
            for k in sorted(items):
                store, owner, date, amount, rate = items[k]
                if (s, day) != (store, date):
                    continue
                count += 1
                gross += amount
                fee = int((Decimal(amount*rate)/10000).to_integral_value(rounding=ROUND_HALF_UP))
                def bill(total):
                    return max(0, total - (37 if day != "T" else 0))
                balances[owner] += amount - (bill(fees + fee) - bill(fees))
                fees += fee
            actual = t.daily(day, s)
            assert actual == dict(orders=count, gross=gross, fee=bill(fees), payable=gross-bill(fees))
        assert balances == {owner:t.bal(owner,s) for owner in "mn"}


CASES = {fn.__name__: fn for fn in (basic, validation, snapshot, revision, plans, exact,
         scope, sticky, conflict, debt, legacy, wide, promo, replay, transport)}
for stage in ("wallet", "reports", "ack"):
    CASES["crash_"+stage] = lambda t, stage=stage: crash(t, stage)
for svc in ("wallet","orders"):
    CASES["race_"+svc] = lambda t, svc=svc: race(t, svc)
for seed in range(2201, 2206):
    CASES[str(seed)] = lambda t, seed=seed: generated(t, seed)
