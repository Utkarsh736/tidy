# tidy demo video

A 47.5-second walkthrough of `tidy`, built with [fframes](https://github.com/dmtrKovalenko/fframes).
The video renders from Rust to SVG frames with the Skia Vulkan backend at 1920x1080, 30 fps.
The rendered result is checked in as `tidy-demo.mp4` (silent, 5 MB).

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

The prebuilt FFmpeg archive used by fframes expects x264 ABI 163 (`x264_encoder_open_163`).
Ubuntu 26.04 ships `libx264.so.165`, so the final link can fail with an undefined reference to
`x264_encoder_open_163`. Point the linker at a compatible x264 163 build instead:

```sh
export RUSTFLAGS="-L native=$HOME/.local/fframes-x264/lib -C link-arg=-Wl,-rpath,$HOME/.local/fframes-x264/lib"
cargo build --release
```

The rpath lets the binary load `libx264.so.163` at runtime without `LD_LIBRARY_PATH`. Adjust the
path if x264 163 lives somewhere else; the commands above pick up the same `RUSTFLAGS`.
