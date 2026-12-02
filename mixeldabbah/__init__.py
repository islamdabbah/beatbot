from . import maqam, midi_engine

# Installed layout: <root>\python\python.exe and <root>\models. Point torch/demucs at the
# bundled weights so nothing is downloaded at first run (offline install). Linux-tested logic only.
import os as _os, sys as _sys
_models = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(_sys.executable))), "models")
if _os.path.isdir(_models):
    _os.environ.setdefault("TORCH_HOME", _models)
