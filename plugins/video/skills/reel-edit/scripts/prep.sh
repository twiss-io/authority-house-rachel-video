#!/usr/bin/env bash
# Prepare a raw talking-head video for editing: probe, transcribe with word-level times, contact sheet, helpers.
#
#   prep.sh <video> <workdir> [language=en] ["prompt: names, brand words, slang the speaker uses"]
#
# Writes into <workdir>: transcript.txt (read this), words_dtw.json, rms_db.npy, audio16k.wav, sheet.jpg, face, ocr
set -euo pipefail
VIDEO=${1:?usage: prep.sh <video> <workdir> [language] [prompt]}
WORK=${2:?usage: prep.sh <video> <workdir> [language] [prompt]}
LANG_CODE=${3:-en}
PROMPT=${4:-}
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL=${WHISPER_MODEL:-$HOME/whisper-models/ggml-large-v3-turbo-q5_0.bin}
DTW=${WHISPER_DTW:-large.v3.turbo}

for tool in ffmpeg ffprobe whisper-cli python3; do
  command -v "$tool" >/dev/null || { echo "missing: $tool  (brew install ffmpeg whisper-cpp)"; exit 2; }
done
python3 -c "import numpy, PIL" 2>/dev/null || { echo "missing Python packages: pip3 install numpy pillow"; exit 2; }
if [ ! -f "$MODEL" ]; then
  echo "Whisper model not found at $MODEL"
  echo "It is a 574 MB download. Ask the user before fetching it:"
  echo "  mkdir -p ~/whisper-models && curl -L --fail -o ~/whisper-models/ggml-large-v3-turbo-q5_0.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
  echo "Or point WHISPER_MODEL (and WHISPER_DTW) at a model you already have."
  exit 2
fi
mkdir -p "$WORK"

echo "== source"
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt,color_transfer:format=duration -of default=nw=1 "$VIDEO"

echo "== audio"
ffmpeg -v error -y -i "$VIDEO" -vn -ac 1 -ar 16000 "$WORK/audio16k.wav"

echo "== transcribe (CPU; a 3 minute clip takes a few minutes)"
# -ng: CPU only (Metal crashes inside sandboxes). -nfa + --dtw: real per-word times; without them cuts land mid-word.
GPU_FLAG="-ng"; [ "${WHISPER_GPU:-0}" = "1" ] && GPU_FLAG=""
THREADS=$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || echo 8)
ARGS=($GPU_FLAG -nfa -t "$THREADS" -bs 2 -bo 2 -m "$MODEL" -f "$WORK/audio16k.wav" -l "$LANG_CODE" -ojf -of "$WORK/whisper" --dtw "$DTW" -ml 60)
[ -n "$PROMPT" ] && ARGS+=(--prompt "$PROMPT")
whisper-cli "${ARGS[@]}" > "$WORK/whisper.log" 2>&1 || { tail -20 "$WORK/whisper.log"; exit 1; }
python3 "$HERE/words.py" "$WORK"

echo "== contact sheet (one frame every 3 s, left to right, 12 per row) -> $WORK/sheet.jpg"
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VIDEO")
ROWS=$(python3 -c "import math; print(max(1, math.ceil(math.ceil($DUR / 3) / 12)))")
ffmpeg -v error -y -i "$VIDEO" -vf "fps=1/3,scale=180:-1,tile=12x${ROWS}" -frames:v 1 -q:v 3 "$WORK/sheet.jpg"

echo "== Vision helpers (face framing, OCR of labels)"
if command -v swiftc >/dev/null; then
  for h in face ocr; do
    [ -x "$WORK/$h" ] || swiftc -O "$HERE/$h.swift" -o "$WORK/$h" 2>/dev/null || echo "could not build $h"
  done
else
  echo "no swiftc: punch-ins will be centred, and OCR is unavailable"
fi
echo "done. Read $WORK/transcript.txt and look at $WORK/sheet.jpg"
