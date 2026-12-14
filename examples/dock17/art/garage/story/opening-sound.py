"""Original synthesized cue for the opening edit: drone, signal lamp and launch."""
from array import array
from math import exp, pi, sin
import sys
import wave

rate = 32000
seconds = 11.88
buffer = array("h")
for sample in range(round(rate * seconds)):
    t = sample / rate
    fade = max(0, min(t / .6, 1, (seconds - t) / .28))
    motor = sin(2 * pi * (47 * t + .18 * t ** 2))
    horizon = .05 * motor + .024 * sin(2 * pi * 59 * t + .5 * sin(t * 1.7))
    signal = 0
    for beat in (1.1, 1.49, 4.8, 5.16, 7.6):
        elapsed = t - beat
        if 0 <= elapsed < .5:
            signal += .06 * min(1, elapsed /.012) * exp(-elapsed * 16) * sin(2 * pi * elapsed * 574)
    drive = max(0, t - 8.08)
    launch = (1 - exp(-drive * 1.3)) * .11 * sin(2 * pi * (41 * drive + 8 * drive ** 2))
    shimmer = drive / 5 * .026 * sin(2 * pi * (160 * drive + 31 * drive ** 2))
    buffer.append(round((horizon + signal + launch + shimmer) * fade * 32767))
with wave.open(sys.argv[1], "wb") as score:
    score.setparams((1, 2, rate, 0, "NONE", "not compressed"))
    score.writeframes(buffer.tobytes())
