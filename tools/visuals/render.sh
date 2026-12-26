#!/usr/bin/env bash
# Rebuilds docs/media. Usage: tools/visuals/render.sh diagrams|film
#   diagrams  the diagrams only, under a minute
#   film      also the 3D pictures, the film and the README loop (about an hour on four cores)
# Needs Node with Playwright, ffmpeg and the Inter and JetBrains Mono fonts.
# The film also needs: pip install bpy opencv-python-headless scipy OpenEXR
set -euo pipefail
cd "$(dirname "$0")"
MEDIA=../../docs/media
mkdir -p out/3d out/stills "$MEDIA/store"

python trace.py ../.. > /dev/null          # what the real driver does on the simulated sensor

for page in timing:address-change-timing:1600x1180 architecture:architecture:1600x900 \
            calibration:calibration:1600x900 frame:data-frame:1600x900 wiring:wiring:1600x900; do
  IFS=: read -r html name size <<< "$page"
  node still.cjs "html/$html.html" "$MEDIA/$name" "$size" light,dark
done
node still.cjs html/drawing.html "$MEDIA/technical-drawing" 1600x1131 blueprint
[ "${1:-diagrams}" = film ] || exit 0

python 3d/stills.py dark out/3d/hero-dark.png 3200 1600 64
python 3d/stills.py light out/3d/hero-light.png 3200 1600 64
python 3d/stills.py array out/3d/array.png 2560 1440 40
for kind in size press array; do python 3d/portrait.py $kind out/3d/portrait-$kind.png 1290 2796 28; done
python array_labels.py
python 3d/film.py press out/3d/press 0 31 1920 1080 16
python 3d/film.py intro out/3d/intro 0 253 1920 1080 10 4      # every fourth frame
python 3d/between.py out/3d/intro "$(seq -s, 0 4 252)" 0 1     # the frames between them

node still.cjs html/hero.html out/stills/hero 1600x800 light,dark
for theme in light dark; do ffmpeg -v error -y -i out/stills/hero-$theme.png -q:v 2 "$MEDIA/hero-$theme.jpg"; done
node store.cjs out/stills
for i in 1 2 3 4; do ffmpeg -v error -y -i out/stills/$i.png -q:v 2 -pix_fmt yuvj444p "$MEDIA/store/$i.jpg"; done

node shoot.cjs out/frames all
ffmpeg -v error -y -framerate 60 -i out/frames/f%05d.jpg -vf "noise=alls=3:allf=t,format=yuv420p" \
  -c:v libx264 -crf 18 -maxrate 12M -bufsize 24M -movflags +faststart "$MEDIA/film.mp4"
ffmpeg -v error -y -framerate 60 -start_number 255 -i out/frames/f%05d.jpg -frames:v 212 \
  -vf scale=1280:-1:flags=lanczos -c:v libwebp_anim -quality 72 -loop 0 "$MEDIA/press.webp"
