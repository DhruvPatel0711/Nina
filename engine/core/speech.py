"""Speech to text with Parakeet, on the processor of this computer. Called through ModelClient.transcribe only.

The program never downloads the model by itself. Without the package or the model, the page shows no microphone.
"""
import os
from functools import cache
from importlib.util import find_spec
from pathlib import Path
from threading import Lock

MODEL = "istupakov/parakeet-tdt-0.6b-v2-onnx"  # NVIDIA Parakeet, English, CC-BY-4.0.
FILES = ["encoder-model.int8.onnx", "decoder_joint-model.int8.onnx", "nemo128.onnx", "config.json", "vocab.txt"]
RATE = 16000
LONGEST = 60  # Seconds in one recording.
SILENT = 0.003  # The loudest sample of a recording without speech. The model may make up words for silence.
_one = Lock()  # Loading takes seconds and 0.9 GB, so two requests must not both do it.


def folder() -> Path | None:
    """Where the model is, or None if something it needs is missing. Never looks on the network."""
    if not all(map(find_spec, ("onnx_asr", "onnxruntime", "numpy"))):
        return None
    # Looked up by hand. huggingface_hub fixes its folder when it is first imported, and reading a paper moves that folder (engine/docs/parse.py).
    for home in filter(None, (os.environ.get("HF_HOME"), Path.home() / ".cache/huggingface")):
        for found in Path(home, "hub", "models--" + MODEL.replace("/", "--"), "snapshots").glob("*"):
            if all((found / name).exists() for name in FILES):
                return found
    return None


@cache
def _recognizer():
    # shortcut: once used, it stays in memory until Nina stops. Unload it after a quiet time if 0.9 GB is missed.
    import onnx_asr
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 6
    return onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", folder(), quantization="int8", sess_options=options, providers=["CPUExecutionProvider"])


def transcribe(sound: bytes) -> str:
    """The words in a recording: one channel of 16-bit numbers, 16,000 a second. "" for silence."""
    import numpy as np
    audio = np.frombuffer(sound, "<i2").astype(np.float32) / 32768
    peak = float(np.abs(audio).max()) if len(audio) >= 0.3 * RATE else 0.0
    if peak < SILENT:
        return ""
    with _one:
        return _recognizer().recognize(audio * min(0.5 / peak, 20), sample_rate=RATE).strip()
