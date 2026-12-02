# name=Mix El Dabbah Adapter
# FL Studio MIDI scripting adapter (API v8+; useGlobalIndex needs v26).
# Receives text commands as SysEx (F0 7D <ascii> F7) from the Mix El Dabbah
# plugin / companion and sets parameters of plugins on the channel rack or mixer.
# Commands (ascii, comma separated):
#   dump                                   -> write plugin+param list to a JSON file
#   set,<where>,<index>,<slot>,<param>,<v> -> where = ch|mx, param = name or index, v = 0..1
# STATUS: written from the FL Studio API stubs docs. NOT RUN inside FL Studio.
import json, os

try:
    import plugins, channels, mixer, device  # provided by FL Studio
except ImportError:  # allows the logic to be unit-tested outside FL
    plugins = channels = mixer = device = None

DUMP_PATH = os.path.join(os.path.expanduser("~"), "MixElDabbah_fl_plugins.json")

def _find_param(index, slot, param, use_global):
    if str(param).lstrip("-").isdigit():
        return int(param)
    want = str(param).strip().lower()
    n = plugins.getParamCount(index, slot, use_global)
    for i in range(min(n, 4096)):
        nm = plugins.getParamName(i, index, slot, use_global)
        if nm and nm.strip().lower() == want:
            return i
    return -1

def handle_command(text):
    parts = [p.strip() for p in text.split(",")]
    if not parts:
        return "empty"
    if parts[0] == "dump":
        out = []
        for ch in range(channels.channelCount()):
            if plugins.isValid(ch, -1, True):
                out.append({"where": "ch", "index": ch, "name": plugins.getPluginName(ch, -1, False, True),
                            "params": {plugins.getParamName(i, ch, -1, True): i
                                       for i in range(min(plugins.getParamCount(ch, -1, True), 4096))
                                       if plugins.getParamName(i, ch, -1, True)}})
        with open(DUMP_PATH, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        return "dumped %d" % len(out)
    if parts[0] == "set" and len(parts) == 6:
        where, index, slot, param, val = parts[1], int(parts[2]), int(parts[3]), parts[4], float(parts[5])
        val = max(0.0, min(1.0, val))
        use_global = where == "ch"
        if not plugins.isValid(index, slot, use_global):
            return "no plugin there"
        pi = _find_param(index, slot, param, use_global)
        if pi < 0:
            return "param not found"
        plugins.setParamValue(val, pi, index, slot, 0, use_global)
        return "ok"
    return "unknown command"

def OnSysEx(event):
    data = bytes(event.sysex)
    if len(data) > 3 and data[0] == 0xF0 and data[1] == 0x7D:
        event.handled = True
        try:
            handle_command(data[2:-1].decode("ascii", "ignore"))
        except Exception as e:  # never crash FL
            print("MixElDabbah adapter error:", e)
