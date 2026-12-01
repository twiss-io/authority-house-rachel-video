#!/usr/bin/env bash
# Mux the rendered video with both mixes, make a phone-sized preview, and print the checks to read before delivering.
#
#   finish.sh <workdir> <output prefix>     e.g. finish.sh work ~/Downloads/clip_edit_v1
#
# Writes <prefix>.mp4, <prefix>_no-music.mp4, <prefix>_preview.mp4 (720p, small enough to send to a phone)
set -euo pipefail
WORK=${1:?usage: finish.sh <workdir> <output prefix>}
OUT=${2:?usage: finish.sh <workdir> <output prefix>}
for f in video_only.mp4 mix.wav mix_nomusic.wav; do
  [ -f "$WORK/$f" ] || { echo "missing $WORK/$f: run engine.py audio and engine.py video first"; exit 2; }
done
MUX=(-c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart)
ffmpeg -v error -y -i "$WORK/video_only.mp4" -i "$WORK/mix.wav" "${MUX[@]}" "$OUT.mp4"
ffmpeg -v error -y -i "$WORK/video_only.mp4" -i "$WORK/mix_nomusic.wav" "${MUX[@]}" "${OUT}_no-music.mp4"
ffmpeg -v error -y -i "$OUT.mp4" -vf scale=720:1280 -c:v libx264 -preset medium -crf 24 -maxrate 2400k -bufsize 4800k \
  -c:a aac -b:a 128k -movflags +faststart "${OUT}_preview.mp4"

echo "== files"
ls -la "$OUT.mp4" "${OUT}_no-music.mp4" "${OUT}_preview.mp4"
echo "== format"
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate:format=duration -of default=nw=1 "$OUT.mp4"
echo "== loudness (target about -14 LUFS, peak below -1 dBFS)"
ffmpeg -hide_banner -nostats -i "$OUT.mp4" -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +I:|Peak:" | tail -2
echo "== contact sheet -> $WORK/final_sheet.jpg (look at it)"
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT.mp4")
STEP=$(python3 -c "print(round($DUR / 36, 3))")
ffmpeg -v error -y -i "$OUT.mp4" -vf "fps=1/${STEP},scale=200:-1,tile=12x3" -frames:v 1 -q:v 3 "$WORK/final_sheet.jpg"
MODEL=${WHISPER_MODEL:-$HOME/whisper-models/ggml-large-v3-turbo-q5_0.bin}
if command -v whisper-cli >/dev/null && [ -f "$MODEL" ]; then
  echo "== what a listener hears (transcript of the no-music version: check no word is clipped, doubled or left over)"
  ffmpeg -v error -y -i "${OUT}_no-music.mp4" -vn -ac 1 -ar 16000 "$WORK/final16k.wav"
  GPU_FLAG="-ng"; [ "${WHISPER_GPU:-0}" = "1" ] && GPU_FLAG=""
  whisper-cli $GPU_FLAG -t 8 -m "$MODEL" -f "$WORK/final16k.wav" -l "${3:-en}" -np 2>/dev/null | grep "^\[" | tee "$WORK/final_transcript.txt"
fi
