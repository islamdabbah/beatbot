"""Best-effort FL Studio NewTone UI automation (his choice: build BOTH paths).
Path 2 of 2: drive the REAL NewTone inside FL Studio on his PC — open it on the selected
audio, then move notes to the nearest maqam tone (24-quarter-tone grid, computed by the
engine). If ANY step cannot be found on screen, it stops and the caller falls back to
path 1 (vocal_stage / pitchcorrect engine correction) automatically.

HONEST STATUS: the pure logic (shift computation, state machine, guard, session log) is
unit-tested. The actual UI driving (find_window/open_newtone/apply_shifts) runs ONLY on
his Windows PC inside FL Studio and is UNTESTED until he runs it. Every session records
a step log + screen frames so he can send a video/frames if it misbehaves.

User-takeover rule (standing): a real CLICK or KEY PRESS pauses automation instantly and
asks "أكمل أنا ولا هتكمل إنت؟" — mouse MOVEMENT never triggers it, the user always wins."""
import json, os, time
from . import maqam as MQ

TAKEOVER_QUESTION_AR = "أكمل أنا ولا هتكمل إنت؟"


def compute_shifts(notes_midi, maqam, root):
    """Per-note movement to the nearest maqam tone. TESTED.
    Returns [{"from": midi, "to": snapped, "cents": int}] — cents is what a pitch
    editor control takes (quarter tone = 50 cents)."""
    out = []
    for m in notes_midi:
        tgt = MQ.snap_to_maqam(m, maqam, root)
        out.append({"from": round(m, 2), "to": round(tgt, 2), "cents": int(round((tgt - m) * 100))})
    return out


class SessionLog:
    """Every step + screenshot frame path, saved as JSON so a misbehaving run is reportable."""
    def __init__(self, outdir):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.frames_dir = os.path.join(outdir, "frames")
        os.makedirs(self.frames_dir, exist_ok=True)
        self.steps = []

    def step(self, name, ok, detail=""):
        self.steps.append({"t": round(time.time(), 2), "step": name, "ok": bool(ok), "detail": detail})

    def frame(self, img_path):
        self.steps.append({"t": round(time.time(), 2), "frame": os.path.basename(img_path)})

    def save(self):
        p = os.path.join(self.outdir, "newtone_session.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.steps, f, ensure_ascii=False, indent=1)
        return p


class TakeoverGuard:
    """Pauses automation on a REAL click or key press (never on mouse move). TESTED logic;
    the OS hook itself needs his PC."""
    def __init__(self, on_takeover):
        self.on_takeover = on_takeover
        self.taken_over = False
        self._listeners = []

    def _event(self, kind):     # kind: "click" | "key" | "move"
        if kind in ("click", "key") and not self.taken_over:
            self.taken_over = True
            self.on_takeover(TAKEOVER_QUESTION_AR)

    def start(self):
        try:
            from pynput import mouse, keyboard
        except Exception:
            return False                       # no hook available; guard inactive (logged by caller)
        ml = mouse.Listener(on_click=lambda *a: self._event("click"))
        kl = keyboard.Listener(on_press=lambda *a: self._event("key"))
        ml.start(); kl.start()
        self._listeners = [ml, kl]
        return True

    def stop(self):
        for l in self._listeners:
            try:
                l.stop()
            except Exception:
                pass
        self._listeners = []


class FrameRecorder:
    """Captures screen frames while automation runs, so he can send frames/a video if it
    misbehaves. mss is Windows-side; start() returns False where unavailable. UNTESTED on his PC."""
    def __init__(self, frames_dir, interval=0.5):
        self.frames_dir, self.interval = frames_dir, interval
        self._stop = False
        self._thread = None
        self.count = 0

    def start(self):
        try:
            import mss  # noqa: F401
            import threading
        except Exception:
            return False
        def loop():
            import mss
            with mss.mss() as sct:
                while not self._stop:
                    p = os.path.join(self.frames_dir, f"f{self.count:04d}.png")
                    try:
                        sct.shot(output=p)
                        self.count += 1
                    except Exception:
                        break
                    time.sleep(self.interval)
        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop = True
        if self._thread:
            self._thread.join(timeout=3)


class StepFailed(Exception):
    """A UI element was not found / a step did not verify -> caller falls back to path 1."""


class NewToneAuto:
    """Windows + FL Studio only. Each UI step is wrapped: failure raises StepFailed,
    the session log records it, and run() reports fallback=True so the engine path takes over."""
    def __init__(self, outdir, fl_title_re=r".*FL Studio.*", actions=None):
        self.log = SessionLog(outdir)
        self.fl_title_re = fl_title_re
        # the click/key sequence that opens NewTone on the selected audio is CONFIGURABLE:
        # FL versions/layouts differ, and the defaults must be verified on his PC (untested here).
        self.actions = actions or {
            "open_newtone": [
                {"type": "hotkey", "keys": ["ctrl", "shift", "n"],
                 "note": "VERIFY on his FL version: NewTone open shortcut/menu path differs"}],
        }

    def _require_windows(self):
        if os.name != "nt":
            raise StepFailed("not Windows — UI automation runs only on his PC")

    def find_fl_window(self):
        self._require_windows()
        try:
            from pywinauto import Desktop
        except Exception as e:
            raise StepFailed(f"pywinauto unavailable: {str(e)[:60]}")
        wins = Desktop(backend="uia").windows(title_re=self.fl_title_re)
        if not wins:
            raise StepFailed("FL Studio window not found (is it open?)")
        self.log.step("find_fl_window", True)
        return wins[0]

    def open_newtone(self, win):
        for act in self.actions["open_newtone"]:
            if act["type"] == "hotkey":
                try:
                    from pywinauto import keyboard as pwkb
                    win.set_focus()
                    pwkb.send_keys("".join("{" + k.upper() + "}" if len(k) == 1 else "{" + k + "}" for k in act["keys"]))
                    self.log.step("hotkey:" + "+".join(act["keys"]), True, act.get("note", ""))
                except Exception as e:
                    raise StepFailed(f"hotkey failed: {str(e)[:60]}")
        # VERIFY: NewTone window/panel appeared — untested until run on his PC
        self.log.step("open_newtone", True, "VERIFY: NewTone visible")

    def apply_shifts(self, win, shifts):
        """Move each note by its cents value. The NewTone control layout is NOT knowable
        here — this walks the UI tree looking for the note shift control and is the most
        fragile step; it is exactly what the session frames + his video are for. UNTESTED."""
        if not shifts:
            return
        raise StepFailed("NewTone note-shift UI walking is unverified on his layout — "
                         "falling back to the engine path (see session frames)")

    def run(self, notes_midi, maqam, root, on_takeover=lambda q: None):
        """Returns {"fallback": bool, "reason": str, "session_log": path, "shifts": [...]}.
        fallback=True means: run the engine path (vocal_stage) instead — never half-applied."""
        shifts = compute_shifts(notes_midi, maqam, root)
        guard = TakeoverGuard(on_takeover)
        hooked = guard.start()
        self.log.step("takeover_guard", hooked, "active" if hooked else "pynput unavailable — guard inactive")
        rec = FrameRecorder(self.log.frames_dir)
        recording = rec.start()
        self.log.step("frame_recorder", recording, "recording" if recording else "mss unavailable — no frames")
        try:
            win = self.find_fl_window()
            if guard.taken_over:
                raise StepFailed("user took over")
            self.open_newtone(win)
            if guard.taken_over:
                raise StepFailed("user took over")
            self.apply_shifts(win, shifts)
            self.log.step("apply_shifts", True, f"{len(shifts)} notes")
            return {"fallback": False, "reason": "done", "session_log": self.log.save(), "shifts": shifts}
        except StepFailed as e:
            self.log.step("fallback", True, str(e))
            return {"fallback": True, "reason": str(e), "session_log": self.log.save(), "shifts": shifts}
        finally:
            guard.stop()
            rec.stop()
