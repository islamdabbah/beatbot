"""Audio -> MIDI transcription using Spotify's basic-pitch (free, offline, ONNX).
Tested: transcribes generated preview WAVs to MIDI and the detected maqam
matches the maqam the song was generated in.
"""
def transcribe_to_pitches(audio_path):
    """Returns (midi_data, pitches) — pitches are MIDI note numbers (floats)."""
    from basic_pitch.inference import predict, Model
    from basic_pitch import ICASSP_2022_MODEL_PATH
    import pathlib
    onnx = pathlib.Path(ICASSP_2022_MODEL_PATH).parent / "nmp.onnx"
    _, midi_data, note_events = predict(audio_path, Model(str(onnx)))
    pitches = [float(n[2]) for n in note_events]
    return midi_data, pitches

def transcribe_to_file(audio_path, out_path):
    midi_data, pitches = transcribe_to_pitches(audio_path)
    midi_data.write(out_path)
    return out_path, len(pitches)
