"""Generate bundled alert WAVs, 3 focus audio loop WAVs, and app icons (.png / .ico)."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOUNDS_DIR = PROJECT_ROOT / "assets" / "sounds"
ICONS_DIR = PROJECT_ROOT / "assets" / "icons"

SAMPLE_RATE = 44100


def _write_mono_wav(path: Path, samples: list[float]) -> None:
    """Write normalized mono float samples [-1.0, 1.0] to a 16-bit PCM WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for sample in samples:
            clamped = max(-1.0, min(1.0, sample))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    """Write normalized stereo float32/64 arrays [-1.0, 1.0] to a 16-bit PCM stereo WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.column_stack((np.clip(left, -1.0, 1.0), np.clip(right, -1.0, 1.0)))
    pcm = (stereo * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _tone_segment(
    freq: float,
    duration_s: float,
    amplitude: float = 0.55,
    fade_s: float = 0.015,
    harmonic: float = 0.0,
) -> list[float]:
    """Generate a smooth sine tone with fade-in/fade-out envelope."""
    total_samples = int(SAMPLE_RATE * duration_s)
    fade_samples = max(1, int(SAMPLE_RATE * fade_s))
    out: list[float] = []
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        env = 1.0
        if i < fade_samples:
            env = i / fade_samples
        elif i > total_samples - fade_samples:
            env = (total_samples - i) / fade_samples
        val = math.sin(2.0 * math.pi * freq * t)
        if harmonic > 0.0:
            val = (val + 0.35 * math.sin(2.0 * math.pi * harmonic * t)) / 1.35
        out.append(val * amplitude * env)
    return out


def _silence(duration_s: float) -> list[float]:
    return [0.0] * int(SAMPLE_RATE * duration_s)


def _generate_alert_sounds() -> None:
    """Create 3 distinct alert WAV files."""
    drowsy = (
        _tone_segment(880.0, 0.22, amplitude=0.65, harmonic=1760.0)
        + _silence(0.06)
        + _tone_segment(1100.0, 0.22, amplitude=0.70, harmonic=2200.0)
        + _silence(0.10)
        + _tone_segment(880.0, 0.22, amplitude=0.65, harmonic=1760.0)
        + _silence(0.06)
        + _tone_segment(1100.0, 0.28, amplitude=0.72, harmonic=2200.0)
    )
    _write_mono_wav(SOUNDS_DIR / "alert_drowsy.wav", drowsy)

    phone = (
        _tone_segment(660.0, 0.14, amplitude=0.58)
        + _tone_segment(990.0, 0.18, amplitude=0.62)
        + _silence(0.12)
        + _tone_segment(660.0, 0.14, amplitude=0.58)
        + _tone_segment(990.0, 0.22, amplitude=0.64)
    )
    _write_mono_wav(SOUNDS_DIR / "alert_phone.wav", phone)

    focus = (
        _tone_segment(523.25, 0.22, amplitude=0.45, harmonic=1046.5)
        + _silence(0.08)
        + _tone_segment(659.25, 0.32, amplitude=0.48, harmonic=1318.5)
    )
    _write_mono_wav(SOUNDS_DIR / "alert_focus.wav", focus)


def _crossfade_loop(signal: np.ndarray, fade_samples: int) -> np.ndarray:
    """Crossfade tail into head so looping has zero click."""
    fade = min(fade_samples, len(signal) // 4)
    out = signal.copy()
    w = np.linspace(0.0, 1.0, fade, endpoint=False)
    head = out[:fade]
    tail = out[-fade:]
    out[:fade] = (1.0 - w) * tail + w * head
    return out[:-fade]


def _generate_music_loops() -> None:
    """Create 3 seamless stereo background loops: Lo-fi, Brown Noise, Binaural (14 Hz)."""
    # 1. Lo-fi: 4-bar warm electric piano chord loop (Dm9 -> G13 -> Cmaj9 -> A7sus4) at 75 BPM
    bar_s = 3.2
    chord_freqs = [
        (146.83, 220.00, 261.63, 329.63),  # Dm9
        (196.00, 246.94, 293.66, 349.23),  # G7
        (130.81, 196.00, 246.94, 293.66),  # Cmaj9
        (110.00, 164.81, 220.00, 277.18),  # A7
    ]
    bar_samples = int(SAMPLE_RATE * bar_s)
    t_bar = np.linspace(0.0, bar_s, bar_samples, endpoint=False)
    attack = np.minimum(1.0, t_bar / 0.08)
    decay = np.exp(-t_bar * 0.55)
    env = attack * (0.35 + 0.65 * decay)

    # Soft lo-fi beat pulse (4 quarter notes per bar)
    beat_phase = (t_bar % 0.8)
    kick_env = np.exp(-beat_phase * 28.0)
    kick = 0.14 * np.sin(2.0 * np.pi * (55.0 + 45.0 * np.exp(-beat_phase * 35.0)) * beat_phase) * kick_env

    left_bars = []
    right_bars = []
    for freqs in chord_freqs:
        pad_l = np.zeros(bar_samples, dtype=np.float64)
        pad_r = np.zeros(bar_samples, dtype=np.float64)
        for idx, f in enumerate(freqs):
            detune = 0.6 if idx % 2 == 0 else -0.6
            pad_l += 0.22 * np.sin(2.0 * np.pi * (f + detune) * t_bar)
            pad_l += 0.05 * np.sin(2.0 * np.pi * (f * 2.0) * t_bar)
            pad_r += 0.22 * np.sin(2.0 * np.pi * (f - detune) * t_bar)
            pad_r += 0.05 * np.sin(2.0 * np.pi * (f * 2.0) * t_bar)
        left_bars.append(pad_l * env * 0.45 + kick)
        right_bars.append(pad_r * env * 0.45 + kick)

    rng = np.random.default_rng(42)
    lofi_l = np.concatenate(left_bars)
    lofi_r = np.concatenate(right_bars)
    # Add subtle warm tape hiss
    hiss = rng.normal(0.0, 0.004, size=len(lofi_l))
    lofi_l = _crossfade_loop(lofi_l + hiss, int(SAMPLE_RATE * 0.15))
    lofi_r = _crossfade_loop(lofi_r + hiss, int(SAMPLE_RATE * 0.15))
    _write_stereo_wav(SOUNDS_DIR / "music_lofi.wav", lofi_l, lofi_r)

    # 2. Brown Noise: smooth 1/f^2 Brownian stereo noise (~10s seamless loop)
    duration_s = 10.5
    n_samples = int(SAMPLE_RATE * duration_s)

    def _brown_channel(seed: int) -> np.ndarray:
        ch_rng = np.random.default_rng(seed)
        white = ch_rng.normal(0.0, 1.0, size=n_samples)
        brown = np.zeros(n_samples, dtype=np.float64)
        acc = 0.0
        leak = 0.9965
        for i in range(n_samples):
            acc = acc * leak + white[i] * 0.03
            brown[i] = acc
        brown -= np.mean(brown)
        peak = np.max(np.abs(brown)) or 1.0
        return (brown / peak) * 0.42

    brown_l = _crossfade_loop(_brown_channel(101), int(SAMPLE_RATE * 0.5))
    brown_r = _crossfade_loop(_brown_channel(202), int(SAMPLE_RATE * 0.5))
    _write_stereo_wav(SOUNDS_DIR / "music_brown_noise.wav", brown_l, brown_r)

    # 3. Binaural Beats (14 Hz Beta/SMR focus frequency: 200 Hz Left, 214 Hz Right, 10s exact loop)
    binaural_s = 10.0
    t_bin = np.linspace(0.0, binaural_s, int(SAMPLE_RATE * binaural_s), endpoint=False)
    pad = 0.14 * np.sin(2.0 * np.pi * 100.0 * t_bin)
    bin_l = 0.34 * np.sin(2.0 * np.pi * 200.0 * t_bin) + pad
    bin_r = 0.34 * np.sin(2.0 * np.pi * 214.0 * t_bin) + pad
    _write_stereo_wav(SOUNDS_DIR / "music_binaural.wav", bin_l, bin_r)


def generate_sounds() -> None:
    """Create all alert and background focus music WAV files."""
    _generate_alert_sounds()
    _generate_music_loops()


def _extract_transparent_squircle(src_path: Path, dest_master: Path) -> Image.Image:
    """Remove outer white background via border flood-fill with soft anti-aliased edge."""
    from collections import deque

    img = Image.open(src_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)
    h, w = arr.shape[:2]

    rgb = arr[:, :, :3].astype(np.int16)
    is_bg_candidate = (rgb[:, :, 0] > 235) & (rgb[:, :, 1] > 235) & (rgb[:, :, 2] > 235)

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_bg_candidate[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if is_bg_candidate[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_candidate[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0, 255).astype(np.uint8)
    # Soft 1-pixel anti-alias fringe where foreground touches background
    border_fg = (~visited) & (
        np.roll(visited, 1, axis=0)
        | np.roll(visited, -1, axis=0)
        | np.roll(visited, 1, axis=1)
        | np.roll(visited, -1, axis=1)
    )
    lum = rgb.mean(axis=2)
    alpha[border_fg & (lum > 180)] = 96

    arr[:, :, 3] = alpha
    fg_ys, fg_xs = np.where(alpha > 0)
    if fg_ys.size > 0 and fg_xs.size > 0:
        y0, y1 = int(fg_ys.min()), int(fg_ys.max()) + 1
        x0, x1 = int(fg_xs.min()), int(fg_xs.max()) + 1
        arr = arr[y0:y1, x0:x1]

    cropped = Image.fromarray(arr, mode="RGBA")
    side = max(cropped.size)
    pad = max(4, int(side * 0.04))
    canvas_size = side + 2 * pad
    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    offset_x = (canvas_size - cropped.width) // 2
    offset_y = (canvas_size - cropped.height) // 2
    canvas.paste(cropped, (offset_x, offset_y), cropped)

    master = canvas.resize((512, 512), Image.Resampling.LANCZOS)
    dest_master.parent.mkdir(parents=True, exist_ok=True)
    master.save(dest_master, format="PNG")
    return master


def generate_icons(source_image: Path | None = None) -> None:
    """Create 256x256 PNG and multi-size ICO app icons from brand_source.png if present."""
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    master_path = ICONS_DIR / "brand_source.png"
    png_path = ICONS_DIR / "app_icon.png"
    ico_path = ICONS_DIR / "app_icon.ico"

    if source_image is not None and source_image.is_file():
        master = _extract_transparent_squircle(source_image, master_path)
    elif master_path.is_file():
        master = Image.open(master_path).convert("RGBA")
    else:
        size = 256
        master = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(master)
        margin = 10
        draw.rounded_rectangle(
            [margin, margin, size - margin, size - margin],
            radius=56,
            fill=(0, 0, 0, 255),
            outline=(38, 38, 38, 255),
            width=5,
        )
        ring_margin = 48
        draw.ellipse(
            [ring_margin, ring_margin, size - ring_margin, size - ring_margin],
            outline=(255, 255, 255, 255),
            width=12,
        )
        eye_box = [78, 96, size - 78, size - 96]
        draw.arc(eye_box, start=200, end=340, fill=(255, 255, 255, 255), width=9)
        draw.arc(eye_box, start=20, end=160, fill=(255, 255, 255, 255), width=9)
        cx, cy = size // 2, size // 2
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(34, 197, 94, 255))
        draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(255, 255, 255, 255))

    icon_256 = master.resize((256, 256), Image.Resampling.LANCZOS)
    icon_256.save(png_path, format="PNG")
    icon_256.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )


def generate_ui_svgs() -> None:
    """Create crisp minimalist SVG icons used in Qt stylesheets."""
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    svgs = {
        "chevron_down.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" '
            'viewBox="0 0 12 12" fill="none">'
            '<path d="M2.5 4.5L6 8L9.5 4.5" stroke="#a1a1aa" stroke-width="1.6" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>\n'
        ),
        "chevron_up.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" '
            'viewBox="0 0 12 12" fill="none">'
            '<path d="M2.5 7.5L6 4L9.5 7.5" stroke="#a1a1aa" stroke-width="1.6" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>\n'
        ),
        "check.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" '
            'viewBox="0 0 12 12" fill="none">'
            '<path d="M2.5 6.2L5 8.7L9.5 3.5" stroke="#000000" stroke-width="2.1" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg>\n'
        ),
    }
    for filename, content in svgs.items():
        (ICONS_DIR / filename).write_text(content, encoding="utf-8")


def main() -> None:
    generate_sounds()
    generate_icons()
    generate_ui_svgs()
    print(f"Generated sounds and icons in {SOUNDS_DIR} and {ICONS_DIR}.")


if __name__ == "__main__":
    main()
