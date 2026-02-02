# Pain Cave Audio Processing with Pedalboard

## Overview

Pedalboard is Spotify's Python library for audio effects processing. It's fast, supports VST3/AU plugins, and is perfect for batch processing SUNO tracks for Pain Cave.

**Install:**
```bash
pip install pedalboard
```

## Core Concepts

```python
from pedalboard import Pedalboard, Reverb, Compressor, Gain, Limiter, Delay
from pedalboard.io import AudioFile
import numpy as np
```

**Reading audio:**
```python
with AudioFile('track.mp3') as f:
    audio = f.read(f.frames)  # numpy array, shape: (channels, samples)
    sample_rate = f.samplerate
    num_channels = f.num_channels
```

**Writing audio:**
```python
with AudioFile('output.mp3', 'w', sample_rate, num_channels) as o:
    o.write(audio)
```

**Applying effects:**
```python
board = Pedalboard([Reverb(room_size=0.5), Limiter()])
processed = board(audio, sample_rate)
```

---

## Pain Cave Use Cases

### 1. Add Reverb to Last N Seconds (Tail Reverb)

Creates a smooth ending by adding reverb only to the tail of the track.

```python
from pedalboard import Pedalboard, Reverb
from pedalboard.io import AudioFile
import numpy as np

def add_tail_reverb(input_path, output_path, tail_seconds=10, room_size=0.6, wet_level=0.35):
    """Add reverb to only the last N seconds of a track."""
    with AudioFile(str(input_path)) as f:
        audio = f.read(f.frames)
        sr = f.samplerate
        channels = f.num_channels
    
    tail_frames = int(tail_seconds * sr)
    split_point = max(0, audio.shape[1] - tail_frames)
    
    # Split into main body and tail
    main = audio[:, :split_point]
    tail = audio[:, split_point:]
    
    # Apply reverb to tail only
    reverb = Pedalboard([Reverb(room_size=room_size, wet_level=wet_level)])
    tail_wet = reverb(tail, sr)
    
    # Recombine
    processed = np.concatenate([main, tail_wet], axis=1)
    
    with AudioFile(str(output_path), 'w', sr, channels) as o:
        o.write(processed)
```

### 2. Fade Out

Linear or exponential fade out over the last N seconds.

```python
def apply_fade_out(audio, sample_rate, fade_seconds=5, curve='linear'):
    """Apply fade out to audio array. Modifies in place and returns."""
    fade_frames = int(fade_seconds * sample_rate)
    
    if curve == 'linear':
        fade_curve = np.linspace(1.0, 0.0, fade_frames)
    elif curve == 'exponential':
        fade_curve = np.power(np.linspace(1.0, 0.0, fade_frames), 2)
    elif curve == 's_curve':
        # Smooth S-curve using cosine
        fade_curve = (1 + np.cos(np.linspace(0, np.pi, fade_frames))) / 2
    
    # Apply to last N frames
    if fade_frames < audio.shape[1]:
        audio[:, -fade_frames:] *= fade_curve
    else:
        # Fade is longer than audio, scale entire thing
        full_curve = np.linspace(1.0, 0.0, audio.shape[1])
        audio *= full_curve
    
    return audio
```

### 3. Fade In

```python
def apply_fade_in(audio, sample_rate, fade_seconds=2, curve='linear'):
    """Apply fade in to audio array."""
    fade_frames = int(fade_seconds * sample_rate)
    
    if curve == 'linear':
        fade_curve = np.linspace(0.0, 1.0, fade_frames)
    elif curve == 'exponential':
        fade_curve = np.power(np.linspace(0.0, 1.0, fade_frames), 0.5)
    elif curve == 's_curve':
        fade_curve = (1 - np.cos(np.linspace(0, np.pi, fade_frames))) / 2
    
    if fade_frames < audio.shape[1]:
        audio[:, :fade_frames] *= fade_curve
    
    return audio
```

### 4. Ducking (Lower Music When Coaching Cue Plays)

For the two-track architecture: duck the music track when a coaching cue is present.

```python
def create_ducking_envelope(coaching_audio, sample_rate, duck_db=-6, attack_ms=50, release_ms=200):
    """
    Create a gain envelope that ducks when coaching audio is present.
    Returns envelope array same length as coaching_audio.
    """
    # Detect where coaching audio is present (above noise floor)
    threshold = 0.01
    is_active = np.max(np.abs(coaching_audio), axis=0) > threshold
    
    # Convert to gain values
    duck_linear = 10 ** (duck_db / 20)  # e.g., -6dB = 0.5
    envelope = np.where(is_active, duck_linear, 1.0)
    
    # Smooth the envelope with attack/release
    attack_samples = int(attack_ms * sample_rate / 1000)
    release_samples = int(release_ms * sample_rate / 1000)
    
    # Simple smoothing (proper implementation would use one-pole filters)
    from scipy.ndimage import uniform_filter1d
    smoothed = uniform_filter1d(envelope.astype(float), size=release_samples)
    
    return smoothed

def apply_ducking(music_audio, coaching_audio, sample_rate, duck_db=-6):
    """Duck music track based on coaching track presence."""
    envelope = create_ducking_envelope(coaching_audio, sample_rate, duck_db)
    return music_audio * envelope
```

### 5. Normalize / Loudness Matching

Ensure all tracks hit similar loudness levels.

```python
from pedalboard import Compressor, Gain, Limiter

def normalize_track(input_path, output_path, target_db=-14):
    """Normalize track to target loudness (approximate LUFS)."""
    with AudioFile(str(input_path)) as f:
        audio = f.read(f.frames)
        sr = f.samplerate
        channels = f.num_channels
    
    # Measure current peak
    current_peak = np.max(np.abs(audio))
    current_db = 20 * np.log10(current_peak + 1e-10)
    
    # Calculate gain needed
    gain_db = target_db - current_db
    
    # Apply gain and limit to prevent clipping
    board = Pedalboard([
        Gain(gain_db=gain_db),
        Limiter(threshold_db=-1.0, release_ms=100)
    ])
    
    processed = board(audio, sr)
    
    with AudioFile(str(output_path), 'w', sr, channels) as o:
        o.write(processed)
```

### 6. Full Track Processing Pipeline

Combine multiple effects for production-ready output.

```python
from pedalboard import (
    Pedalboard, Compressor, Gain, Limiter, 
    HighpassFilter, LowpassFilter, Reverb
)
from pedalboard.io import AudioFile
import numpy as np
from pathlib import Path

def process_suno_track(
    input_path,
    output_path,
    # Tail reverb settings
    tail_reverb_seconds=10,
    reverb_room_size=0.5,
    reverb_wet=0.3,
    # Fade settings
    fade_in_seconds=0.5,
    fade_out_seconds=5,
    # Master settings
    target_loudness_db=-14
):
    """Full processing pipeline for SUNO tracks."""
    
    with AudioFile(str(input_path)) as f:
        audio = f.read(f.frames)
        sr = f.samplerate
        channels = f.num_channels
    
    # 1. Clean up: gentle highpass to remove rumble
    cleanup = Pedalboard([
        HighpassFilter(cutoff_frequency_hz=30),
    ])
    audio = cleanup(audio, sr)
    
    # 2. Apply fade in
    audio = apply_fade_in(audio, sr, fade_in_seconds, curve='s_curve')
    
    # 3. Add tail reverb
    tail_frames = int(tail_reverb_seconds * sr)
    split_point = max(0, audio.shape[1] - tail_frames)
    
    main = audio[:, :split_point]
    tail = audio[:, split_point:]
    
    reverb = Pedalboard([Reverb(room_size=reverb_room_size, wet_level=reverb_wet)])
    tail_wet = reverb(tail, sr)
    
    audio = np.concatenate([main, tail_wet], axis=1)
    
    # 4. Apply fade out
    audio = apply_fade_out(audio, sr, fade_out_seconds, curve='s_curve')
    
    # 5. Final mastering chain
    master = Pedalboard([
        Compressor(threshold_db=-20, ratio=3, attack_ms=10, release_ms=100),
        Gain(gain_db=target_loudness_db - 20 * np.log10(np.max(np.abs(audio)) + 1e-10)),
        Limiter(threshold_db=-1.0, release_ms=100)
    ])
    audio = master(audio, sr)
    
    # 6. Write output
    with AudioFile(str(output_path), 'w', sr, channels) as o:
        o.write(audio)
    
    return output_path
```

### 7. Batch Process Directory

```python
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def batch_process(input_dir, output_dir, **processing_kwargs):
    """Process all audio files in a directory."""
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all audio files
    extensions = ['*.mp3', '*.wav', '*.flac', '*.m4a']
    files = []
    for ext in extensions:
        files.extend(input_dir.glob(ext))
    
    results = []
    for f in files:
        output_path = output_dir / f.name
        print(f"Processing: {f.name}")
        try:
            process_suno_track(f, output_path, **processing_kwargs)
            results.append((f.name, 'success'))
        except Exception as e:
            results.append((f.name, f'error: {e}'))
            print(f"  Error: {e}")
    
    return results

# Usage:
# batch_process('./suno_raw', './suno_processed', fade_out_seconds=8, reverb_wet=0.4)
```

---

## Loading VST3 Plugins (Optional)

If you want to use Ableton VST3 plugins:

```python
from pedalboard import load_plugin

# Load a VST3
plugin = load_plugin("/Library/Audio/Plug-Ins/VST3/FabFilter Pro-R.vst3")

# See available parameters
print(plugin.parameters.keys())

# Set parameters
plugin.decay = 2.0
plugin.mix = 0.3

# Use in a pedalboard
board = Pedalboard([plugin, Limiter()])
processed = board(audio, sample_rate)
```

Common VST3 locations:
- **macOS:** `/Library/Audio/Plug-Ins/VST3/`
- **Windows:** `C:\Program Files\Common Files\VST3\`

---

## Built-in Effects Reference

| Effect | Key Parameters | Use Case |
|--------|---------------|----------|
| `Reverb` | room_size, wet_level, damping | Tail reverb, space |
| `Delay` | delay_seconds, feedback, mix | Echo effects |
| `Compressor` | threshold_db, ratio, attack_ms, release_ms | Dynamic control |
| `Limiter` | threshold_db, release_ms | Prevent clipping |
| `Gain` | gain_db | Volume adjustment |
| `HighpassFilter` | cutoff_frequency_hz | Remove rumble |
| `LowpassFilter` | cutoff_frequency_hz | Remove harshness |
| `Distortion` | drive_db | Saturation/grit |
| `Chorus` | rate_hz, depth, mix | Thickening |
| `Phaser` | rate_hz, depth, mix | Movement |
| `Convolution` | impulse_response_path, mix | Realistic reverb/cab sim |

---

## Tips

1. **Audio format:** Pedalboard handles MP3, WAV, FLAC, OGG natively. For other formats, convert first.

2. **Memory:** For very long files, process in chunks:
   ```python
   with AudioFile('long.wav') as f:
       with AudioFile('out.wav', 'w', f.samplerate, f.num_channels) as o:
           while f.tell() < f.frames:
               chunk = f.read(f.samplerate)  # 1 second at a time
               processed = board(chunk, f.samplerate, reset=False)
               o.write(processed)
   ```

3. **Reverb tails:** When processing in chunks with reverb, add extra silence at the end to capture the tail:
   ```python
   # After last chunk, flush reverb tail
   silence = np.zeros((channels, int(sample_rate * 2)))  # 2 seconds
   tail = board(silence, sample_rate, reset=False)
   o.write(tail)
   ```

4. **Quality:** Pedalboard processes at 32-bit float internally. Export to high-quality format (WAV/FLAC) for archival, MP3 for delivery.

---

## Example CLI Script

Save as `process_tracks.py`:

```python
#!/usr/bin/env python3
"""Batch process SUNO tracks for Pain Cave."""

import argparse
from pathlib import Path
from pedalboard import Pedalboard, Reverb, Compressor, Gain, Limiter, HighpassFilter
from pedalboard.io import AudioFile
import numpy as np

def apply_fade_out(audio, sr, seconds, curve='s_curve'):
    frames = int(seconds * sr)
    if curve == 's_curve':
        fade = (1 + np.cos(np.linspace(0, np.pi, frames))) / 2
    else:
        fade = np.linspace(1.0, 0.0, frames)
    if frames < audio.shape[1]:
        audio[:, -frames:] *= fade
    return audio

def process(input_path, output_path, tail_sec=10, fade_sec=5):
    with AudioFile(str(input_path)) as f:
        audio = f.read(f.frames)
        sr = f.samplerate
        ch = f.num_channels
    
    # Cleanup
    audio = Pedalboard([HighpassFilter(cutoff_frequency_hz=30)])(audio, sr)
    
    # Tail reverb
    split = max(0, audio.shape[1] - int(tail_sec * sr))
    main, tail = audio[:, :split], audio[:, split:]
    tail = Pedalboard([Reverb(room_size=0.5, wet_level=0.3)])(tail, sr)
    audio = np.concatenate([main, tail], axis=1)
    
    # Fade out
    audio = apply_fade_out(audio, sr, fade_sec)
    
    # Master
    audio = Pedalboard([
        Compressor(threshold_db=-18, ratio=3),
        Limiter(threshold_db=-1)
    ])(audio, sr)
    
    with AudioFile(str(output_path), 'w', sr, ch) as o:
        o.write(audio)

def main():
    parser = argparse.ArgumentParser(description='Process SUNO tracks')
    parser.add_argument('input', help='Input file or directory')
    parser.add_argument('-o', '--output', help='Output directory', default='./processed')
    parser.add_argument('--tail', type=float, default=10, help='Tail reverb seconds')
    parser.add_argument('--fade', type=float, default=5, help='Fade out seconds')
    args = parser.parse_args()
    
    input_path = Path(args.input)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if input_path.is_file():
        files = [input_path]
    else:
        files = list(input_path.glob('*.mp3')) + list(input_path.glob('*.wav'))
    
    for f in files:
        print(f"Processing {f.name}...")
        process(f, output_dir / f.name, args.tail, args.fade)
    
    print(f"Done! Processed {len(files)} files.")

if __name__ == '__main__':
    main()
```

Usage:
```bash
python process_tracks.py ./suno_raw -o ./processed --tail 12 --fade 6
```