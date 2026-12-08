#!/usr/bin/env bash
# Make a small film bigger: bash upscale.sh in.mp4 out.mp4 [height]
#
# A film made at the cheapest size (480p) is scaled up to 1080 wide by 1920
# tall (or the height given), sound kept as it is. Plain Lanczos, nothing
# sharpened afterwards: measured on Dec 8 on six seconds of a real film shrunk
# to 480p and scaled back to 720p, Lanczos was closest to the original (SSIM
# 0.9948, 44.0 dB) and every sharpening step after it was further away
# (0.9915 to 0.9937). Scaling up adds no detail that wasn't filmed.
set -euo pipefail
in="$1"; out="$2"; h="${3:-1920}"
ffmpeg -v error -y -i "$in" \
  -vf "scale=-2:${h}:flags=lanczos+accurate_rnd+full_chroma_int" \
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p \
  -c:a copy -movflags +faststart "$out"
ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$out"
