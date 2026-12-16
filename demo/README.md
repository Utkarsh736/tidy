# tidy demo video

A 48-second walkthrough of `tidy`, built with [fframes](https://github.com/dmtrKovalenko/fframes).
The video renders from Rust to SVG frames with the Skia Vulkan backend at 1920x1080, 30 fps.

## Scenes

| scene | what it shows |
| --- | --- |
| `DeskScene` | a messy Downloads folder with ten items |
| `DryRunScene` | `tidy scan` prints the plan and changes nothing |
| `ApplyScene` | `--apply` moves six files; the journal records each move first |
| `QuarantineScene` | `--delete` quarantines the duplicate in `.tidy/trash/` |
| `UndoScene` | `tidy undo` replays the journal and restores the folder |
| `ArchitectureScene` | the scan, classify, plan, execute, journal and undo pipeline |
| `OutroScene` | install and usage commands |

The on-screen plan table, summary counts and journal entries come from running `tidy` on the
same fixture used in `tests/conftest.py`.

Fonts in `media/` are IBM Plex Sans and IBM Plex Mono, licensed under the SIL Open Font License
(see `OFL.txt`).

## Commands

Run from `demo/`:

```sh
cargo run --release -- timeline                 # scene ranges and durations
cargo run --release -- inspect                  # layout, fonts, clipped text, panics
cargo run --release -- strip ApplyScene -n 10   # contact sheet into strip.png
cargo run --release -- frame 10s,20s            # full-size frames into frames/
cargo run --release -- preview                  # real-time player (space, h/l, j/k, q)
cargo run --release -- render -o out.mp4        # final export
```

Times accept frames, seconds (`3.2s`), percentages (`50%`), scene names (`ApplyScene`) and
offsets (`ApplyScene@1.5s`).

## Linux build note

The first build downloads a prebuilt FFmpeg archive. If the system `libx264` has a newer ABI
than the archive (Ubuntu 26.04 ships `x264_encoder_open_165`, the prebuilt archive expects
163), rebuild FFmpeg from source once:

```sh
FFMPEG_FORCE_BUILD=1 cargo build --release
```

This needs `nasm`, `yasm`, `ninja-build`, `libx264-dev`, `libx265-dev`, `libopus-dev`,
`libvpx-dev`, `libasound2-dev` and `libclang-dev`.
