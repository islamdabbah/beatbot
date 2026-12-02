# User-takeover guard for the mouse-automation layer (spec section 14).
# Rule from Islam (Dec 2): while BeatBot drives the mouse, ANY user mouse/keyboard
# input means PAUSE and ASK: "أكمل أنا ولا هتكمل إنت؟" - the user always wins.
# The listener is injected so the state machine is fully testable headless.
import threading


class TakeoverGuard:
    # states: idle -> driving -> paused_ask -> driving | user_control | done
    ASK = "وقفت. تحب أكمل أنا ولا هتكمل إنت؟"

    def __init__(self, ask, listener_factory=None):
        """ask(text) shows the question and returns 'continue' or 'user'.
        listener_factory(on_input) starts a global input hook (pynput in the
        mouse layer; a fake in tests) and returns an object with .stop()."""
        self._ask = ask
        self._listener_factory = listener_factory
        self._listener = None
        self.state = "idle"
        self._lock = threading.Lock()

    def start(self):
        with self._lock:
            self.state = "driving"
            if self._listener_factory:
                self._listener = self._listener_factory(self._on_user_input)

    def _on_user_input(self):
        with self._lock:
            if self.state == "driving":
                self.state = "paused_ask"
        # ask outside the lock: the listener thread must not block on the UI
        if self.state == "paused_ask":
            answer = self._ask(self.ASK)
            with self._lock:
                self.state = "driving" if answer == "continue" else "user_control"

    def may_act(self):
        """The mouse layer calls this before EVERY single action."""
        return self.state == "driving"

    def finish(self):
        with self._lock:
            self.state = "done"
            lst, self._listener = self._listener, None
        if lst:
            lst.stop()


def pynput_listener(on_input):
    """Real global hook (Windows PC phase). Import is lazy: tests never need it."""
    from pynput import mouse, keyboard
    fired = {"hit": False}

    def once(*a, **k):
        if not fired["hit"]:
            fired["hit"] = True
            on_input()

    m = mouse.Listener(on_click=once)   # his rule: pause on CLICK or KEY, never on mere movement
    k = keyboard.Listener(on_press=once)
    m.start(); k.start()

    class _Stop:
        def stop(self):
            m.stop(); k.stop()
    return _Stop()
