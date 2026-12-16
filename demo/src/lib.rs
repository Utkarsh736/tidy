//! tidy demo: a short walkthrough of the scan -> plan -> apply -> undo workflow.
//!
//! Every scene is a Rust struct that returns an SVG tree for each frame.
use fframes::{
    AnimateRuntimeInput, AudioMap, Color, Duration, FFramesContext, Frame, Scene, Scenes, Svgr,
    Transform, Video,
    animation::{AnimationRuntime, Easing},
    include_media_dir,
};
use std::sync::LazyLock;

include_media_dir!(pub struct TidyDemoMedia, "media");

pub const WIDTH: usize = 1920;
pub const HEIGHT: usize = 1080;

const DESK: &str = "#E9EEF2";
const CARD: &str = "#FBFAF6";
const INK: &str = "#17232C";
const MUTED: &str = "#536472";
const BORDER: &str = "#C5D0D8";
const RULE: &str = "#C8D3DB";
const COBALT: &str = "#2450D6";
const COBALT_SOFT: &str = "#7FA0FF";
const RED: &str = "#C43D32";
const MINT: &str = "#BFE3CE";
const TRAY_FILL: &str = "#FBF1EF";

const SANS: &str = "IBM Plex Sans";
const MONO: &str = "IBM Plex Mono";

/// Card column centres: 5 columns of 288 px, 24 px gaps, 192 px page margin.
const COL_X: [f64; 5] = [336.0, 648.0, 960.0, 1272.0, 1584.0];
/// Top edges of the two messy grid rows (centres are +62).
const GRID_TOP: [f64; 2] = [450.0, 594.0];
/// Top edges of the sorted column slots.
const SLOT_TOP: [f64; 2] = [348.0, 492.0];
const SLOT_CENTRES: [f64; 2] = [SLOT_TOP[0] + 62.0, SLOT_TOP[1] + 62.0];
const GRID_CENTRES: [f64; 2] = [GRID_TOP[0] + 62.0, GRID_TOP[1] + 62.0];

/// Four-card lane for entries the plan leaves in the folder.
const LANE_CENTRES: [f64; 4] = [336.0, 752.0, 1168.0, 1584.0];
const LANE_Y: f64 = 734.0;

const CATEGORIES: [&str; 5] = ["Documents", "Photos", "Audio", "Code", "Installers"];

static EASE_OUT: LazyLock<AnimationRuntime> =
    LazyLock::new(|| AnimationRuntime::new(0.55, &Easing::EaseOut));
static SETTLE_EASE: LazyLock<AnimationRuntime> =
    LazyLock::new(|| AnimationRuntime::new(0.55, &Easing::EaseInOut));
static MOVE_EASE: LazyLock<AnimationRuntime> =
    LazyLock::new(|| AnimationRuntime::new(0.9, &Easing::EaseInOut));
static RISE_SPRING: LazyLock<AnimationRuntime> = LazyLock::new(|| {
    AnimationRuntime::new(3.0, &Easing::Spring { mass: 1.0, stiffness: 170.0, damping: 21.0 })
});

/// The ten entries in the demo folder. Positions match the two-row grid.
#[derive(Clone, Copy)]
struct Item {
    name: &'static str,
    sub: &'static str,
    accent: &'static str,
    dashed: bool,
    col: usize,
    row: usize,
    rot: f64,
    dest_col: usize,
    dest_slot: usize,
}

const ITEMS: [Item; 10] = [
    Item { name: "report.pdf", sub: "pdf", accent: COBALT, dashed: false, col: 0, row: 0, rot: -1.4, dest_col: 0, dest_slot: 0 },
    Item { name: "notes.txt", sub: "txt", accent: COBALT, dashed: false, col: 1, row: 0, rot: 1.8, dest_col: 0, dest_slot: 1 },
    Item { name: "vacation.jpg", sub: "jpg", accent: COBALT, dashed: false, col: 2, row: 0, rot: -0.8, dest_col: 1, dest_slot: 0 },
    Item { name: "vacation (1).jpg", sub: "jpg", accent: RED, dashed: false, col: 3, row: 0, rot: 2.2, dest_col: 1, dest_slot: 1 },
    Item { name: "song.mp3", sub: "mp3", accent: COBALT, dashed: false, col: 4, row: 0, rot: -1.8, dest_col: 2, dest_slot: 0 },
    Item { name: "script.py", sub: "py", accent: COBALT, dashed: false, col: 0, row: 1, rot: 1.2, dest_col: 3, dest_slot: 0 },
    Item { name: "installer.deb", sub: "in Downloads", accent: COBALT, dashed: false, col: 1, row: 1, rot: -2.0, dest_col: 4, dest_slot: 0 },
    Item { name: "mystery.xyz", sub: "xyz", accent: MUTED, dashed: false, col: 2, row: 1, rot: 1.5, dest_col: 0, dest_slot: 0 },
    Item { name: "already.pdf", sub: "in Documents", accent: MUTED, dashed: false, col: 3, row: 1, rot: -1.2, dest_col: 0, dest_slot: 0 },
    Item { name: "empty_folder", sub: "empty dir", accent: MUTED, dashed: true, col: 4, row: 1, rot: 1.0, dest_col: 0, dest_slot: 0 },
];

/// Indices of files that the plan moves, in the CLI's plan order.
const MOVED: [usize; 6] = [6, 1, 0, 5, 4, 2];
/// Indices that the apply plan leaves in the folder: duplicate, unknown, in place, empty dir.
const NOT_MOVED: [usize; 4] = [3, 7, 8, 9];

/// Journal replay order used by `tidy undo`: reverse of the delete session.
const UNDO_LINES: [(&str, &str); 7] = [
    ("Photos/vacation.jpg", "vacation.jpg"),
    (".tidy/trash/vacation (1).jpg", "vacation (1).jpg"),
    ("Audio/song.mp3", "song.mp3"),
    ("Code/script.py", "script.py"),
    ("Documents/report.pdf", "report.pdf"),
    ("Documents/notes.txt", "notes.txt"),
    ("Installers/installer.deb", "Downloads/installer.deb"),
];

const PLAN_ROWS: [(&str, &str, &str); 6] = [
    ("Downloads/installer.deb", "Installers/installer.deb", "Extension .deb maps to Installers"),
    ("notes.txt", "Documents/notes.txt", "Extension .txt maps to Documents"),
    ("report.pdf", "Documents/report.pdf", "Extension .pdf maps to Documents"),
    ("script.py", "Code/script.py", "Extension .py maps to Code"),
    ("song.mp3", "Audio/song.mp3", "Extension .mp3 maps to Audio"),
    ("vacation.jpg", "Photos/vacation.jpg", "Extension .jpg maps to Photos"),
];

/// Journal ticker line shown for each applied move: (source, destination).
const JOURNAL_LINES: [(&str, &str); 6] = [
    ("Downloads/installer.deb", "Installers/installer.deb"),
    ("notes.txt", "Documents/notes.txt"),
    ("report.pdf", "Documents/report.pdf"),
    ("script.py", "Code/script.py"),
    ("song.mp3", "Audio/song.mp3"),
    ("vacation.jpg", "Photos/vacation.jpg"),
];

pub struct TidyDemoVideo<'a> {
    pub media: &'a TidyDemoMedia,
    desk: DeskScene<'a>,
    dry_run: DryRunScene<'a>,
    apply: ApplyScene<'a>,
    quarantine: QuarantineScene<'a>,
    undo: UndoScene<'a>,
    architecture: ArchitectureScene<'a>,
    outro: OutroScene<'a>,
}

impl<'a> TidyDemoVideo<'a> {
    pub fn new(media: &'a TidyDemoMedia, title: &'a str) -> Self {
        Self {
            media,
            desk: DeskScene { title },
            dry_run: DryRunScene { title },
            apply: ApplyScene { title },
            quarantine: QuarantineScene { title },
            undo: UndoScene { title },
            architecture: ArchitectureScene { title },
            outro: OutroScene { title },
        }
    }
}

impl std::fmt::Debug for TidyDemoVideo<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("TidyDemoVideo").finish()
    }
}

impl Video for TidyDemoVideo<'_> {
    const FPS: usize = 30;
    const WIDTH: usize = WIDTH;
    const HEIGHT: usize = HEIGHT;
    const BACKGROUND_COLOR: Color = Color::hex(DESK);

    fn duration(&self) -> Duration<'_> {
        Duration::Auto
    }

    fn audio(&self) -> AudioMap<'_> {
        AudioMap::none()
    }

    fn define_scenes(&self) -> Scenes<'_> {
        Scenes::from(vec![
            &self.desk as &dyn Scene,
            &self.dry_run,
            &self.apply,
            &self.quarantine,
            &self.undo,
            &self.architecture,
            &self.outro,
        ])
    }

    fn render_frame<'a>(&'a self, frame: Frame, ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        fframes::svgr!(
            <svg xmlns="http://www.w3.org/2000/svg" width={WIDTH} height={HEIGHT} viewBox="0 0 1920 1080">
                <rect width="1920" height="1080" fill={DESK} />
                {ctx.render_scenes(&frame)}
            </svg>
        )
    }
}

// ---------------------------------------------------------------------------
// Shared pieces
// ---------------------------------------------------------------------------

fn ramp(frame: &Frame, start: f32, from: f32, to: f32, runtime: &AnimationRuntime) -> f32 {
    frame.animate_runtime(AnimateRuntimeInput {
        on_second: start,
        from,
        to,
        animation_runtime: runtime,
    })
}

fn move_transform(
    frame: &Frame,
    start: f32,
    from: Transform,
    to: Transform,
    runtime: &AnimationRuntime,
) -> Transform {
    frame.animate_runtime(AnimateRuntimeInput {
        on_second: start,
        from,
        to,
        animation_runtime: runtime,
    })
}

fn header<'a>(title: &'a str, crumb: &'a str) -> Svgr<'a> {
    fframes::svgr!(
        <g>
            <rect x="192" y="68" width="18" height="18" rx="4" fill={COBALT} />
            <text x="224" y="92" font-family={SANS} font-weight="600" font-size="40" letter-spacing="-0.5" fill={INK}>{title}</text>
            <text x="1728" y="90" text-anchor="end" font-family={MONO} font-weight="500" font-size="28" fill={MUTED}>{crumb}</text>
            <path d="M192 128 H1728" stroke={RULE} stroke-width="2" />
        </g>
    )
}

fn caption<'a>(text: &'a str, opacity: f32) -> Svgr<'a> {
    fframes::svgr!(
        <text x="192" y="220" font-family={SANS} font-weight="600" font-size="46" letter-spacing="-0.6" fill={INK} opacity={opacity}>{text}</text>
    )
}

fn card<'a>(name: &'a str, sub: &'a str, accent: &'a str, dashed: bool) -> Svgr<'a> {
    let dash = if dashed { "10 8" } else { "none" };
    fframes::svgr!(
        <g>
            <rect x="-144" y="-62" width="288" height="124" rx="12" fill={CARD} stroke={BORDER} stroke-width="2" stroke-dasharray={dash} />
            <rect x="-130" y="-40" width="6" height="80" rx="3" fill={accent} />
            <text x="-110" y="-6" font-family={SANS} font-weight="500" font-size="30" fill={INK}>{name}</text>
            <text x="-110" y="38" font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>{sub}</text>
        </g>
    )
}

fn positioned_card<'a>(item: &'a Item, transform: Transform, opacity: f32) -> Svgr<'a> {
    fframes::svgr!(
        <g transform={transform} opacity={opacity}>
            {card(item.name, item.sub, item.accent, item.dashed)}
        </g>
    )
}

fn shelf<'a>(command: &'a str, status: &'a str, status_bg: &'a str, status_fg: &'a str) -> Svgr<'a> {
    fframes::svgr!(
        <g>
            <rect x="192" y="884" width="1536" height="112" rx="18" fill={INK} />
            <text x="232" y="954" font-family={MONO} font-weight="600" font-size="32" fill={COBALT_SOFT}>"$"</text>
            <text x="270" y="954" font-family={MONO} font-weight="500" font-size="32" fill="#F4F8FB">{command}</text>
            <rect x="1512" y="912" width="184" height="56" rx="28" fill={status_bg} />
            <text x="1604" y="949" text-anchor="middle" font-family={SANS} font-weight="600" font-size="28" letter-spacing="0.2" fill={status_fg}>{status}</text>
        </g>
    )
}

fn ticker<'a>(label: &'a str, detail: String, opacity: f32) -> Svgr<'a> {
    fframes::svgr!(
        <g opacity={opacity}>
            <text x="192" y="850" font-family={MONO} font-weight="500" font-size="28" fill={COBALT}>{label}</text>
            <text x="430" y="850" font-family={MONO} font-weight="400" font-size="28" fill={INK}>{detail}</text>
        </g>
    )
}

// ---------------------------------------------------------------------------
// Scene 1: the messy folder
// ---------------------------------------------------------------------------

#[derive(Debug)]
struct DeskScene<'a> {
    title: &'a str,
}

impl Scene for DeskScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(4.6)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let cards: Vec<Svgr> = ITEMS
            .iter()
            .enumerate()
            .map(|(i, item)| {
                let start = 0.06 + i as f32 * 0.07;
                let rise = ramp(&frame, start, 28.0, 0.0, &RISE_SPRING);
                let opacity = ramp(&frame, start, 0.0, 1.0, &EASE_OUT);
                let cx = COL_X[item.col];
                let cy = GRID_CENTRES[item.row] + rise as f64;
                let transform = Transform {
                    translate_x: cx,
                    translate_y: cy,
                    rotate: item.rot.into(),
                    ..Default::default()
                };
                positioned_card(item, transform, opacity)
            })
            .collect();

        fframes::svgr!(
            <g>
                {header(self.title, "~/Downloads")}
                {caption("Nine files in one folder, none of them sorted.", 1.0)}
                {cards}
            </g>
        )
    }
}

// ---------------------------------------------------------------------------
// Scene 2: dry-run plan
// ---------------------------------------------------------------------------

#[derive(Debug)]
struct DryRunScene<'a> {
    title: &'a str,
}

impl Scene for DryRunScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(8.4)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let panel_opacity = ramp(&frame, 0.35, 0.0, 1.0, &EASE_OUT);
        let panel_rise = ramp(&frame, 0.35, 18.0, 0.0, &EASE_OUT);

        let rows: Vec<Svgr> = PLAN_ROWS
            .iter()
            .enumerate()
            .map(|(i, (src, dest, reason))| {
                let start = 0.62 + i as f32 * 0.07;
                let opacity = ramp(&frame, start, 0.0, 1.0, &EASE_OUT);
                let y = 408.0 + i as f64 * 58.0;
                fframes::svgr!(
                    <g opacity={opacity}>
                        <text x="224" y={y} font-family={MONO} font-weight="600" font-size="28" fill={COBALT}>"MOVE"</text>
                        <text x="330" y={y} font-family={MONO} font-weight="500" font-size="28" fill={INK}>{*src}</text>
                        <text x="742" y={y} font-family={MONO} font-weight="400" font-size="28" fill={MUTED}>"→"</text>
                        <text x="788" y={y} font-family={MONO} font-weight="500" font-size="28" fill={INK}>{*dest}</text>
                        <text x="1216" y={y} font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>{*reason}</text>
                    </g>
                )
            })
            .collect();

        fframes::svgr!(
            <g>
                {header(self.title, "~/Downloads")}
                {caption("tidy scan writes a plan. It changes nothing on disk.", 1.0)}
                <g opacity={panel_opacity} transform={Transform::translate(0, panel_rise)}>
                    <rect x="192" y="278" width="1536" height="548" rx="16" fill={CARD} stroke={BORDER} stroke-width="2" />
                    <text x="224" y="330" font-family={SANS} font-weight="600" font-size="34" fill={INK}>"Dry-run plan"</text>
                    <text x="1696" y="329" text-anchor="end" font-family={MONO} font-weight="400" font-size="28" fill={MUTED}>"root: ~/Downloads"</text>
                    <path d="M224 354 H1696" stroke={RULE} stroke-width="2" />
                    {rows}
                    <path d="M224 716 H1696" stroke={RULE} stroke-width="2" />
                    <text x="224" y="772" font-family={MONO} font-weight="500" font-size="28" fill={INK}>"9 files   3 dirs   6 moves   0 quarantined   6 skipped"</text>
                    <rect x="1452" y="738" width="244" height="52" rx="26" fill={MINT} />
                    <text x="1574" y="774" text-anchor="middle" font-family={SANS} font-weight="600" font-size="28" fill={INK}>"0 files changed"</text>
                </g>
                {shelf("tidy scan ~/Downloads", "DRY-RUN", MINT, INK)}
            </g>
        )
    }
}

fn plan_columns<'a>(opacity: f32) -> Svgr<'a> {
    let headers: Vec<Svgr> = CATEGORIES
        .iter()
        .enumerate()
        .map(|(i, name)| {
            let x = 192.0 + i as f64 * 312.0;
            let count = if i == 0 { "2 files" } else { "1 file" };
            fframes::svgr!(
                <g opacity={opacity}>
                    <text x={x} y="300" font-family={SANS} font-weight="600" font-size="30" fill={INK}>{*name}</text>
                    <text x={x + 288.0} y="299" text-anchor="end" font-family={MONO} font-weight="400" font-size="28" fill={MUTED}>{count}</text>
                    <path d={format!("M{x} 322 H{}", x + 288.0)} stroke={RULE} stroke-width="2" />
                </g>
            )
        })
        .collect();
    fframes::svgr!(<g>{headers}</g>)
}

// ---------------------------------------------------------------------------
// Scene 3: apply and journal first
// ---------------------------------------------------------------------------

#[derive(Debug)]
struct ApplyScene<'a> {
    title: &'a str,
}

impl Scene for ApplyScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(8.8)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let columns_opacity = ramp(&frame, 0.55, 0.0, 1.0, &EASE_OUT);
        let lane_opacity = ramp(&frame, 1.2, 0.0, 1.0, &EASE_OUT);

        let moved_cards: Vec<Svgr> = MOVED
            .iter()
            .enumerate()
            .map(|(i, &idx)| {
                let item = &ITEMS[idx];
                let start = 1.4 + i as f32 * 0.62;
                let from = grid_transform(item);
                let to = sorted_transform(item);
                let transform = move_transform(&frame, start, from, to, &MOVE_EASE);
                positioned_card(item, transform, 1.0)
            })
            .collect();

        // Items the plan leaves in the folder settle into a labelled lane.
        let still_cards: Vec<Svgr> = NOT_MOVED
            .iter()
            .enumerate()
            .map(|(lane_idx, &idx)| {
                let item = &ITEMS[idx];
                let start = 0.18 + lane_idx as f32 * 0.05;
                let from = grid_transform(item);
                let to = Transform {
                    translate_x: LANE_CENTRES[lane_idx],
                    translate_y: LANE_Y,
                    rotate: 0.0.into(),
                    ..Default::default()
                };
                let transform = move_transform(&frame, start, from, to, &SETTLE_EASE);
                positioned_card(item, transform, 1.0)
            })
            .collect();

        // Journal entry appears just before its move starts.
        let journal_opacity =
            ramp(&frame, 1.2, 0.0, 1.0, &EASE_OUT) * ramp(&frame, 5.4, 1.0, 0.0, &EASE_OUT);
        let summary_opacity = ramp(&frame, 5.65, 0.0, 1.0, &EASE_OUT);
        let mut active = 0;
        for i in 0..MOVED.len() {
            if frame.seconds() >= 1.4 + i as f32 * 0.62 - 0.2 {
                active = i;
            }
        }
        let (src, dest) = JOURNAL_LINES[active];
        let journal_detail = format!("move   {src} → {dest}");

        fframes::svgr!(
            <g>
                {header(self.title, "~/Downloads")}
                {caption("Add --apply. The journal records each move first.", 1.0)}
                {plan_columns(columns_opacity)}
                <g opacity={lane_opacity}>
                    <text x="192" y="654" font-family={SANS} font-weight="500" font-size="28" fill={MUTED}>"Left in ~/Downloads"</text>
                    <text x="1728" y="653" text-anchor="end" font-family={MONO} font-weight="400" font-size="28" fill={MUTED}>"not moved"</text>
                </g>
                {still_cards}
                {moved_cards}
                {ticker("journal.jsonl", journal_detail, journal_opacity)}
                {ticker("summary", "6 moves   6 skipped".to_string(), summary_opacity)}
                {shelf("tidy scan ~/Downloads --apply --yes", "APPLIED", COBALT, "#FFFFFF")}
            </g>
        )
    }
}

// ---------------------------------------------------------------------------
// Scene 4: quarantine, not delete
// ---------------------------------------------------------------------------

#[derive(Debug)]
struct QuarantineScene<'a> {
    title: &'a str,
}

impl Scene for QuarantineScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(5.6)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let tray_opacity = ramp(&frame, 0.3, 0.0, 1.0, &EASE_OUT);
        let duplicate = &ITEMS[3];
        let start = 1.5;
        let from = Transform {
            translate_x: 941.0,
            translate_y: 448.0,
            rotate: duplicate.rot.into(),
            ..Default::default()
        };
        let to = Transform {
            translate_x: 1474.0,
            translate_y: 552.0,
            rotate: 0.0.into(),
            ..Default::default()
        };
        let transform = move_transform(&frame, start, from, to, &MOVE_EASE);
        let move_opacity = ramp(&frame, 0.45, 0.0, 1.0, &EASE_OUT);
        let copy_label_opacity = ramp(&frame, start + 0.2, 1.0, 0.0, &EASE_OUT);
        let canonical = &ITEMS[2];
        let canonical_transform = Transform {
            translate_x: 427.0,
            translate_y: 448.0,
            rotate: (-0.6).into(),
            ..Default::default()
        };
        let ticker_opacity = ramp(&frame, start - 0.25, 0.0, 1.0, &EASE_OUT);
        let landed_opacity = ramp(&frame, start + 0.85, 0.0, 1.0, &EASE_OUT);

        fframes::svgr!(
            <g>
                {header(self.title, "~/Downloads")}
                {caption("Duplicates move to .tidy/trash. Nothing is deleted.", 1.0)}
                <g opacity={move_opacity}>
                    <text x="192" y="328" font-family={SANS} font-weight="600" font-size="30" fill={INK}>"Photos"</text>
                    <text x="662" y="327" text-anchor="end" font-family={MONO} font-weight="400" font-size="28" fill={MUTED}>"kept"</text>
                    <path d="M192 350 H662" stroke={RULE} stroke-width="2" />
                    <text x="706" y="328" font-family={SANS} font-weight="600" font-size="30" fill={RED}>"duplicate"</text>
                    <text x="1176" y="327" text-anchor="end" font-family={MONO} font-weight="400" font-size="28" fill={MUTED}>"same size + hash"</text>
                    <path d="M706 350 H1176" stroke={RULE} stroke-width="2" />
                    <text x="192" y="564" font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>"canonical copy"</text>
                    <text x="706" y="564" font-family={SANS} font-weight="400" font-size="28" fill={MUTED} opacity={copy_label_opacity}>"byte-for-byte copy"</text>
                    {positioned_card(canonical, canonical_transform, 1.0)}
                </g>
                <g opacity={tray_opacity}>
                    <rect x="1220" y="286" width="508" height="500" rx="16" fill={TRAY_FILL} stroke={RED} stroke-width="2" stroke-dasharray="10 8" />
                    <text x="1254" y="342" font-family={MONO} font-weight="600" font-size="30" fill={RED}>".tidy/trash/"</text>
                    <text x="1254" y="386" font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>"quarantine, not delete"</text>
                    <text x="1254" y="744" font-family={SANS} font-weight="500" font-size="28" fill={RED} opacity={landed_opacity}>"1 file quarantined"</text>
                </g>
                {positioned_card(duplicate, transform, move_opacity)}
                <text x="192" y="744" font-family={MONO} font-weight="500" font-size="28" fill={INK} opacity={landed_opacity}>"6 moves   1 quarantined   4 skipped"</text>
                {ticker("journal.jsonl", "delete   vacation (1).jpg → .tidy/trash/vacation (1).jpg".to_string(), ticker_opacity)}
                {shelf("tidy scan ~/Downloads --apply --delete --yes", "APPLIED", COBALT, "#FFFFFF")}
            </g>
        )
    }
}

// ---------------------------------------------------------------------------
// Scene 5: undo replays the journal in reverse
// ---------------------------------------------------------------------------

#[derive(Debug)]
struct UndoScene<'a> {
    title: &'a str,
}

impl Scene for UndoScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(6.8)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        // The undo command runs at 1.0 s; rails fade out while cards retrace their paths.
        let columns_opacity = ramp(&frame, 0.65, 1.0, 0.0, &EASE_OUT);
        let tray_opacity = ramp(&frame, 1.7, 1.0, 0.0, &EASE_OUT);
        let journal_opacity =
            ramp(&frame, 0.8, 0.0, 1.0, &EASE_OUT) * ramp(&frame, 4.55, 1.0, 0.0, &EASE_OUT);
        let summary_opacity = ramp(&frame, 4.8, 0.0, 1.0, &EASE_OUT);

        // Sorted cards: reverse journal order.
        let undo_order = [2usize, 3, 4, 5, 0, 1, 6];
        let mut cards: Vec<Svgr> = Vec::new();

        for (order_idx, &item_idx) in undo_order.iter().enumerate() {
            if item_idx == 3 {
                continue;
            }
            let item = &ITEMS[item_idx];
            let start = 1.0 + order_idx as f32 * 0.45;
            let transform = move_transform(
                &frame,
                start,
                sorted_transform(item),
                grid_transform(item),
                &MOVE_EASE,
            );
            cards.push(positioned_card(item, transform, 1.0));
        }

        // The quarantined duplicate comes back from the trash tray.
        let trash_card = &ITEMS[3];
        let trash_transform = move_transform(
            &frame,
            1.0 + 0.45,
            Transform { translate_x: 1272.0, translate_y: 742.0, rotate: 0.0.into(), ..Default::default() },
            grid_transform(trash_card),
            &MOVE_EASE,
        );
        cards.push(positioned_card(trash_card, trash_transform, 1.0));

        // Items the plan skipped return to their slots as the folder is restored.
        for &idx in NOT_MOVED.iter().filter(|&&i| i != 3) {
            let item = &ITEMS[idx];
            let opacity = ramp(&frame, 4.2, 0.0, 1.0, &EASE_OUT);
            cards.push(positioned_card(item, grid_transform(item), opacity));
        }

        let mut active = 0;
        for i in 0..UNDO_LINES.len() {
            if frame.seconds() >= 1.0 + i as f32 * 0.45 - 0.2 {
                active = i;
            }
        }
        let (from, to) = UNDO_LINES[active];
        let journal_detail = format!("replay   {from} → {to}");

        fframes::svgr!(
            <g>
                {header(self.title, "~/Downloads")}
                {caption("tidy undo replays the journal in reverse.", 1.0)}
                <g opacity={columns_opacity}>
                    {tool_columns()}
                </g>
                <g opacity={tray_opacity}>
                    <rect x="1118" y="672" width="308" height="140" rx="12" fill={TRAY_FILL} stroke={RED} stroke-width="2" stroke-dasharray="10 8" />
                    <text x="1126" y="652" font-family={MONO} font-weight="600" font-size="28" fill={RED}>".tidy/trash/"</text>
                </g>
                {cards}
                {ticker("journal.jsonl", journal_detail, journal_opacity)}
                {ticker("summary", "Restored moves: 6   Restored quarantines: 1".to_string(), summary_opacity)}
                {shelf("tidy undo", "UNDONE", "#D7E1E8", INK)}
            </g>
        )
    }
}

fn sorted_transform(item: &Item) -> Transform {
    Transform {
        translate_x: COL_X[item.dest_col],
        translate_y: SLOT_CENTRES[item.dest_slot],
        rotate: 0.0.into(),
        ..Default::default()
    }
}

fn grid_transform(item: &Item) -> Transform {
    Transform {
        translate_x: COL_X[item.col],
        translate_y: GRID_CENTRES[item.row],
        rotate: item.rot.into(),
        ..Default::default()
    }
}

/// Category headers without counts, used in the undo scene.
fn tool_columns<'a>() -> Svgr<'a> {
    let headers: Vec<Svgr> = CATEGORIES
        .iter()
        .enumerate()
        .map(|(i, name)| {
            let x = 192.0 + i as f64 * 312.0;
            fframes::svgr!(
                <g>
                    <text x={x} y="300" font-family={SANS} font-weight="600" font-size="30" fill={INK}>{*name}</text>
                    <path d={format!("M{x} 322 H{}", x + 288.0)} stroke={RULE} stroke-width="2" />
                </g>
            )
        })
        .collect();
    fframes::svgr!(<g>{headers}</g>)
}

// ---------------------------------------------------------------------------
// Scene 6: architecture
// ---------------------------------------------------------------------------

const PIPELINE: [(&str, &str, &str, &str); 6] = [
    ("01", "scan", "never follows", "escaping links"),
    ("02", "classify", "heuristics", "run offline"),
    ("03", "plan", "builds paths", "no disk writes"),
    ("04", "execute", "--apply only", "moves files"),
    ("05", "journal", "writes entry", "before move"),
    ("06", "undo", "replays journal", "in reverse"),
];

#[derive(Debug)]
struct ArchitectureScene<'a> {
    title: &'a str,
}

impl Scene for ArchitectureScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(8.6)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let nodes: Vec<Svgr> = PIPELINE
            .iter()
            .enumerate()
            .map(|(i, (num, title, line1, line2))| {
                let start = 0.3 + i as f32 * 0.12;
                let opacity = ramp(&frame, start, 0.0, 1.0, &EASE_OUT);
                let rise = ramp(&frame, start, 24.0, 0.0, &EASE_OUT);
                let x = 192.0 + i as f64 * 260.0;
                fframes::svgr!(
                    <g opacity={opacity} transform={Transform::translate(0, rise)}>
                        <rect x={x} y="388" width="236" height="208" rx="14" fill={CARD} stroke={BORDER} stroke-width="2" />
                        <text x={x + 22.0} y="434" font-family={MONO} font-weight="600" font-size="28" fill={COBALT}>{*num}</text>
                        <text x={x + 22.0} y={490} font-family={SANS} font-weight="600" font-size="32" fill={INK}>{*title}</text>
                        <text x={x + 22.0} y="536" font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>{*line1}</text>
                        <text x={x + 22.0} y="572" font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>{*line2}</text>
                    </g>
                )
            })
            .collect();

        let arrows: Vec<Svgr> = (0..5)
            .map(|i| {
                let start = 0.55 + i as f32 * 0.12;
                let opacity = ramp(&frame, start, 0.0, 1.0, &EASE_OUT);
                let x = 192.0 + i as f64 * 260.0 + 236.0;
                fframes::svgr!(
                    <path d={format!("M{} 492 l 12 0 m -5 -5 l 5 5 l -5 5", x + 5.0)} fill="none" stroke={COBALT} stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity={opacity} />
                )
            })
            .collect();

        let callout_opacity = ramp(&frame, 1.7, 0.0, 1.0, &EASE_OUT);
        let callout_rise = ramp(&frame, 1.7, 16.0, 0.0, &EASE_OUT);

        fframes::svgr!(
            <g>
                {header(self.title, "src/tidy/core")}
                {caption("Every run follows the same six steps.", 1.0)}
                {nodes}
                {arrows}
                <g opacity={callout_opacity} transform={Transform::translate(0, callout_rise)}>
                    <rect x="192" y="676" width="1536" height="168" rx="16" fill={CARD} stroke={BORDER} stroke-width="2" />
                    <text x="228" y="742" font-family={MONO} font-weight="600" font-size="30" fill={COBALT}>"ClassifierBackend"</text>
                    <text x="560" y="741" font-family={SANS} font-weight="500" font-size="30" fill={INK}>"Heuristic runs offline. Jev and LLM are optional slots, not wired in the CLI yet."</text>
                    <text x="228" y="804" font-family={SANS} font-weight="400" font-size="29" fill={MUTED}>"Cloud backends stay off with --local-only. Invalid model output becomes unclassified."</text>
                </g>
            </g>
        )
    }
}

// ---------------------------------------------------------------------------
// Scene 7: outro
// ---------------------------------------------------------------------------

const OUTRO_ROWS: [(&str, &str); 4] = [
    ("uv tool install tidy", "install the CLI"),
    ("tidy scan ~/Downloads", "see the plan, change nothing"),
    ("tidy scan ~/Downloads --apply", "move files, journal every move"),
    ("tidy undo", "restore the last session"),
];

#[derive(Debug)]
struct OutroScene<'a> {
    title: &'a str,
}

impl Scene for OutroScene<'_> {
    fn duration(&self) -> Duration<'_> {
        Duration::Seconds(4.7)
    }

    fn render_frame<'a>(&'a self, frame: Frame, _ctx: &FFramesContext<'a, '_>) -> Svgr<'a> {
        let head_opacity = ramp(&frame, 0.05, 0.0, 1.0, &EASE_OUT);
        let head_rise = ramp(&frame, 0.05, 22.0, 0.0, &EASE_OUT);
        let panel_opacity = ramp(&frame, 0.25, 0.0, 1.0, &EASE_OUT);
        let panel_rise = ramp(&frame, 0.25, 16.0, 0.0, &EASE_OUT);

        let rows: Vec<Svgr> = OUTRO_ROWS
            .iter()
            .enumerate()
            .map(|(i, (cmd, note))| {
                let start = 0.45 + i as f32 * 0.08;
                let opacity = ramp(&frame, start, 0.0, 1.0, &EASE_OUT);
                let y = 548.0 + i as f64 * 74.0;
                fframes::svgr!(
                    <g opacity={opacity}>
                        <text x="244" y={y} font-family={MONO} font-weight="500" font-size="30" fill={INK}>{*cmd}</text>
                        <text x="1676" y={y} text-anchor="end" font-family={SANS} font-weight="400" font-size="28" fill={MUTED}>{*note}</text>
                    </g>
                )
            })
            .collect();

        fframes::svgr!(
            <g>
                {header(self.title, "github.com/Utkarsh736/tidy")}
                <g opacity={head_opacity} transform={Transform::translate(0, head_rise)}>
                    <text x="192" y="292" font-family={SANS} font-weight="600" font-size="76" letter-spacing="-1.5" fill={INK}>"Try it on a folder"</text>
                    <text x="192" y="378" font-family={SANS} font-weight="600" font-size="76" letter-spacing="-1.5" fill={INK}>"you have been avoiding."</text>
                </g>
                <g opacity={panel_opacity} transform={Transform::translate(0, panel_rise)}>
                    <rect x="192" y="470" width="1536" height="340" rx="16" fill={CARD} stroke={BORDER} stroke-width="2" />
                    {rows}
                </g>
            </g>
        )
    }
}
