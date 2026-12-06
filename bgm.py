"""아기 동물 영상용 배경음악을 직접 작곡해서 만든다 (저작권 걱정 없음, 매일 날짜로 조금씩 다른 곡).

- 귀엽고 밝은 템포, 시끄럽지 않게(-20 LUFS 근처).
- MIDI를 만들고 FluidSynth + FluidR3_GM 사운드폰트(MIT 라이선스)로 소리를 낸다.
  러너 준비: sudo apt-get install -y fluidsynth fluid-soundfont-gm && pip install mido

  python bgm.py --seed 2026-12-05 --secs 30 --out bgm.wav
  python bgm.py --seed 2026-12-05 --video in.mp4 --out out.mp4    → 영상 길이에 맞춰 음악을 입힘
"""
import argparse, hashlib, os, random, re, shutil, subprocess, sys, tempfile

SF = next((p for p in ("/usr/share/sounds/sf2/FluidR3_GM.sf2", "/usr/share/sounds/sf2/default-GM.sf2") if os.path.exists(p)), None)
TPB = 480

# 진행(도수, 장조): 밝고 귀여운 것들만
PROGS = [[1, 5, 6, 4], [1, 4, 5, 4], [1, 6, 4, 5], [4, 5, 3, 6], [1, 3, 4, 5]]
MAJOR = [0, 2, 4, 5, 7, 9, 11]
PENTA = [0, 2, 4, 7, 9]
KEYS = [60, 62, 65, 67]          # C, D, F, G
# 분위기별 설정: 리드 악기, 반주 악기, 빠르기, 타악기 세기(0~1), 최종 음량(LUFS, 낮을수록 작게)
MOODS = {
    "cute":  dict(leads=[9, 13, 12, 8, 10], comps=[24, 45, 25], bpms=[104, 108, 112, 116], perc=1.0, clap=True, lufs=-21),
    "light": dict(leads=[12, 11, 8, 9], comps=[24, 45], bpms=[96, 100, 104], perc=.7, clap=False, lufs=-23),
    "calm":  dict(leads=[4, 11, 12], comps=[89, 24], bpms=[84, 88, 92], perc=.45, clap=False, lufs=-25),
}
KIND_MOOD = {"baby": "cute", "puppy": "cute", "facts": "cute",
             "weather": "light", "trip": "light", "netflix": "light", "books": "light", "news": "light", "dart": "light",
             "morning": "calm", "close": "calm", "wrap": "calm", "ahead": "calm", "deriv": "calm"}


def chord(key, deg):
    r = MAJOR[(deg - 1) % 7]
    return [key + r + (MAJOR[(deg - 1 + i) % 7] - r) % 12 for i in (0, 2, 4)]


def compose(seed: str, secs: float, mood: str = "cute"):
    M = MOODS[mood]
    rnd = random.Random(int(hashlib.md5(seed.encode()).hexdigest(), 16))
    bpm = rnd.choice(M["bpms"]); key = rnd.choice(KEYS); prog = rnd.choice(PROGS)
    lead, comp = rnd.choice(M["leads"]), rnd.choice(M["comps"])
    bar = TPB * 4; bars = int(secs * bpm / 240) + 2
    import mido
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
        if comp >= 88:  # 패드: 마디 전체를 길게 깔기
            for n in ch: note(2, t0, n, bar - 30, 38)
        else:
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
            pv = M["perc"]
            for i in range(8): note(9, t0 + i * TPB // 2, 70, 60, int((20 if i % 2 else 28) * pv))
            if not intro:
                if M["clap"]:
                    for beat in (1, 3): note(9, t0 + beat * TPB, 39, 60, 38)
                note(9, t0, 36, 80, int(55 * pv))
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


def ensure():
    """러너에 fluidsynth·사운드폰트·mido가 없으면 설치 (GitHub 러너는 sudo 가능)."""
    global SF
    try: import mido  # noqa
    except ImportError: subprocess.run([sys.executable, "-m", "pip", "install", "-q", "mido"], check=True)
    if not shutil.which("fluidsynth") or not SF:
        subprocess.run("sudo apt-get install -y -q fluidsynth fluid-soundfont-gm >/dev/null 2>&1 || "
                       "(sudo apt-get update -q >/dev/null && sudo apt-get install -y -q fluidsynth fluid-soundfont-gm >/dev/null)",
                       shell=True, check=True, timeout=300)
        SF = next((p for p in ("/usr/share/sounds/sf2/FluidR3_GM.sf2", "/usr/share/sounds/sf2/default-GM.sf2") if os.path.exists(p)), None)


def ffmpeg():
    return shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()


def render(seed: str, secs: float, out_wav: str, mood: str = "cute"):
    mid, info = compose(seed, secs, mood); lufs = MOODS[mood]["lufs"]
    with tempfile.TemporaryDirectory() as d:
        mp, raw = os.path.join(d, "m.mid"), os.path.join(d, "raw.wav")
        mid.save(mp)
        subprocess.run(["fluidsynth", "-ni", "-g", "0.6", "-r", "44100", "-F", raw, SF, mp], check=True, capture_output=True)
        fade = max(0.0, secs - 2.0)
        subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", raw, "-t", f"{secs:.2f}",
                        "-af", f"afade=t=in:d=0.3,afade=t=out:st={fade:.2f}:d=2,loudnorm=I={lufs}:TP=-3:LRA=7",
                        "-ar", "44100", out_wav], check=True)
    return info


def mux(video: str, wav: str, out: str):
    subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)


def duration(path: str) -> float:
    err = subprocess.run([ffmpeg(), "-i", path], capture_output=True, text=True).stderr
    h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int(h) * 3600 + int(m) * 60 + float(sec)


# ---- 목소리 + 음악 섞기 (형 12/6: 음악이 커서 말이 잘 안 들림 → 목소리가 확실히 위)
VOICE_LUFS = -16      # 목소리 하나하나를 이 크기로 맞춤 (TTS마다 크기가 달라서)
MUSIC_BED = -29       # 말 없는 구간의 음악 크기 = 목소리보다 13dB 작게
# 말하는 동안에는 음악을 추가로 ~8dB 더 눌러서(사이드체인 덕킹) 목소리보다 약 20dB 아래로


def loudness(path: str) -> float:
    err = subprocess.run([ffmpeg(), "-hide_banner", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(m[-1]) if m else VOICE_LUFS


def voice_gain(path: str) -> float:
    """목소리 파일을 VOICE_LUFS로 맞추는 데 필요한 dB (너무 짧거나 조용하면 0)."""
    try:
        L = loudness(path)
        return 0.0 if L < -60 else max(-12.0, min(12.0, VOICE_LUFS - L))
    except Exception:
        return 0.0


def music_gain(mood: str) -> float:
    return MUSIC_BED - MOODS[mood]["lufs"]


def duck_mix(voice_labels, music_label, total: float, out_label="aout"):
    """목소리 묶음과 음악을 섞는 필터 문자열들. 음악은 말할 때 자동으로 더 작아짐."""
    f, n = [], len(voice_labels)
    if not n:
        return [f"{music_label}atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5:LRA=11[{out_label}]"]
    vbus = "".join(voice_labels) + (f"amix=inputs={n}:normalize=0:duration=longest," if n > 1 else "") + f"atrim=0:{total:.3f}"
    if music_label is None:
        f.append(f"{vbus},loudnorm=I=-14:TP=-1.5:LRA=11[{out_label}]")
        return f
    f.append(f"{vbus},asplit=2[vox][vkey]")
    f.append(f"{music_label}atrim=0:{total:.3f}[mbed]")
    f.append(f"[mbed][vkey]sidechaincompress=threshold=0.02:ratio=6:attack=30:release=450:knee=4[mduck]")
    f.append(f"[vox][mduck]amix=inputs=2:normalize=0:duration=longest,loudnorm=I=-14:TP=-1.5:LRA=11[{out_label}]")
    return f


def add(video: str, kind: str, seed: str) -> bool:
    """영상에 배경음악을 입힌다(제자리 교체). 실패하면 원래 무음 영상 그대로 두고 False."""
    try:
        ensure()
        mood = KIND_MOOD.get(kind, "light")
        wav, tmp = video + ".bgm.wav", video + ".bgm.mp4"
        info = render(f"{seed}-{kind}", duration(video), wav, mood)
        mux(video, wav, tmp); os.replace(tmp, video); os.remove(wav)
        print(f"배경음악 입힘 ({mood}):", info); return True
    except Exception as e:
        print("::warning::배경음악 실패 → 무음 영상 그대로:", e); return False


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True); ap.add_argument("--secs", type=float, default=30)
    ap.add_argument("--video"); ap.add_argument("--out", required=True); ap.add_argument("--mood", default="cute")
    a = ap.parse_args()
    if a.video:
        wav = a.out + ".bgm.wav"; info = render(a.seed, duration(a.video), wav, a.mood); mux(a.video, wav, a.out); os.remove(wav)
    else:
        info = render(a.seed, a.secs, a.out, a.mood)
    print("배경음악:", info, "→", a.out)
