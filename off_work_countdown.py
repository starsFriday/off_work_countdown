import argparse
import atexit
import ctypes
import json
import math
import random
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from time import perf_counter
import tkinter as tk
from tkinter import font as tkfont


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_DIR = get_app_dir()
DEFAULT_CONFIG_PATH = APP_DIR / "config.json"
TRANSPARENT_COLOR = "#010203"
SCREEN_SAVER_BG = "#050505"
ERROR_ALREADY_EXISTS = 183
_MUTEX_HANDLE = None
_TIMER_RESOLUTION_ENABLED = False


def resource_path(filename: str) -> Path:
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        bundled_path = Path(bundle_dir) / filename
        if bundled_path.exists():
            return bundled_path
    return APP_DIR / filename


PLANE_IMAGE_PATH = resource_path("plane_cutout.png")
BANNER_WIDTH = 560
BANNER_GAP = 28
FRIDAY = 4


DEFAULT_CONFIG = {
    "work_start_time": "09:00",
    "lunch_time": "12:00",
    "off_work_time": "18:00",
    "work_hours_only": True,
    "show_on_startup": True,
    "align_to_hour": True,
    "interval_minutes": 60,
    "animation_seconds": 14,
    "animation_fps": 90,
    "bob_amplitude": 3,
    "gravity_effect_speed": 0.45,
    "vertical_position": 0.28,
    "banner_prefix": "现在",
    "screensaver_loop_delay_seconds": 5,
    "screensaver_exit_mouse_pixels": 12,
    "lunch_reminder_enabled": True,
    "off_work_reminder_enabled": True,
    "weekend_fireworks_enabled": True,
    "weekend_fireworks_seconds": 5,
    "gravity_effect_enabled": True,
    "palette": [
        {"body": "#2dd4bf", "wing": "#0f766e", "accent": "#facc15"},
        {"body": "#fb7185", "wing": "#be123c", "accent": "#a7f3d0"},
        {"body": "#60a5fa", "wing": "#1d4ed8", "accent": "#fde68a"},
        {"body": "#f97316", "wing": "#9a3412", "accent": "#bbf7d0"},
        {"body": "#a78bfa", "wing": "#6d28d9", "accent": "#fef08a"},
    ],
}


def load_config(path: Path) -> dict:
    config = DEFAULT_CONFIG.copy()
    if path.exists():
        with path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        config.update(loaded)
    return config


def parse_clock_time(value: str, field_name: str) -> time:
    try:
        hour_text, minute_text = value.split(":", 1)
        return time(hour=int(hour_text), minute=int(minute_text))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{field_name} must use HH:MM, for example 09:00") from exc


def format_duration(delta: timedelta) -> str:
    total_minutes = max(0, math.ceil(delta.total_seconds() / 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours <= 0:
        return f"{minutes}分钟"
    if minutes == 0:
        return f"{hours}小时"
    return f"{hours}小时{minutes}分钟"


def get_work_window(now: datetime, work_start: time, off_work: time):
    start_dt = now.replace(
        hour=work_start.hour,
        minute=work_start.minute,
        second=0,
        microsecond=0,
    )
    off_dt = now.replace(
        hour=off_work.hour,
        minute=off_work.minute,
        second=0,
        microsecond=0,
    )
    if work_start <= off_work:
        return start_dt, off_dt
    if now.time() >= work_start:
        return start_dt, off_dt + timedelta(days=1)
    if now.time() <= off_work:
        return start_dt - timedelta(days=1), off_dt
    return start_dt, off_dt + timedelta(days=1)


def is_work_time(now: datetime, work_start: time, off_work: time) -> bool:
    start_dt, off_dt = get_work_window(now, work_start, off_work)
    return start_dt <= now <= off_dt


def next_work_start(now: datetime, work_start: time, off_work: time) -> datetime:
    start_dt = now.replace(
        hour=work_start.hour,
        minute=work_start.minute,
        second=0,
        microsecond=0,
    )
    if work_start <= off_work:
        if now < start_dt:
            return start_dt
        return start_dt + timedelta(days=1)
    if off_work < now.time() < work_start:
        return start_dt
    return start_dt + timedelta(days=1)


def clock_time_today(now: datetime, clock_time: time) -> datetime:
    return now.replace(
        hour=clock_time.hour,
        minute=clock_time.minute,
        second=0,
        microsecond=0,
    )


def next_clock_datetime(now: datetime, clock_time: time) -> datetime:
    target = clock_time_today(now, clock_time)
    if target <= now:
        target += timedelta(days=1)
    return target


def is_same_clock_minute(now: datetime, clock_time: time) -> bool:
    return now.hour == clock_time.hour and now.minute == clock_time.minute


def is_clock_time_in_work_hours(clock_time: time, work_start: time, off_work: time) -> bool:
    if work_start <= off_work:
        return work_start <= clock_time <= off_work
    return clock_time >= work_start or clock_time <= off_work


def build_banner_text(
    now: datetime,
    work_start: time,
    off_work: time,
    prefix: str,
    lunch_time=None,
    lunch_reminder_enabled: bool = True,
    off_work_reminder_enabled: bool = True,
) -> str:
    start_dt, off_dt = get_work_window(now, work_start, off_work)
    current_time = now.strftime("%H:%M")
    if off_work_reminder_enabled and is_same_clock_minute(now, off_work):
        return f"{prefix} {current_time} | 到点下班"
    if (
        lunch_reminder_enabled
        and lunch_time is not None
        and is_same_clock_minute(now, lunch_time)
    ):
        return f"{prefix} {current_time} | 午饭时间到 准备吃饭"
    if now < start_dt:
        return f"{prefix} {current_time} | 非工作时间"
    if is_same_clock_minute(now, work_start):
        return f"{prefix} {current_time} | 开始上班"
    if now < off_dt:
        remaining = format_duration(off_dt - now)
        return f"{prefix} {current_time} | 距离下班还有 {remaining}"
    return f"{prefix} {current_time} | 非工作时间"


def next_regular_flight_at(
    now: datetime,
    config: dict,
    work_start=None,
    off_work=None,
) -> datetime:
    if config.get("align_to_hour", True):
        target = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    else:
        interval_minutes = max(1, int(config.get("interval_minutes", 60)))
        target = now + timedelta(minutes=interval_minutes)

    if (
        work_start is None
        or off_work is None
        or not config.get("work_hours_only", True)
    ):
        return target

    if not is_work_time(now, work_start, off_work):
        return next_work_start(now, work_start, off_work)

    _, off_dt = get_work_window(now, work_start, off_work)
    if target > off_dt:
        return next_work_start(now, work_start, off_work)
    return target


def next_delay_ms(config: dict, work_start=None, off_work=None, lunch_time=None) -> int:
    now = datetime.now()
    candidates = [next_regular_flight_at(now, config, work_start, off_work)]

    if work_start is not None and off_work is not None:
        if config.get("off_work_reminder_enabled", True):
            candidates.append(next_clock_datetime(now, off_work))
        if (
            config.get("lunch_reminder_enabled", True)
            and lunch_time is not None
            and is_clock_time_in_work_hours(lunch_time, work_start, off_work)
        ):
            candidates.append(next_clock_datetime(now, lunch_time))

    target = min(candidates)
    return max(1000, int((target - now).total_seconds() * 1000))


def set_dpi_awareness() -> None:
    if not sys.platform.startswith("win"):
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def restore_timer_resolution() -> None:
    global _TIMER_RESOLUTION_ENABLED
    if not _TIMER_RESOLUTION_ENABLED or not sys.platform.startswith("win"):
        return
    try:
        ctypes.windll.winmm.timeEndPeriod(1)
    except Exception:
        pass
    _TIMER_RESOLUTION_ENABLED = False


def improve_timer_resolution() -> None:
    global _TIMER_RESOLUTION_ENABLED
    if _TIMER_RESOLUTION_ENABLED or not sys.platform.startswith("win"):
        return
    try:
        if ctypes.windll.winmm.timeBeginPeriod(1) == 0:
            _TIMER_RESOLUTION_ENABLED = True
            atexit.register(restore_timer_resolution)
    except Exception:
        pass


def make_click_through(root: tk.Tk) -> None:
    if not sys.platform.startswith("win"):
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        gwl_exstyle = -20
        ws_ex_layered = 0x00080000
        ws_ex_transparent = 0x00000020
        ws_ex_toolwindow = 0x00000080
        style = ctypes.windll.user32.GetWindowLongW(hwnd, gwl_exstyle)
        ctypes.windll.user32.SetWindowLongW(
            hwnd,
            gwl_exstyle,
            style | ws_ex_layered | ws_ex_transparent | ws_ex_toolwindow,
        )
    except Exception:
        pass


def claim_single_instance() -> bool:
    global _MUTEX_HANDLE
    if not sys.platform.startswith("win"):
        return True
    try:
        _MUTEX_HANDLE = ctypes.windll.kernel32.CreateMutexW(
            None,
            False,
            "OffWorkCountdownMutex",
        )
        if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            return False
    except Exception:
        return True
    return True


class HourlyPlaneReminder:
    def __init__(
        self,
        config: dict,
        once: bool = False,
        screensaver: bool = False,
        fireworks_once: bool = False,
    ) -> None:
        self.config = config
        self.work_start = parse_clock_time(config["work_start_time"], "work_start_time")
        self.lunch_time = parse_clock_time(config["lunch_time"], "lunch_time")
        self.off_work = parse_clock_time(config["off_work_time"], "off_work_time")
        self.once = once
        self.screensaver = screensaver
        self.fireworks_once = fireworks_once
        self.running_animation = False
        self.running_celebration = False
        self.mouse_origin = None
        self.activity_enabled_at = datetime.now() + timedelta(seconds=1)
        self.plane_image = None
        self.plane_image_width = 178
        self.plane_image_height = 120

        set_dpi_awareness()
        improve_timer_resolution()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Off Work Countdown")
        self.root.configure(bg=SCREEN_SAVER_BG if screensaver else TRANSPARENT_COLOR)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        if screensaver:
            self.root.attributes("-fullscreen", True)
        else:
            try:
                self.root.attributes("-transparentcolor", TRANSPARENT_COLOR)
            except tk.TclError:
                pass

        self.canvas = tk.Canvas(
            self.root,
            bg=SCREEN_SAVER_BG if screensaver else TRANSPARENT_COLOR,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.root.bind("<Escape>", lambda _event: self.root.destroy())
        if screensaver:
            self.root.bind("<Key>", self.close_screensaver)
            self.root.bind("<Button>", self.close_screensaver)
            self.root.bind("<MouseWheel>", self.close_screensaver)
            self.root.bind("<Motion>", self.handle_screensaver_motion)
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        self.load_plane_image()

    def load_plane_image(self) -> None:
        if not PLANE_IMAGE_PATH.exists():
            return
        try:
            self.plane_image = tk.PhotoImage(file=str(PLANE_IMAGE_PATH))
            self.plane_image_width = self.plane_image.width()
            self.plane_image_height = self.plane_image.height()
        except tk.TclError as exc:
            print(f"Could not load {PLANE_IMAGE_PATH}: {exc}", flush=True)
            self.plane_image = None

    def start(self) -> None:
        if self.screensaver:
            self.root.after(250, self.show_once)
        elif self.fireworks_once:
            self.root.after(250, self.show_weekend_celebration)
        elif self.once or self.config.get("show_on_startup", True):
            self.root.after(500, self.show_once)
        else:
            self.schedule_next()
        if not self.once and not self.screensaver and not self.fireworks_once:
            if self.config.get("weekend_fireworks_enabled", True):
                self.schedule_next_weekend_celebration()
        self.root.mainloop()

    def schedule_next(self) -> None:
        delay = next_delay_ms(self.config, self.work_start, self.off_work, self.lunch_time)
        next_at = datetime.now() + timedelta(milliseconds=delay)
        print(f"Next flight at {next_at:%Y-%m-%d %H:%M:%S}", flush=True)
        self.root.after(delay, self.show_once)

    def should_force_time_point_reminder(self, now: datetime) -> bool:
        if self.config.get("off_work_reminder_enabled", True) and is_same_clock_minute(now, self.off_work):
            return True
        return (
            self.config.get("lunch_reminder_enabled", True)
            and is_same_clock_minute(now, self.lunch_time)
            and is_clock_time_in_work_hours(self.lunch_time, self.work_start, self.off_work)
        )

    def should_skip_regular_flight(self, now: datetime) -> bool:
        if self.screensaver or self.once:
            return False
        if not self.config.get("work_hours_only", True):
            return False
        return not (
            is_work_time(now, self.work_start, self.off_work)
            or self.should_force_time_point_reminder(now)
        )

    def show_once(self) -> None:
        if self.running_animation or self.running_celebration:
            self.root.after(1000, self.show_once)
            return
        now = datetime.now()
        if self.should_skip_regular_flight(now):
            self.root.withdraw()
            self.schedule_next()
            return
        self.running_animation = True

        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        if self.screensaver:
            self.root.attributes("-fullscreen", True)
            self.root.focus_force()
        self.root.update_idletasks()
        if not self.screensaver:
            make_click_through(self.root)

        width = self.root.winfo_screenwidth()
        height = self.root.winfo_screenheight()
        self.root.geometry(f"{width}x{height}+0+0")
        self.canvas.configure(width=width, height=height)

        palette = random.choice(self.config.get("palette") or DEFAULT_CONFIG["palette"])
        banner_text = build_banner_text(
            datetime.now(),
            self.work_start,
            self.off_work,
            self.config.get("banner_prefix", "现在"),
            self.lunch_time,
            self.config.get("lunch_reminder_enabled", True),
            self.config.get("off_work_reminder_enabled", True),
        )

        y = int(height * float(self.config.get("vertical_position", 0.28)))
        duration_ms = max(2000, int(float(self.config.get("animation_seconds", 14)) * 1000))
        animation_fps = max(30, min(144, int(float(self.config.get("animation_fps", 90)))))
        frame_interval = 1.0 / animation_fps
        start_x = width + 80
        end_x = -self.flight_width()
        started = perf_counter()

        print(f"Flight: {banner_text}", flush=True)

        def animate() -> None:
            elapsed_ms = (perf_counter() - started) * 1000
            progress = min(1.0, elapsed_ms / duration_ms)
            eased = 0.5 - 0.5 * math.cos(progress * math.pi)
            x = start_x + (end_x - start_x) * eased
            bob_amplitude = max(0.0, float(self.config.get("bob_amplitude", 3)))
            bob = math.sin(progress * math.pi * 8) * bob_amplitude

            self.canvas.delete("flight")
            self.draw_scene(x, y + bob, banner_text, palette)

            if progress < 1.0:
                next_frame = math.floor((perf_counter() - started) / frame_interval) + 1
                next_at = started + next_frame * frame_interval
                delay_ms = max(1, int((next_at - perf_counter()) * 1000))
                self.root.after(delay_ms, animate)
                return

            self.canvas.delete("flight")
            self.running_animation = False
            if self.screensaver:
                delay = max(1, int(self.config.get("screensaver_loop_delay_seconds", 5)))
                self.root.after(delay * 1000, self.show_once)
            elif self.once:
                self.root.destroy()
            else:
                self.root.withdraw()
                self.schedule_next()

        animate()

    def next_weekend_celebration_delay_ms(self) -> int:
        now = datetime.now()
        target = now.replace(
            hour=self.off_work.hour,
            minute=self.off_work.minute,
            second=0,
            microsecond=0,
        )
        days_until_friday = (FRIDAY - now.weekday()) % 7
        target = target + timedelta(days=days_until_friday)
        if target <= now:
            target = target + timedelta(days=7)
        return max(1000, int((target - now).total_seconds() * 1000))

    def schedule_next_weekend_celebration(self) -> None:
        delay = self.next_weekend_celebration_delay_ms()
        next_at = datetime.now() + timedelta(milliseconds=delay)
        print(f"Next weekend fireworks at {next_at:%Y-%m-%d %H:%M:%S}", flush=True)
        self.root.after(delay, self.show_weekend_celebration)

    def show_weekend_celebration(self) -> None:
        if self.running_animation or self.running_celebration:
            self.root.after(1000, self.show_weekend_celebration)
            return
        self.running_celebration = True

        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.update_idletasks()

        width = self.root.winfo_screenwidth()
        height = self.root.winfo_screenheight()
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.configure(bg=TRANSPARENT_COLOR)
        self.canvas.configure(width=width, height=height, bg=TRANSPARENT_COLOR)

        duration_ms = max(1000, int(float(self.config.get("weekend_fireworks_seconds", 5)) * 1000))
        started = datetime.now()
        particles = []
        colors = ["#f87171", "#facc15", "#4ade80", "#60a5fa", "#c084fc", "#fb7185", "#fef3c7", "#67e8f9"]

        def spawn_burst(cx=None, cy=None, dense: bool = False) -> None:
            center_x = cx if cx is not None else random.randint(int(width * 0.06), int(width * 0.94))
            center_y = cy if cy is not None else random.randint(int(height * 0.08), int(height * 0.86))
            color = random.choice(colors)
            count = random.randint(62, 90) if dense else random.randint(42, 68)
            for index in range(count):
                angle = (math.tau * index / count) + random.uniform(-0.16, 0.16)
                speed = random.uniform(4.0, 10.5) if dense else random.uniform(3.0, 8.2)
                particles.append(
                    {
                        "x": float(center_x),
                        "y": float(center_y),
                        "last_x": float(center_x),
                        "last_y": float(center_y),
                        "dx": math.cos(angle) * speed,
                        "dy": math.sin(angle) * speed,
                        "color": color,
                        "ttl": random.uniform(1100, 2100),
                        "age": 0.0,
                    }
                )

        for _ in range(16):
            spawn_burst(dense=True)

        def animate_fireworks() -> None:
            elapsed_ms = (datetime.now() - started).total_seconds() * 1000
            self.canvas.delete("fireworks")
            if elapsed_ms < duration_ms:
                for _ in range(random.randint(1, 3)):
                    if random.random() < 0.52:
                        spawn_burst(dense=random.random() < 0.45)

            alive = []
            for particle in particles:
                particle["age"] += 25
                progress = particle["age"] / particle["ttl"]
                if progress >= 1:
                    continue
                particle["last_x"] = particle["x"]
                particle["last_y"] = particle["y"]
                particle["x"] += particle["dx"]
                particle["y"] += particle["dy"]
                particle["dy"] += 0.075
                particle["dx"] *= 0.992
                radius = max(1, int(5 * (1 - progress)))
                self.canvas.create_line(
                    particle["last_x"],
                    particle["last_y"],
                    particle["x"],
                    particle["y"],
                    fill=particle["color"],
                    width=max(1, radius),
                    tags="fireworks",
                )
                self.canvas.create_oval(
                    particle["x"] - radius,
                    particle["y"] - radius,
                    particle["x"] + radius,
                    particle["y"] + radius,
                    fill=particle["color"],
                    outline="",
                    tags="fireworks",
                )
                alive.append(particle)
            particles[:] = alive[-2600:]

            self.draw_weekend_arc_text(width, height)

            if elapsed_ms < duration_ms:
                self.root.after(25, animate_fireworks)
                return

            self.canvas.delete("fireworks")
            self.root.configure(bg=TRANSPARENT_COLOR)
            self.canvas.configure(bg=TRANSPARENT_COLOR)
            self.running_celebration = False
            if self.fireworks_once:
                self.root.destroy()
            else:
                self.root.withdraw()
                self.schedule_next_weekend_celebration()

        animate_fireworks()

    def draw_weekend_arc_text(self, width: int, height: int) -> None:
        chars = "周末快乐"
        font_size = max(56, min(104, int(width / 16)))
        main_font = tkfont.Font(family="Microsoft YaHei UI", size=font_size, weight="bold")
        arc_radius = max(170, min(width * 0.24, height * 0.3, 330))
        center_x = width / 2
        center_y = height * 0.64
        angles = [136, 104, 76, 44]
        for char, angle_deg in zip(chars, angles):
            radians = math.radians(angle_deg)
            x = center_x + math.cos(radians) * arc_radius
            y = center_y - math.sin(radians) * arc_radius
            text_angle = angle_deg - 90
            for dx, dy in ((4, 4), (-3, 3), (3, -3), (-3, -3)):
                self.create_firework_text(x + dx, y + dy, char, "#111827", main_font, text_angle)
            self.create_firework_text(x, y, char, "#fff7ed", main_font, text_angle)

    def create_firework_text(self, x: float, y: float, text: str, fill: str, text_font: tkfont.Font, angle: float) -> None:
        try:
            self.canvas.create_text(
                x,
                y,
                text=text,
                fill=fill,
                font=text_font,
                angle=angle,
                tags="fireworks",
            )
        except tk.TclError:
            self.canvas.create_text(
                x,
                y,
                text=text,
                fill=fill,
                font=text_font,
                tags="fireworks",
            )

    def close_screensaver(self, _event=None) -> None:
        if datetime.now() < self.activity_enabled_at:
            return
        self.root.destroy()

    def handle_screensaver_motion(self, event) -> None:
        if datetime.now() < self.activity_enabled_at:
            return
        current = (event.x_root, event.y_root)
        if self.mouse_origin is None:
            self.mouse_origin = current
            return
        threshold = max(1, int(self.config.get("screensaver_exit_mouse_pixels", 12)))
        moved = abs(current[0] - self.mouse_origin[0]) + abs(current[1] - self.mouse_origin[1])
        if moved >= threshold:
            self.root.destroy()

    def draw_scene(self, x: float, y: float, text: str, palette: dict) -> None:
        if self.plane_image is not None:
            self.draw_gravity_effect(
                x + self.plane_image_width // 2,
                y,
                self.plane_image_width,
                self.plane_image_height,
            )
            tail_x = x + self.plane_image_width - 18
            self.draw_banner(tail_x, y, text, palette)
            self.draw_image_plane(x, y)
            return

        self.draw_gravity_effect(x + 90, y, 178, 120)
        self.draw_banner(x + 168, y, text, palette)
        self.draw_plane(x, y, palette)

    def flight_width(self) -> int:
        plane_width = self.plane_image_width if self.plane_image is not None else 178
        return plane_width + BANNER_GAP + BANNER_WIDTH + 40

    def draw_image_plane(self, x: float, y: float) -> None:
        self.canvas.create_image(
            x,
            y,
            image=self.plane_image,
            anchor="w",
            tags="flight",
        )

    def draw_gravity_effect(self, center_x: float, center_y: float, plane_width: int, plane_height: int) -> None:
        if not self.config.get("gravity_effect_enabled", True):
            return
        self.draw_gravity_lines(center_x, center_y, plane_width, plane_height)

    def draw_gravity_lines(self, center_x: float, center_y: float, plane_width: int, plane_height: int) -> None:
        effect_speed = max(0.05, min(2.0, float(self.config.get("gravity_effect_speed", 0.45))))
        t = perf_counter() * effect_speed
        colors = ["#b9f2ff", "#7dd3fc", "#fef9c3", "#c4b5fd", "#ffffff"]
        max_rx = plane_width * 0.58
        max_ry = plane_height * 0.55

        for ring in range(7):
            phase = t * 1.7 + ring * 0.72
            ratio = 0.45 + ring * 0.085
            rx = max_rx * ratio + math.sin(phase) * 4
            ry = max_ry * ratio + math.cos(phase * 0.83) * 3
            start = (phase * 56 + ring * 29) % 360
            extent = 86 + ring * 7
            color = colors[ring % len(colors)]
            width = 1 if ring > 3 else 2
            self.canvas.create_arc(
                center_x - rx,
                center_y - ry,
                center_x + rx,
                center_y + ry,
                start=start,
                extent=extent,
                style="arc",
                outline=color,
                width=width,
                tags="flight",
            )
            self.canvas.create_arc(
                center_x - rx * 0.92,
                center_y - ry * 0.92,
                center_x + rx * 0.92,
                center_y + ry * 0.92,
                start=start + 180,
                extent=extent * 0.72,
                style="arc",
                outline="#60a5fa",
                width=1,
                tags="flight",
            )

        for spoke in range(14):
            angle = math.tau * spoke / 14 + t * 1.15
            inner = min(plane_width, plane_height) * 0.18 + math.sin(t * 3 + spoke) * 4
            outer = max_rx * (0.82 + (spoke % 4) * 0.035) + math.cos(t * 2.2 + spoke) * 6
            bend = plane_height * 0.12 * math.sin(t * 2.5 + spoke * 0.9)
            px = -math.sin(angle)
            py = math.cos(angle)
            x1 = center_x + math.cos(angle) * inner
            y1 = center_y + math.sin(angle) * inner * 0.62
            x2 = center_x + math.cos(angle + 0.22) * ((inner + outer) * 0.5) + px * bend
            y2 = center_y + math.sin(angle + 0.22) * ((inner + outer) * 0.31) + py * bend * 0.42
            x3 = center_x + math.cos(angle + 0.45) * outer
            y3 = center_y + math.sin(angle + 0.45) * outer * 0.62
            self.canvas.create_line(
                x1,
                y1,
                x2,
                y2,
                x3,
                y3,
                smooth=True,
                fill="#dbeafe" if spoke % 3 else "#fde68a",
                width=1,
                tags="flight",
            )

        for dot in range(22):
            angle = math.tau * dot / 22 - t * 2.1
            radius = max_rx * (0.48 + (dot % 5) * 0.08) + math.sin(t * 4 + dot) * 4
            x = center_x + math.cos(angle) * radius
            y = center_y + math.sin(angle) * radius * 0.58
            size = 1 + (dot % 3)
            self.canvas.create_oval(
                x - size,
                y - size,
                x + size,
                y + size,
                fill="#fef3c7" if dot % 4 == 0 else "#bfdbfe",
                outline="",
                tags="flight",
            )

    def draw_plane(self, x: int, y: int, palette: dict) -> None:
        body = palette.get("body", "#60a5fa")
        wing = palette.get("wing", "#1d4ed8")
        accent = palette.get("accent", "#fde68a")

        self.canvas.create_polygon(
            x,
            y,
            x + 32,
            y - 18,
            x + 135,
            y - 15,
            x + 170,
            y,
            x + 135,
            y + 15,
            x + 32,
            y + 18,
            fill=body,
            outline="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_polygon(
            x + 64,
            y - 10,
            x + 112,
            y - 68,
            x + 130,
            y - 61,
            x + 106,
            y - 8,
            fill=wing,
            outline="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_polygon(
            x + 70,
            y + 10,
            x + 124,
            y + 57,
            x + 143,
            y + 48,
            x + 108,
            y + 8,
            fill=wing,
            outline="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_polygon(
            x + 136,
            y - 13,
            x + 165,
            y - 54,
            x + 178,
            y - 49,
            x + 164,
            y - 7,
            fill=wing,
            outline="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_oval(
            x + 25,
            y - 10,
            x + 62,
            y + 10,
            fill="#dbeafe",
            outline="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_oval(
            x - 8,
            y - 8,
            x + 8,
            y + 8,
            fill=accent,
            outline="#111827",
            width=2,
            tags="flight",
        )
        for offset in (0, 8, 16):
            self.canvas.create_arc(
                x - 24 - offset,
                y - 22 - offset,
                x + 24 + offset,
                y + 22 + offset,
                start=115,
                extent=130,
                style="arc",
                outline=accent,
                width=2,
                tags="flight",
            )

    def draw_banner(self, x: int, y: int, text: str, palette: dict) -> None:
        banner_width = BANNER_WIDTH
        banner_height = 74
        left = x + 28
        top = y - banner_height // 2
        right = left + banner_width
        bottom = top + banner_height

        self.canvas.create_line(
            x - 8,
            y - 9,
            left,
            top + 12,
            fill="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_line(
            x - 8,
            y + 9,
            left,
            bottom - 12,
            fill="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_rectangle(
            left + 7,
            top + 7,
            right + 7,
            bottom + 7,
            fill="#000000",
            outline="",
            stipple="gray50",
            tags="flight",
        )
        self.canvas.create_rectangle(
            left,
            top,
            right,
            bottom,
            fill="#fff7ed",
            outline="#111827",
            width=3,
            tags="flight",
        )
        self.canvas.create_rectangle(
            left,
            top,
            left + 12,
            bottom,
            fill=palette.get("accent", "#fde68a"),
            outline="#111827",
            width=2,
            tags="flight",
        )
        self.canvas.create_text(
            left + 32,
            y,
            anchor="w",
            text=text,
            fill="#111827",
            font=self.fit_font(text, banner_width - 56, 28, weight="bold"),
            tags="flight",
        )

    @staticmethod
    def fit_font(text: str, max_width: int, start_size: int, weight: str = "normal") -> tkfont.Font:
        size = start_size
        while size > 9:
            candidate = tkfont.Font(family="Microsoft YaHei UI", size=size, weight=weight)
            if candidate.measure(text) <= max_width:
                return candidate
            size -= 1
        return tkfont.Font(family="Microsoft YaHei UI", size=9, weight=weight)


def normalize_windows_screensaver_args(argv: list[str]) -> list[str]:
    normalized = []
    for arg in argv:
        lower = arg.lower()
        if lower == "/s":
            normalized.append("--screensaver")
        elif lower.startswith("/c"):
            normalized.append("--configure")
        elif lower.startswith("/p"):
            normalized.append("--preview")
        else:
            normalized.append(arg)
    return normalized


def show_config_message() -> None:
    message = (
        "Off Work Countdown\n\n"
        f"Config file:\n{DEFAULT_CONFIG_PATH}\n\n"
        "Edit config.json to change work_start_time, off_work_time, and animation settings."
    )
    if sys.platform.startswith("win"):
        ctypes.windll.user32.MessageBoxW(None, message, "Off Work Countdown", 0x40)
    else:
        print(message)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Off work countdown reminder for Windows 11.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="Path to config.json")
    parser.add_argument("--once", action="store_true", help="Show one flight and exit")
    parser.add_argument("--screensaver", action="store_true", help="Run as a full-screen screen saver")
    parser.add_argument("--fireworks", action="store_true", help="Show weekend fireworks once and exit")
    parser.add_argument("--configure", action="store_true", help="Show configuration location")
    parser.add_argument("--preview", action="store_true", help="Screen saver preview mode is not supported")
    return parser.parse_args(normalize_windows_screensaver_args(sys.argv[1:]))


def main() -> None:
    args = parse_args()
    if args.configure:
        show_config_message()
        return
    if args.preview:
        return
    if not args.once and not args.screensaver and not args.fireworks and not claim_single_instance():
        print("Off Work Countdown is already running.", flush=True)
        return
    config = load_config(Path(args.config))
    app = HourlyPlaneReminder(config, once=args.once, screensaver=args.screensaver, fireworks_once=args.fireworks)
    app.start()


if __name__ == "__main__":
    main()
