#!/usr/bin/env python3
"""Original deterministic PCM music/effects scaffold, not speech synthesis."""
import argparse
import json
import math
from pathlib import Path
import wave


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--duration', type=float, required=True)
    p.add_argument('--bpm', type=float, default=108)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--events', type=Path)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if not math.isfinite(a.duration) or not 0.05 <= a.duration <= 600: p.error('duration must be 0.05–600 seconds')
    if not math.isfinite(a.bpm) or not 30 <= a.bpm <= 240: p.error('bpm must be 30–240')
    import numpy as np
    sr = 48000; n = round(a.duration*sr)
    events = json.loads(a.events.read_text()) if a.events else []
    if not isinstance(events, list): p.error('events must be an array')
    for e in events:
        if not isinstance(e, dict) or e.get('kind') not in ('whoosh','impact','chime'): p.error('Invalid effect')
        if type(e.get('time')) not in (int,float) or not math.isfinite(e['time']) or not 0 <= e['time'] < a.duration:
            p.error('Event time outside duration')
        g = e.get('gain', 0.25)
        if type(g) not in (int,float) or not math.isfinite(g) or not 0 <= g <= 1: p.error('gain must be [0,1]')
    a.out.mkdir(parents=True, exist_ok=True)
    if any((a.out / f).exists() for f in ('music.wav','sfx.wav','mix.wav','audio.json')):
        p.error('Audio output exists; choose a fresh directory')
    music = np.zeros(n, dtype=np.float64); sfx = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(a.seed)

    def add(track, time, signal):
        start = round(time*sr); stop = min(n,start+len(signal))
        if stop > start: track[start:stop] += signal[:stop-start]

    def declick(signal, milliseconds=5):
        k = min(len(signal)//2, round(sr*milliseconds/1000))
        if k: signal[:k] *= np.linspace(0,1,k); signal[-k:] *= np.linspace(1,0,k)
        return signal

    beat = 60/a.bpm
    notes = [130.8128,164.8138,195.9977,246.9417,195.9977,164.8138,146.8324,195.9977]
    for i in range(math.ceil(a.duration/beat)):
        t = np.arange(round(beat*0.85*sr))/sr
        freq = notes[i % len(notes)]
        note = (np.sin(2*np.pi*freq*t)+0.15*np.sin(4*np.pi*freq*t))*np.exp(-5*t)*0.09
        add(music, i*beat, declick(note))
        t = np.arange(round(0.22*sr))/sr
        # Integrated pitch sweep; fixed arrays guarantee reproducible rendering.
        phase = 2*np.pi*(45*t+35*0.045*(1-np.exp(-t/0.045)))
        add(music, i*beat, declick(np.sin(phase)*np.exp(-22*t)*0.12))
    for e in events:
        kind = e['kind']; gain = e.get('gain',0.25)
        length = {'whoosh':0.5,'impact':0.65,'chime':0.7}[kind]
        t = np.arange(round(length*sr))/sr
        if kind == 'whoosh':
            noise = rng.normal(0,1,len(t)); smooth = np.convolve(noise,np.ones(7)/7,mode='same')
            signal = smooth*np.sin(np.pi*t/length)**2*gain
        elif kind == 'impact':
            noise = rng.normal(0,1,len(t))
            signal = (np.sin(2*np.pi*(48*t+12*0.1*(1-np.exp(-t/0.1))))*np.exp(-8*t)
                      +noise*0.08*np.exp(-45*t))*gain
        else:
            signal = (np.sin(2*np.pi*784*t)+0.3*np.sin(2*np.pi*1176*t))*np.exp(-6*t)*gain*0.6
        add(sfx,e['time'],declick(signal))
    mix = music+sfx
    peak = max(float(np.max(np.abs(mix))),float(np.max(np.abs(music))),float(np.max(np.abs(sfx))),1e-12)
    scale = min(1.0,0.8/peak)
    fade = min(n//2,round(sr*0.08)); envelope = np.ones(n)
    if fade: envelope[:fade]=np.linspace(0,1,fade); envelope[-fade:]=np.linspace(1,0,fade)
    metadata = {'sample_rate':sr,'channels':2,'samples':n,'duration':n/sr,'seed':a.seed,'bpm':a.bpm,
                'events':events,'integrated_lufs':'not_measured','true_peak':'not_measured','stems':{}}
    for name, track in [('music',music),('sfx',sfx),('mix',mix)]:
        signal = track*scale*envelope
        pcm = np.repeat(np.round(signal*32767).astype('<i2')[:,None],2,axis=1)
        with wave.open(str(a.out / f'{name}.wav'),'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
        measured = float(np.max(np.abs(signal)))
        metadata['stems'][name]={'sample_peak_dbfs':20*math.log10(measured) if measured else None}
    (a.out / 'audio.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(json.dumps({'directory':str(a.out.resolve()),'duration':n/sr,'samples':n}))


if __name__ == '__main__':
    main()
