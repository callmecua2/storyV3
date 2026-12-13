import argparse
import json
import math
import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple
import skia

from rig import draw_stickman, ease_out_cubic, interpolate_pose, lerp


def hex_to_skia(hex_color: str, alpha: int = 255) -> int:
    h = hex_color.lstrip("#")
    if len(h) == 6:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return skia.ColorSetARGB(alpha, r, g, b)
    return skia.ColorSetARGB(alpha, 15, 23, 42)


def parse_srt_time(ts: str) -> float:
    m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", ts.strip())
    if not m:
        return 0.0
    hh, mm, ss, ms = map(int, m.groups())
    return hh * 3600 + mm * 60 + ss + ms / 1000.0


def load_srt(path: str) -> List[Tuple[float, float, str]]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    blocks = re.split(r"\n\s*\n", content)
    cues: List[Tuple[float, float, str]] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        time_line = lines[1] if "-->" in lines[1] else (lines[0] if "-->" in lines[0] else "")
        if "-->" not in time_line:
            continue
        parts = time_line.split("-->")
        start = parse_srt_time(parts[0])
        end = parse_srt_time(parts[1])
        text_idx = lines.index(time_line) + 1
        text = " ".join(lines[text_idx:]).strip()
        if text:
            cues.append((start, end, text))
    return cues


def get_active_subtitle(cues: List[Tuple[float, float, str]], t: float) -> str:
    for start, end, text in cues:
        if start <= t <= end:
            return text
    return ""


def wrap_text(text: str, font: skia.Font, max_width: float) -> List[str]:
    words = text.split()
    lines: List[str] = []
    current = ""
    for w in words:
        test = f"{current} {w}".strip()
        if font.measureText(test) <= max_width or not current:
            current = test
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def load_typeface(weight: str = "normal") -> skia.Typeface:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if weight == "bold" else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if weight == "bold" else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            tf = skia.Typeface.MakeFromFile(path)
            if tf is not None:
                return tf
    style = skia.FontStyle.Bold() if weight == "bold" else skia.FontStyle.Normal()
    return skia.Typeface.MakeDefault(style) if hasattr(skia.Typeface, "MakeDefault") else skia.Font().getTypeface()


def draw_panel_cards(
    canvas: skia.Canvas,
    data: Dict[str, Any],
    colors: Dict[str, str],
    progress: float,
    font_bold: skia.Font,
    font_reg: skia.Font,
) -> None:
    cards = data.get("cards", [])
    if not cards:
        return
    p = ease_out_cubic(min(1.0, progress * 3.0))
    y_cursor = 260.0 + (1.0 - p) * 40.0
    card_w = 920.0
    x_left = (1080.0 - card_w) / 2.0

    for card in cards[:2]:
        is_hl = card.get("highlight", False)
        bg = hex_to_skia(colors.get("surface", "#1E293B"), int(240 * p))
        border_color = hex_to_skia(colors.get("accent", "#F59E0B") if is_hl else colors.get("secondary", "#475569"), int(255 * p))

        font_title = skia.Font(font_bold.getTypeface(), 44)
        font_val = skia.Font(font_bold.getTypeface(), 32)
        font_sub = skia.Font(font_reg.getTypeface(), 30)

        title_lines = wrap_text(str(card.get("title", "")), font_title, card_w - 80)
        sub_lines = wrap_text(str(card.get("subtitle", "")), font_sub, card_w - 80)
        card_h = 120 + len(title_lines) * 54 + len(sub_lines) * 40

        rrect = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x_left, y_cursor, card_w, card_h), 28, 28)
        canvas.drawRRect(rrect, skia.Paint(AntiAlias=True, Color=bg))
        canvas.drawRRect(
            rrect,
            skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=4, Color=border_color),
        )

        label_text = str(card.get("label", "")).upper()
        val_text = str(card.get("value", ""))
        accent_paint = skia.Paint(AntiAlias=True, Color=border_color)
        text_paint = skia.Paint(AntiAlias=True, Color=hex_to_skia(colors.get("text", "#F8FAFC"), int(255 * p)))
        sub_paint = skia.Paint(AntiAlias=True, Color=hex_to_skia(colors.get("secondary", "#CBD5E1"), int(255 * p)))

        canvas.drawString(label_text, x_left + 40, y_cursor + 52, font_val, accent_paint)
        if val_text:
            vw = font_val.measureText(val_text)
            canvas.drawString(val_text, x_left + card_w - 40 - vw, y_cursor + 52, font_val, accent_paint)

        ty = y_cursor + 112
        for line in title_lines:
            canvas.drawString(line, x_left + 40, ty, font_title, text_paint)
            ty += 54

        ty += 8
        for line in sub_lines:
            canvas.drawString(line, x_left + 40, ty, font_sub, sub_paint)
            ty += 40

        y_cursor += card_h + 32


def draw_panel_nodes(
    canvas: skia.Canvas,
    data: Dict[str, Any],
    colors: Dict[str, str],
    progress: float,
    font_bold: skia.Font,
    font_reg: skia.Font,
) -> None:
    nodes = data.get("nodes", [])
    if not nodes:
        return
    p = ease_out_cubic(min(1.0, progress * 3.0))
    cx, cy = 540.0, 560.0
    accent = hex_to_skia(colors.get("accent", "#F59E0B"), int(255 * p))
    surface = hex_to_skia(colors.get("surface", "#1E293B"), int(245 * p))
    text_color = hex_to_skia(colors.get("text", "#F8FAFC"), int(255 * p))
    sub_color = hex_to_skia(colors.get("secondary", "#CBD5E1"), int(255 * p))

    font_lbl = skia.Font(font_bold.getTypeface(), 28)
    font_sub = skia.Font(font_reg.getTypeface(), 22)

    center_node = nodes[0]
    others = nodes[1:5]
    radius_x, radius_y = 310.0, 210.0
    line_paint = skia.Paint(AntiAlias=True, StrokeWidth=4, Color=accent)

    for idx, node in enumerate(others):
        ang = math.radians(-140 + idx * (280 / max(1, len(others) - 1))) if len(others) > 1 else 0.0
        nx = cx + math.cos(ang) * radius_x * p
        ny = cy + math.sin(ang) * radius_y * p
        canvas.drawLine(cx, cy, nx, ny, line_paint)

        box = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(nx - 145, ny - 52, 290, 104), 20, 20)
        canvas.drawRRect(box, skia.Paint(AntiAlias=True, Color=surface))
        canvas.drawRRect(box, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3, Color=sub_color))

        lbl = str(node.get("label", ""))[:22]
        sub = str(node.get("sublabel", ""))[:28]
        canvas.drawString(lbl, nx - font_lbl.measureText(lbl) / 2, ny - 4, font_lbl, skia.Paint(AntiAlias=True, Color=text_color))
        canvas.drawString(sub, nx - font_sub.measureText(sub) / 2, ny + 30, font_sub, skia.Paint(AntiAlias=True, Color=sub_color))

    cbox = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(cx - 180, cy - 64, 360, 128), 26, 26)
    canvas.drawRRect(cbox, skia.Paint(AntiAlias=True, Color=surface))
    canvas.drawRRect(cbox, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5, Color=accent))
    clbl = str(center_node.get("label", ""))[:24]
    csub = str(center_node.get("sublabel", ""))[:30]
    canvas.drawString(clbl, cx - font_lbl.measureText(clbl) / 2, cy - 6, font_lbl, skia.Paint(AntiAlias=True, Color=accent))
    canvas.drawString(csub, cx - font_sub.measureText(csub) / 2, cy + 32, font_sub, skia.Paint(AntiAlias=True, Color=text_color))


def draw_panel_blocks(
    canvas: skia.Canvas,
    data: Dict[str, Any],
    colors: Dict[str, str],
    progress: float,
    font_bold: skia.Font,
    font_reg: skia.Font,
) -> None:
    blocks = data.get("blocks", [])
    if not blocks:
        return
    p = ease_out_cubic(min(1.0, progress * 2.5))
    accent = hex_to_skia(colors.get("accent", "#F59E0B"), 255)
    surface = hex_to_skia(colors.get("surface", "#1E293B"), 240)
    text_color = hex_to_skia(colors.get("text", "#F8FAFC"), 255)
    sub_color = hex_to_skia(colors.get("secondary", "#CBD5E1"), 255)

    font_lbl = skia.Font(font_reg.getTypeface(), 30)
    font_val = skia.Font(font_bold.getTypeface(), 44)

    y_cursor = 270.0
    bar_max_w = 880.0
    x_left = 100.0
    for idx, blk in enumerate(blocks[:4]):
        is_hl = blk.get("highlight", False)
        box = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x_left, y_cursor, bar_max_w, 130), 22, 22)
        canvas.drawRRect(box, skia.Paint(AntiAlias=True, Color=surface))
        ratio = 0.92 if is_hl else max(0.35, 0.78 - idx * 0.16)
        fill_w = bar_max_w * ratio * p
        fill_rect = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x_left, y_cursor + 108, fill_w, 16), 8, 8)
        canvas.drawRRect(fill_rect, skia.Paint(AntiAlias=True, Color=accent if is_hl else sub_color))

        canvas.drawString(str(blk.get("label", "")), x_left + 32, y_cursor + 52, font_lbl, skia.Paint(AntiAlias=True, Color=sub_color))
        val = str(blk.get("displayValue", blk.get("value", "")))
        canvas.drawString(val, x_left + 32, y_cursor + 96, font_val, skia.Paint(AntiAlias=True, Color=accent if is_hl else text_color))
        y_cursor += 156


def render_project(project_dir: str, use_nvenc: bool = True, max_seconds: Optional[float] = None) -> None:
    root_dir = os.path.dirname(os.path.abspath(__file__))
    chars_path = os.path.join(root_dir, "characters.json")
    storyboard_path = os.path.join(project_dir, "storyboard.json")

    with open(chars_path, "r", encoding="utf-8") as f:
        characters_db = json.load(f)
    with open(storyboard_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    meta = sb["meta"]
    width = int(meta["resolution"]["width"])
    height = int(meta["resolution"]["height"])
    fps = int(meta["resolution"]["fps"])
    duration = float(meta["duration"])
    if max_seconds is not None:
        duration = min(duration, max_seconds)

    audio_path = os.path.join(project_dir, meta["audio"])
    srt_path = os.path.join(project_dir, meta["transcript"])
    output_path = os.path.join(project_dir, "output.mp4")

    cues = load_srt(srt_path)
    scenes = sb["scenes"]
    total_frames = int(math.ceil(duration * fps))

    vcodec = "h264_nvenc" if use_nvenc else "libx264"
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "rgba",
        "-r", str(fps),
        "-i", "-",
    ]
    if os.path.exists(audio_path):
        ffmpeg_cmd += ["-i", audio_path]

    ffmpeg_cmd += ["-c:v", vcodec]
    if use_nvenc:
        ffmpeg_cmd += ["-preset", "p4", "-rc", "vbr", "-cq", "20"]
    else:
        ffmpeg_cmd += ["-preset", "veryfast", "-crf", "20"]

    ffmpeg_cmd += ["-pix_fmt", "yuv420p"]
    if os.path.exists(audio_path):
        ffmpeg_cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    ffmpeg_cmd += [output_path]

    process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    surface = skia.Surface(width, height)

    tf_bold = load_typeface("bold")
    tf_reg = load_typeface("normal")
    font_bold = skia.Font(tf_bold, 52)
    font_reg = skia.Font(tf_reg, 36)
    font_sub = skia.Font(tf_bold, 38)

    prev_poses: Dict[str, str] = {}
    last_scene_id = None

    for frame_idx in range(total_frames):
        t = frame_idx / fps
        scene = scenes[-1]
        for s in scenes:
            if s["start"] <= t <= s["end"]:
                scene = s
                break

        if scene["id"] != last_scene_id:
            last_scene_id = scene["id"]

        dur_scene = max(0.1, float(scene["end"]) - float(scene["start"]))
        local_t = max(0.0, t - float(scene["start"]))
        scene_p = min(1.0, local_t / dur_scene)

        colors = scene.get("colors") or scene.get("visual", {}).get("colors") or {
            "background": "#0F172A",
            "accent": "#F59E0B",
            "text": "#F8FAFC",
            "secondary": "#94A3B8",
            "surface": "#1E293B",
        }

        motion = scene.get("motion", "zoom_in")
        cam_scale = 1.0
        cam_dx, cam_dy = 0.0, 0.0
        if motion == "zoom_in":
            cam_scale = lerp(1.0, 1.05, scene_p)
        elif motion == "zoom_out":
            cam_scale = lerp(1.05, 1.0, scene_p)
        elif motion == "pan_right":
            cam_dx = lerp(-24.0, 24.0, scene_p)
        elif motion == "pan_left":
            cam_dx = lerp(24.0, -24.0, scene_p)

        with surface as canvas:
            canvas.clear(hex_to_skia(colors.get("background", "#0F172A")))

            canvas.save()
            canvas.translate(width / 2 + cam_dx, height / 2 + cam_dy)
            canvas.scale(cam_scale, cam_scale)
            canvas.translate(-width / 2, -height / 2)

            # Visual Panel 2D (kompatibel dengan preset storyV2 maupun storyV3)
            visual = scene.get("visual", {})
            preset = visual.get("preset", "cards")
            vdata = visual.get("data", {})
            if preset in ("floating-cards", "paper-flip-stage", "cards"):
                draw_panel_cards(canvas, vdata, colors, scene_p, font_bold, font_reg)
            elif preset in ("network-nodes", "nodes"):
                draw_panel_nodes(canvas, vdata, colors, scene_p, font_bold, font_reg)
            elif preset in ("isometric-blocks", "blocks"):
                draw_panel_blocks(canvas, vdata, colors, scene_p, font_bold, font_reg)

            # On-screen title text
            ost = scene.get("on_screen_text")
            if ost:
                ost_paint = skia.Paint(AntiAlias=True, Color=hex_to_skia(colors.get("accent", "#F59E0B")))
                tw = font_bold.measureText(ost)
                canvas.drawString(ost, (width - tw) / 2, 165, font_bold, ost_paint)

            # Lantai tipis di bawah karakter
            floor_paint = skia.Paint(AntiAlias=True, StrokeWidth=4, Color=hex_to_skia(colors.get("surface", "#1E293B")))
            canvas.drawLine(80, 1610, width - 80, 1610, floor_paint)

            # Render semua karakter di scene
            active_sub = get_active_subtitle(cues, t)
            for char_state in scene.get("characters", []):
                cid = char_state["id"]
                cfg = characters_db.get(cid, {
                    "stroke_color": [248, 250, 252],
                    "head_fill": [30, 41, 59],
                    "scale": 1.3,
                    "stroke_width": 13.0,
                })
                target_pose = char_state.get("pose", "idle")
                from_pose = prev_poses.get(cid, "idle")
                pose_p = min(1.0, local_t / 0.45)
                pose_dict = interpolate_pose(from_pose, target_pose, pose_p)
                if pose_p >= 1.0:
                    prev_poses[cid] = target_pose

                expr = char_state.get("expression", "neutral")
                talk_val = abs(math.sin(t * 14.0)) if (expr == "talking" and active_sub) else 0.0

                draw_stickman(
                    canvas=canvas,
                    x=float(char_state.get("x", 540)),
                    y=float(char_state.get("y", 1380)),
                    t=t,
                    pose=pose_dict,
                    scale=float(cfg["scale"]),
                    facing=char_state.get("facing", "right"),
                    expression=expr,
                    talk_amount=talk_val,
                    stroke_color=skia.Color(*cfg["stroke_color"]),
                    head_fill=skia.Color(*cfg["head_fill"]),
                    stroke_width=float(cfg["stroke_width"]),
                )

            canvas.restore()

            # Subtitle otomatis dari SRT di bagian bawah
            if active_sub:
                lines = wrap_text(active_sub, font_sub, 920)
                sy = 1720
                box_h = len(lines) * 48 + 36
                sbox = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(60, sy - 42, width - 120, box_h), 20, 20)
                canvas.drawRRect(sbox, skia.Paint(AntiAlias=True, Color=skia.ColorSetARGB(195, 2, 6, 23)))
                spaint = skia.Paint(AntiAlias=True, Color=skia.Color(248, 250, 252))
                for line in lines:
                    lw = font_sub.measureText(line)
                    canvas.drawString(line, (width - lw) / 2, sy, font_sub, spaint)
                    sy += 48

        process.stdin.write(surface.makeImageSnapshot().tobytes())

    process.stdin.close()
    process.wait()
    print(f"Selesai! Video tersimpan di: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render storyboard storyV3-skia ke MP4")
    parser.add_argument("--project", required=True, help="Path folder project (misal: projects/contoh-judol)")
    parser.add_argument("--cpu", action="store_true", help="Gunakan libx264 (CPU) alih-alih h264_nvenc (GPU)")
    parser.add_argument("--test-seconds", type=float, default=None, help="Render hanya N detik pertama untuk uji cepat")
    args = parser.parse_args()
    render_project(args.project, use_nvenc=not args.cpu, max_seconds=args.test_seconds)
