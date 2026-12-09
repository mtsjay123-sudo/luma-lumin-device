#!/bin/bash
# A film's sound put in a room, and its picture given one look (the owner, Dec 8: "add more air like it's in a room
# and slight noise to it, maybe add music as well, then add a grain and slight blur ... make the lighting match ...
# turn their voices down slightly").
#
#   room.sh NAME SEED NOTES GAMMA COLOUR BLUR OUT
#
# NAME.mp4 is the film. SEED makes the room tone and the music differ between films. NOTES is how loud the single
# soft notes are over the pad (0 for a film that already has music in it). GAMMA is an ffmpeg expression in t that
# evens the shots out ("if(lt(t,24),1.0,0.9)"). COLOUR is the film's own correction (colorbalance, saturation).
# BLUR is the sigma of the slight blur. Needs ffmpeg, sox and python3 with numpy.
#
# The sound, measured and set layer by layer, never by ear (nobody at the keyboard could listen):
#   the film's own track: rumble out below 70 Hz, 2.5 dB off the hard edge at 3.2 kHz and off the sizzle above
#     7.5 kHz, peaks eased, 3.5 dB lower;
#   the room: its reflections only (a small room, a short tail), 12 dB under the track;
#   room tone: brown noise, 90 Hz to 3.2 kHz, drifting a little, at -55 dB; air above 5 kHz at -66 dB;
#   music: a slow pad in F (the key both films' sound already sits in), 13 dB under the track and ducked when
#     someone speaks;
#   the whole thing 2 dB quieter than the film was, limited at -1.5 dB.
set -e
f=$1; seed=$2; notes=$3; gamma=$4; colour=$5; blur=$6; out=$7
here=$(dirname "$0")
ffmpeg -v error -y -i $f.mp4 -vn -ac 2 -ar 48000 $f.src.wav
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $f.src.wav)
python3 "$here/room_bed.py" $f $seed $dur $notes
mean() { ffmpeg -hide_banner -i $1 -af volumedetect -f null - 2>&1 | grep mean_volume | sed 's/.*mean_volume: //; s/ dB//'; }
to() { python3 -c "print(round($2-($(mean $1)),2))"; }
lufs() { ffmpeg -hide_banner -i $1 -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}'; }
ffmpeg -v error -y -i $f.src.wav -af "highpass=f=70,equalizer=f=3200:t=q:w=1.2:g=-2.5,highshelf=f=7500:g=-2.5,acompressor=threshold=-22dB:ratio=2.2:attack=15:release=180:makeup=1,volume=-3.5dB" $f.dry.wav
sox $f.dry.wav $f.wet0.wav reverb -w 34 60 45 100 12 0
ffmpeg -v error -y -i $f.wet0.wav -af "lowpass=f=7000,highpass=f=120" $f.wet.wav
ffmpeg -v error -y -i $f.tone.wav -af "highpass=f=90,lowpass=f=3200" $f.tonef.wav
ffmpeg -v error -y -i $f.air.wav -af "highpass=f=5000" $f.airf.wav
sox $f.music.wav $f.musicwet.wav lowpass 2200 reverb 80 50 100 100 20 0
D=$(mean $f.dry.wav)
GW=$(to $f.wet.wav $(python3 -c "print($D-12)")); GT=$(to $f.tonef.wav -55); GA=$(to $f.airf.wav -66); GM=$(to $f.musicwet.wav $(python3 -c "print($D-13)"))
ffmpeg -v error -y -i $f.dry.wav -i $f.wet.wav -i $f.tonef.wav -i $f.airf.wav -i $f.musicwet.wav -filter_complex "
[0:a]asplit=2[dry][key];
[1:a]volume=${GW}dB[wet];[2:a]volume=${GT}dB[tone];[3:a]volume=${GA}dB[air];[4:a]volume=${GM}dB[mus];
[mus][key]sidechaincompress=threshold=0.03:ratio=3:attack=120:release=900[musd];
[dry][wet][tone][air][musd]amix=inputs=5:normalize=0:duration=first[m]" -map "[m]" $f.premix.wav
I=$(lufs $f.premix.wav); O=$(lufs $f.src.wav)
T=$(python3 -c "print(min(-17.0, $O-2.0))"); G=$(python3 -c "print(round($T-($I),2))")
ffmpeg -v error -y -i $f.premix.wav -af "volume=${G}dB,alimiter=limit=0.84:attack=5:release=80:level=disabled" $f.mix.wav
echo "$f: the film was $O LUFS, it is $(lufs $f.mix.wav) LUFS now"
# The picture: 1080 by 1920, each shot's brightness moved a third of the way to the film's middle, a soft bloom, the
# film's own colour correction, blacks lifted and highlights rolled off, a slight blur, grain, a light vignette.
LOOK="curves=master='0/0.035 0.25/0.24 0.5/0.5 0.75/0.76 1/0.965'"
ffmpeg -v error -y -i $f.mp4 -i $f.mix.wav -filter_complex "[0:v]scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv444p,eq=gamma='$gamma':eval=frame,split[a][b];[b]gblur=sigma=16[bl];[a][bl]blend=all_mode=screen:all_opacity=0.09,$colour,$LOOK,gblur=sigma=$blur,noise=c0s=11:c0f=t+u:c1s=3:c1f=t+u:c2s=3:c2f=t+u,gblur=sigma=0.35,vignette=angle=PI/6.5,format=yuv420p[v]" \
  -map "[v]" -map 1:a -c:v libx264 -preset medium -crf 20 -tune film -maxrate 9M -bufsize 18M -r 24 -c:a aac -b:a 192k -shortest -movflags +faststart "$out"
# As run on Dec 8:
#   room.sh home_720 11 0.0 "if(lt(t,17.83),1.066,if(lt(t,29.62),0.96,if(lt(t,39.83),1.041,0.938)))" "colorbalance=rh=0.04:bh=-0.04,eq=saturation=0.97" 0.6 luma-coming-home-room.mp4
#   room.sh practise_480 23 0.33 "if(lt(t,24.0),1.0,if(lt(t,37.92),0.90,1.137))" "colorbalance=rm=-0.03:bm=0.04:rh=-0.02:bh=0.03,eq=saturation=0.92" 0.5 luma-practising-room.mp4
