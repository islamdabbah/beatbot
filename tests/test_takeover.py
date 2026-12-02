import sys, os, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mixeldabbah.takeover import TakeoverGuard

results = []
def check(name, cond):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)

# fake listener: captures the hook so the test can fire a user input
def make_fake():
    box = {}
    def factory(on_input):
        box["fire"] = on_input
        class S:
            stopped = False
            def stop(self): self.stopped = True
        s = S(); box["listener"] = s
        return s
    return box, factory

# 1. no user input: automation may act, finish stops the hook
box, fac = make_fake()
g = TakeoverGuard(ask=lambda t: "continue", listener_factory=fac)
g.start()
check("drives when quiet", g.may_act())
g.finish()
check("listener stopped on finish", box["listener"].stopped)

# 2. user input -> pause -> ask -> user says continue -> drives again
asked = []
box, fac = make_fake()
g = TakeoverGuard(ask=lambda t: asked.append(t) or "continue", listener_factory=fac)
g.start()
box["fire"]()
check("asked on takeover", asked == [TakeoverGuard.ASK])
check("resumes after continue", g.may_act())

# 3. user says they drive -> automation stops for good
box, fac = make_fake()
g = TakeoverGuard(ask=lambda t: "user", listener_factory=fac)
g.start()
box["fire"]()
check("user wins", not g.may_act() and g.state == "user_control")

# 4. input while not driving does nothing (no spurious asks)
asked = []
g = TakeoverGuard(ask=lambda t: asked.append(t) or "continue")
g._on_user_input()
check("no ask when idle", not asked)

failed = [n for n, ok in results if not ok]
print(f"\nSCOREBOARD: {len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
