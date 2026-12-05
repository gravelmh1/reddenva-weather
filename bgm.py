"""아기 동물 영상용 배경음악을 직접 작곡해서 만든다 (저작권 걱정 없음, 매일 날짜로 조금씩 다른 곡).

- 귀엽고 밝은 템포, 시끄럽지 않게(-20 LUFS 근처).
- MIDI를 만들고 FluidSynth + FluidR3_GM 사운드폰트(MIT 라이선스)로 소리를 낸다.
  러너 준비: sudo apt-get install -y fluidsynth fluid-soundfont-gm && pip install mido

  python bgm.py --seed 2026-12-05 --secs 30 --out bgm.wav
  python bgm.py --seed 2026-12-05 --video in.mp4 --out out.mp4    → 영상 길이에 맞춰 음악을 입힘
"""
import argparse, hashlib, os, random, subprocess, tempfile
import mido

SF = next((p for p in ("/usr/share/sounds/sf2/FluidR3_GM.sf2", "/usr/share/sounds/sf2/default-GM.sf2") if os.path.exists(p)), None)
TPB = 480

# 진행(도수, 장조): 밝고 귀여운 것들만
PROGS = [[1, 5, 6, 4], [1, 4, 5, 4], [1, 6, 4, 5], [4, 5, 3, 6], [1, 3, 4, 5]]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
PENTA = [0, 2, 4, 7, 9]
LEADS = [9, 13, 12, 8, 10]       # 글로켄슈필, 실로폰, 마림바, 첼레스타, 뮤직박스
COMPS = [24, 45, 25]             # 나일론 기타, 피치카토 현, 어쿠스틱 기타
KEYS = [60, 62, 65, 67]          # C, D, F, G


def chord(key, deg):
    r = MAJOR[(deg - 1) % 7]
    return [key + r + (MAJOR[(deg - 1 + i) % 7] - r) % 12 for i in (0, 2, 4)]


def compose(seed: str, secs: float):
    rnd = random.Random(int(hashlib.md5(seed.encode()).hexdigest(), 16))
    bpm = rnd.choice([104, 108, 112, 116]); key = rnd.choice(KEYS); prog = rnd.choice(PROGS)
    lead, comp = rnd.choice(LEADS), rnd.choice(COMPS)
    bar = TPB * 4; bars = int(secs * bpm / 240) + 2
    mid = mido.MidiFile(ticks_per_beat=TPB)
    ev = {c: [] for c in (0, 1, 2, 9)}  # 채널별 (tick, msg)

    def note(ch, t, n, d, v):
        ev[ch].append((t, mido.Message("note_on", channel=ch, note=n, velocity=v)))
        ev[ch].append((t + d, mido.Message("note_off", channel=ch, note=n, velocity=0)))

    # 반복되는 2마디 멜로디 모티프 (귀에 남게) → A A' 구조
    rhythms = [[0, 1, 1.5, 2, 3], [0, .5, 1, 2, 2.5, 3], [0, 1, 2, 2.5, 3, 3.5], [0, 1.5, 2, 3]]
    motif = []
    deg_i = rnd.randrange(len(PENTA))
    for b in range(2):
        for beat in rnd.choice(rhythms):
            deg_i = max(0, min(len(PENTA) * 2 - 1, deg_i + rnd.choice([-2, -1, 1, 1, 2, 0])))
            motif.append((b * 4 + beat, deg_i))
    for b in range(bars):
        t0 = b * bar; deg = prog[b % 4]; ch = chord(key, deg)
        intro = b < 1; outro = b >= bars - 1
        # 베이스 (어쿠스틱 베이스): 1·3박 루트, 4박 5도
        root = ch[0] - 24
        for beat, n in ((0, root), (2, root), (3, root + 7)):
            note(1, t0 + beat * TPB, n, TPB - 60, 62)
        # 반주: 기타/피치카토 8분 리듬 (아랫음-화음)
        for i in range(8):
            if i % 2 == 0: note(2, t0 + i * TPB // 2, ch[0] - 12, TPB // 2 - 20, 50)
            else:
                for n in ch: note(2, t0 + i * TPB // 2, n, TPB // 2 - 40, 40)
        # 멜로디: 첫 마디는 쉬고, 4마디마다 모티프 반복(짝수 반복은 살짝 변형)
        if not intro:
            half = (b - 1) % 2
            for beat, di in motif:
                if int(beat // 4) != half: continue
                n = key + 12 + PENTA[di % 5] + 12 * (di // 5)
                if (b // 4) % 2 and rnd.random() < .3: n += rnd.choice([-3, 2])
                note(0, t0 + int((beat % 4) * TPB), n, TPB // 2, 72 if beat % 1 == 0 else 60)
        # 퍼커션(10번 채널=9): 쉐이커 8분, 박수 2·4박(작게), 킥 1박
        if not outro:
            for i in range(8): note(9, t0 + i * TPB // 2, 70, 60, 20 if i % 2 else 28)
            if not intro:
                for beat in (1, 3): note(9, t0 + beat * TPB, 39, 60, 38)
                note(9, t0, 36, 80, 55)
    end = bars * bar
    for c, prog_ in ((0, lead), (1, 32), (2, comp)):
        ev[c].insert(0, (0, mido.Message("program_change", channel=c, program=prog_)))
    ev[2].insert(1, (0, mido.Message("control_change", channel=2, control=91, value=40)))
    ev[0].insert(1, (0, mido.Message("control_change", channel=0, control=91, value=60)))
    for c in list(ev):
        tr = mido.MidiTrack(); mid.tracks.append(tr)
        if c == 0: tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
        last = 0
        for t, m in sorted(ev[c], key=lambda x: (x[0], x[1].type == "note_on")):
            tr.append(m.copy(time=t - last)); last = t
        tr.append(mido.MetaMessage("end_of_track", time=max(0, end - last)))
    return mid, dict(bpm=bpm, key=key, prog=prog, lead=lead, comp=comp)


def render(seed: str, secs: float, out_wav: str):
    mid, info = compose(seed, secs)
    with tempfile.TemporaryDirectory() as d:
        mp, raw = os.path.join(d, "m.mid"), os.path.join(d, "raw.wav")
        mid.save(mp)
        subprocess.run(["fluidsynth", "-ni", "-g", "0.6", "-r", "44100", "-F", raw, SF, mp], check=True, capture_output=True)
        fade = max(0.0, secs - 2.0)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-t", f"{secs:.2f}",
                        "-af", f"afade=t=in:d=0.3,afade=t=out:st={fade:.2f}:d=2,loudnorm=I=-20:TP=-2:LRA=7",
                        "-ar", "44100", out_wav], check=True)
    return info


def mux(video: str, wav: str, out: str):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)


def duration(path: str) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True, check=True).stdout.strip())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True); ap.add_argument("--secs", type=float, default=30)
    ap.add_argument("--video"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.video:
        wav = a.out + ".bgm.wav"; info = render(a.seed, duration(a.video), wav); mux(a.video, wav, a.out); os.remove(wav)
    else:
        info = render(a.seed, a.secs, a.out)
    print("배경음악:", info, "→", a.out)
