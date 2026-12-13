import math
from typing import Dict
import skia

# Sudut dalam derajat relatif terhadap sumbu vertikal bawah (0° = bawah, +90° = kanan, -90° = kiri, 180° = atas)
POSES: Dict[str, Dict[str, float]] = {
    "idle": {
        "torso_tilt": 0.0,
        "head_tilt": 0.0,
        "l_shoulder": -18.0,
        "l_elbow": -8.0,
        "r_shoulder": 18.0,
        "r_elbow": 8.0,
        "l_hip": -10.0,
        "l_knee": 2.0,
        "r_hip": 10.0,
        "r_knee": -2.0,
    },
    "explaining": {
        "torso_tilt": 4.0,
        "head_tilt": -4.0,
        "l_shoulder": -48.0,
        "l_elbow": -55.0,
        "r_shoulder": 58.0,
        "r_elbow": -40.0,
        "l_hip": -14.0,
        "l_knee": 4.0,
        "r_hip": 14.0,
        "r_knee": -4.0,
    },
    "pointing_right": {
        "torso_tilt": 6.0,
        "head_tilt": 5.0,
        "l_shoulder": -25.0,
        "l_elbow": -10.0,
        "r_shoulder": 92.0,
        "r_elbow": 0.0,
        "l_hip": -18.0,
        "l_knee": 6.0,
        "r_hip": 16.0,
        "r_knee": -2.0,
    },
    "pointing_left": {
        "torso_tilt": -6.0,
        "head_tilt": -5.0,
        "l_shoulder": -92.0,
        "l_elbow": 0.0,
        "r_shoulder": 25.0,
        "r_elbow": 10.0,
        "l_hip": -16.0,
        "l_knee": 2.0,
        "r_hip": 18.0,
        "r_knee": -6.0,
    },
    "shock": {
        "torso_tilt": -5.0,
        "head_tilt": -8.0,
        "l_shoulder": -135.0,
        "l_elbow": -25.0,
        "r_shoulder": 135.0,
        "r_elbow": 25.0,
        "l_hip": -22.0,
        "l_knee": 12.0,
        "r_hip": 22.0,
        "r_knee": -12.0,
    },
    "thinking": {
        "torso_tilt": -3.0,
        "head_tilt": 10.0,
        "l_shoulder": -20.0,
        "l_elbow": -85.0,
        "r_shoulder": 40.0,
        "r_elbow": -115.0,
        "l_hip": -10.0,
        "l_knee": 4.0,
        "r_hip": 12.0,
        "r_knee": -4.0,
    },
}


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def interpolate_pose(
    pose_from: str, pose_to: str, progress: float, use_easing: bool = True
) -> Dict[str, float]:
    a = POSES.get(pose_from, POSES["idle"])
    b = POSES.get(pose_to, POSES["idle"])
    p = ease_out_cubic(progress) if use_easing else max(0.0, min(1.0, progress))
    return {k: lerp(a[k], b[k], p) for k in a}


def _limb_endpoint(x: float, y: float, length: float, angle_deg: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return x + math.sin(rad) * length, y + math.cos(rad) * length


def draw_stickman(
    canvas: skia.Canvas,
    x: float,
    y: float,
    t: float,
    pose: Dict[str, float],
    scale: float = 1.0,
    facing: str = "right",
    expression: str = "neutral",
    talk_amount: float = 0.0,
    stroke_color: int = skia.Color(248, 250, 252),
    head_fill: int = skia.Color(30, 41, 59),
    stroke_width: float = 13.0,
) -> None:
    head_r = 54.0
    neck_len = 22.0
    torso_len = 132.0
    upper_arm = 70.0
    lower_arm = 66.0
    upper_leg = 86.0
    lower_leg = 84.0

    breath_offset = math.sin(t * 2.8) * 3.5

    line_paint = skia.Paint(
        AntiAlias=True,
        Style=skia.Paint.kStroke_Style,
        StrokeWidth=stroke_width,
        StrokeCap=skia.Paint.kRound_Cap,
        StrokeJoin=skia.Paint.kRound_Join,
        Color=stroke_color,
    )
    fill_paint = skia.Paint(
        AntiAlias=True,
        Style=skia.Paint.kFill_Style,
        Color=head_fill,
    )
    eye_paint = skia.Paint(
        AntiAlias=True,
        Style=skia.Paint.kFill_Style,
        Color=stroke_color,
    )
    mouth_paint = skia.Paint(
        AntiAlias=True,
        Style=skia.Paint.kStroke_Style,
        StrokeWidth=6.0,
        StrokeCap=skia.Paint.kRound_Cap,
        Color=stroke_color,
    )

    canvas.save()
    canvas.translate(x, y + breath_offset * scale)
    flip = -1.0 if facing == "left" else 1.0
    canvas.scale(scale * flip, scale)

    hip_x, hip_y = 0.0, 0.0
    shoulder_x, shoulder_y = _limb_endpoint(hip_x, hip_y, torso_len, 180.0 + pose["torso_tilt"])
    neck_x, neck_y = _limb_endpoint(shoulder_x, shoulder_y, neck_len, 180.0 + pose["torso_tilt"])
    head_cx, head_cy = _limb_endpoint(
        neck_x, neck_y, head_r * 0.92, 180.0 + pose["torso_tilt"] + pose["head_tilt"]
    )

    l_knee_x, l_knee_y = _limb_endpoint(hip_x, hip_y, upper_leg, pose["l_hip"])
    l_foot_x, l_foot_y = _limb_endpoint(l_knee_x, l_knee_y, lower_leg, pose["l_hip"] + pose["l_knee"])
    r_knee_x, r_knee_y = _limb_endpoint(hip_x, hip_y, upper_leg, pose["r_hip"])
    r_foot_x, r_foot_y = _limb_endpoint(r_knee_x, r_knee_y, lower_leg, pose["r_hip"] + pose["r_knee"])

    l_elbow_x, l_elbow_y = _limb_endpoint(shoulder_x, shoulder_y, upper_arm, pose["l_shoulder"])
    l_hand_x, l_hand_y = _limb_endpoint(l_elbow_x, l_elbow_y, lower_arm, pose["l_shoulder"] + pose["l_elbow"])
    r_elbow_x, r_elbow_y = _limb_endpoint(shoulder_x, shoulder_y, upper_arm, pose["r_shoulder"])
    r_hand_x, r_hand_y = _limb_endpoint(r_elbow_x, r_elbow_y, lower_arm, pose["r_shoulder"] + pose["r_elbow"])

    canvas.drawLine(hip_x, hip_y, l_knee_x, l_knee_y, line_paint)
    canvas.drawLine(l_knee_x, l_knee_y, l_foot_x, l_foot_y, line_paint)
    canvas.drawLine(hip_x, hip_y, r_knee_x, r_knee_y, line_paint)
    canvas.drawLine(r_knee_x, r_knee_y, r_foot_x, r_foot_y, line_paint)

    canvas.drawLine(hip_x, hip_y, shoulder_x, shoulder_y, line_paint)
    canvas.drawLine(shoulder_x, shoulder_y, l_elbow_x, l_elbow_y, line_paint)
    canvas.drawLine(l_elbow_x, l_elbow_y, l_hand_x, l_hand_y, line_paint)
    canvas.drawLine(shoulder_x, shoulder_y, r_elbow_x, r_elbow_y, line_paint)
    canvas.drawLine(r_elbow_x, r_elbow_y, r_hand_x, r_hand_y, line_paint)

    canvas.drawCircle(head_cx, head_cy, head_r, fill_paint)
    canvas.drawCircle(head_cx, head_cy, head_r, line_paint)

    canvas.save()
    canvas.translate(head_cx, head_cy)
    canvas.rotate(pose["torso_tilt"] + pose["head_tilt"])

    is_blinking = (t % 4.0) < 0.12
    eye_y = -8.0
    lx, rx = 2.0, 26.0

    if is_blinking:
        canvas.drawLine(lx - 7, eye_y, lx + 7, eye_y, mouth_paint)
        canvas.drawLine(rx - 7, eye_y, rx + 7, eye_y, mouth_paint)
    elif expression == "shock":
        canvas.drawCircle(lx, eye_y, 7.5, eye_paint)
        canvas.drawCircle(rx, eye_y, 7.5, eye_paint)
    else:
        canvas.drawCircle(lx, eye_y, 5.5, eye_paint)
        canvas.drawCircle(rx, eye_y, 5.5, eye_paint)

    mouth_y = 20.0
    mouth_cx = 14.0
    talk = max(0.0, min(1.0, talk_amount))

    if expression == "shock":
        canvas.drawOval(skia.Rect.MakeXYWH(mouth_cx - 9, mouth_y - 10, 18, 22), mouth_paint)
    elif talk > 0.15:
        open_h = 6.0 + talk * 16.0
        canvas.drawOval(skia.Rect.MakeXYWH(mouth_cx - 12, mouth_y - open_h / 2, 24, open_h), mouth_paint)
    elif expression == "smile":
        path = skia.Path()
        path.moveTo(mouth_cx - 14, mouth_y - 2)
        path.quadTo(mouth_cx, mouth_y + 12, mouth_cx + 14, mouth_y - 2)
        canvas.drawPath(path, mouth_paint)
    elif expression == "thinking":
        canvas.drawLine(mouth_cx - 10, mouth_y + 2, mouth_cx + 10, mouth_y - 3, mouth_paint)
    else:
        canvas.drawLine(mouth_cx - 12, mouth_y, mouth_cx + 12, mouth_y, mouth_paint)

    canvas.restore()
    canvas.restore()
