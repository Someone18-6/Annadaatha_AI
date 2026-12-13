"""Install and check the per-language reference voices for the IndicF5 service. Run with the IndicF5 venv's Python.

  Show what is configured and what is missing:
      python indicf5_service\\setup_reference.py --list
  Find out what a recording REALLY contains (format, and with --check its language and words as heard by Whisper) before trusting its file name:
      python indicf5_service\\setup_reference.py --describe C:\\AI4Bharat-TTS\\model\\prompts\\PAN_F_HAPPY_00001.wav --check
  Install a reference for one language (the transcript must be the exact words spoken, in that language's script):
      python indicf5_service\\setup_reference.py --lang te --wav my_telugu.wav --text "..." --consent "Recorded by <name> on <date>; the speaker agrees to its use as a synthetic voice in Annadaatha AI." --check

--check transcribes the recording with faster-whisper (pip install faster-whisper, if it is not already there) and compares it with your transcript. A large
difference means the transcript does not match the audio and the voice will be poor: the file is then NOT installed unless you add --force.
Nothing is invented here: no transcript is written for you, and a consent / licence statement is mandatory. Use only a recording you have the right to use."""
import argparse, shutil, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import server as S  # noqa: E402  (only the light validation helpers are used; the model is not loaded)

WHISPER_LANG = {"hi": "hi", "te": "te", "ta": "ta", "kn": "kn", "ml": "ml"}

def clean(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    return " ".join("".join(c if (unicodedata.category(c)[0] in "LMN" or c.isspace()) else " " for c in s).split())
def cer(ref: str, hyp: str) -> float:
    a, b = clean(ref), clean(hyp); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[len(b)] / max(len(a), 1)
def hear(wav: Path, lang: str | None):
    """(detected language, probability, text) from faster-whisper, or None when it is not installed."""
    try: from faster_whisper import WhisperModel
    except ImportError: print("  faster-whisper is not installed in this environment: the spoken content was NOT checked (pip install faster-whisper)."); return None
    m = WhisperModel("small", device="cpu", compute_type="int8"); segs, info = m.transcribe(str(wav), language=lang, beam_size=5, vad_filter=True)
    return info.language, round(float(info.language_probability), 2), " ".join(s.text.strip() for s in segs).strip()

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--refs", default=str(S.env_path("INDICF5_REF_DIR", r"C:\AI4Bharat-TTS\tts_refs"))); ap.add_argument("--list", action="store_true"); ap.add_argument("--describe")
ap.add_argument("--lang", choices=S.LANGS); ap.add_argument("--wav"); ap.add_argument("--text"); ap.add_argument("--text-file"); ap.add_argument("--consent")
ap.add_argument("--check", action="store_true"); ap.add_argument("--force", action="store_true"); A = ap.parse_args(); refs = Path(A.refs)

if A.describe:
    w = Path(A.describe); f = S.wav_facts(w); print(f"{w.name}: {f['seconds']} s, {f['sample_rate']} Hz, {f['channels']} channel(s), peak {f['peak']}")
    print(f"  usable length for a reference ({S.REF_MIN_S:g}-{S.REF_MAX_S:g} s): {'yes' if S.REF_MIN_S <= f['seconds'] <= S.REF_MAX_S else 'NO'}")
    if A.check:
        h = hear(w, None)
        if h: print(f"  Whisper hears language '{h[0]}' (probability {h[1]}): {h[2]}\n  This is a machine guess. Have a speaker of that language confirm the words before using them as a transcript.")
    sys.exit(0)
if A.list or not A.lang:
    ok = 0
    for l in S.LANGS:
        r = S.check_reference(refs, l); ok += r["available"]
        print(f"{l} ({S.LANG_NAME[l]}): " + (f"OK  {r['reference']['seconds']} s, {r['reference']['sample_rate']} Hz, {r['reference']['channels']} ch, transcript {r['reference']['transcript_chars']} chars" if r["available"] else "NOT USABLE - " + r["reason"]))
    print(f"\n{ok} of {len(S.LANGS)} languages have a usable reference in {refs}. English is not an IndicF5 language."); sys.exit(0 if ok == len(S.LANGS) else 1)

if not A.wav or not (A.text or A.text_file) or not A.consent: sys.exit("--lang needs --wav, --text (or --text-file) and --consent")
src = Path(A.wav); text = (A.text or Path(A.text_file).read_text(encoding="utf-8-sig")).strip()
if len(A.consent.strip()) < 20: sys.exit("--consent must say who recorded it and that its use for a synthetic voice is permitted")
f = S.wav_facts(src); print(f"{src.name}: {f['seconds']} s, {f['sample_rate']} Hz, {f['channels']} channel(s), peak {f['peak']}")
problems = []
if not (S.REF_MIN_S <= f["seconds"] <= S.REF_MAX_S): problems.append(f"length {f['seconds']} s is outside {S.REF_MIN_S:g}-{S.REF_MAX_S:g} s")
if f["peak"] < 0.02: problems.append("recording is silent")
if S.script_share(text, A.lang) < 0.6: problems.append(f"transcript is not in {S.LANG_NAME[A.lang]} script")
if A.check:
    h = hear(src, None)
    if h:
        print(f"  Whisper hears language '{h[0]}' (probability {h[1]}): {h[2]}")
        if h[0] != WHISPER_LANG[A.lang]: problems.append(f"the recording sounds like '{h[0]}', not {S.LANG_NAME[A.lang]}")
        h2 = hear(src, WHISPER_LANG[A.lang]); c = cer(text, h2[2]) if h2 else None
        if c is not None:
            print(f"  character difference between your transcript and what Whisper hears: {c:.0%}")
            if c > 0.35: problems.append(f"transcript differs from the audio by {c:.0%}: check it word by word")
if problems:
    print("PROBLEMS:\n  - " + "\n  - ".join(problems))
    if not A.force: sys.exit("Not installed. Fix the problems, or add --force if a speaker of the language has confirmed the transcript.")
dst = refs / A.lang; dst.mkdir(parents=True, exist_ok=True)
try:
    import soundfile as sf
    data, rate = sf.read(str(src), dtype="float32", always_2d=True); sf.write(str(dst / "ref.wav"), data.mean(axis=1), rate, subtype="PCM_16")      # mono, 16-bit, original sample rate
except ImportError: shutil.copyfile(src, dst / "ref.wav")
(dst / "ref.txt").write_text(text + "\n", encoding="utf-8"); (dst / "LICENSE.txt").write_text(A.consent.strip() + f"\nSource file: {src.name}\n", encoding="utf-8")
r = S.check_reference(refs, A.lang); print(f"installed in {dst}: " + ("OK" if r["available"] else "NOT USABLE - " + r["reason"]))
print("Restart is not needed: the service re-reads references on every request. Listen to a test sentence before relying on it."); sys.exit(0 if r["available"] else 1)
