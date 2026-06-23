# Off Work Countdown

一个 Windows 11 本地下班计时器：每小时让飞机从屏幕右侧飞到左侧，后面拉横幅提示当前时间、午餐提醒，以及距离上班或下班还有多久。


## 预览视频

<video width="1169" controls src="https://github.com/user-attachments/assets/c822f785-c6c9-4062-a77a-b939311bd57c"></video>


## 运行方式

Windows 上先安装 Python 3，并勾选 `Add python.exe to PATH`。

在 Windows 里双击这些 `.bat`：

### 日常运行

- `preview_once.bat`：只飞一次，测试效果。
- `run_background.bat`：后台运行，推荐日常用。
- `stop_reminder.bat`：停止后台程序。
- `run.bat`：调试运行，会显示黑色命令行窗口和下一次飞行时间。

### 开机自启动

- `install_startup.bat`：安装开机自启动。
- `uninstall_startup.bat`：取消开机自启动。

### 屏幕保护程序

- `test_screensaver.bat`：先测试屏保模式。
- `install_screensaver.bat`：安装为 Windows 屏幕保护程序。第一次安装会自动用 PyInstaller 打包出 `OffWorkCountdown.scr`。
- `uninstall_screensaver.bat`：卸载屏保。

安装后默认 5 分钟无操作启动屏保。你也可以在 Windows 的屏幕保护程序设置里改等待时间。

### 周五烟花测试

- `test_weekend_fireworks.bat`：立刻测试一次周五下班烟花效果。

正式运行 `run_background.bat` 时，程序会在每周五 `off_work_time` 自动在屏幕上显示 5 秒全屏烟花，并用弧形四个大字显示“周末快乐”。

程序默认只在 `work_start_time` 到 `off_work_time` 之间提醒，并且会在 `lunch_time` 显示“到点吃饭”、在 `off_work_time` 显示“到点下班”。非工作时间不会飞，也不会显示“已经下班多久”。如果启动时不在工作时间，会在后台等到下一个上班时间。

## 修改上下班时间

编辑 `config.json`：

```json
{
  "work_start_time": "09:00",
  "lunch_time": "12:00",
  "off_work_time": "18:00",
  "work_hours_only": true
}
```

例如 09:30 上班、19:30 下班就改成：

```json
{
  "work_start_time": "09:30",
  "lunch_time": "12:30",
  "off_work_time": "19:30",
  "work_hours_only": true
}
```

## 常用配置

- `work_start_time`: 上班时间，格式 `HH:MM`。
- `lunch_time`: 午餐提醒时间，格式 `HH:MM`。
- `off_work_time`: 下班时间，格式 `HH:MM`。
- `work_hours_only`: `true` 表示非工作时间不提醒；默认开启。
- `show_on_startup`: 启动后是否先飞一次。
- `align_to_hour`: `true` 表示按整点触发，例如 10:00、11:00、12:00。
- `interval_minutes`: 当 `align_to_hour` 为 `false` 时使用，表示每隔多少分钟飞一次。
- `animation_seconds`: 飞完整个屏幕的秒数。
- `animation_fps`: 动画目标帧率，默认 90，用来减少运动抖动。
- `bob_amplitude`: 飞机上下摆动幅度，默认 3；调低会更稳、更不晃眼。
- `gravity_effect_speed`: 线条扰动自身动画速度，默认 0.45；调低会减少闪烁感。
- `vertical_position`: 飞行高度，`0.28` 表示屏幕高度的 28%。
- `screensaver_loop_delay_seconds`: 屏保模式下一次飞完后隔几秒再飞。
- `screensaver_exit_mouse_pixels`: 屏保模式下鼠标移动多少像素后退出。
- `lunch_reminder_enabled`: 是否在 `lunch_time` 显示午餐提醒。
- `off_work_reminder_enabled`: 是否在 `off_work_time` 显示下班提醒。
- `weekend_fireworks_enabled`: 周五下班点是否在屏幕上显示烟花庆祝周末。
- `weekend_fireworks_seconds`: 周五下班烟花持续秒数，默认 5 秒。
- `gravity_effect_enabled`: 飞机周围是否显示线条扰动效果。

## 替换飞机图片

如果以后要换飞机，把处理好的透明 PNG 直接覆盖为 `plane_cutout.png`。主程序会优先使用 `plane_cutout.png`，找不到时才使用手绘飞机。
