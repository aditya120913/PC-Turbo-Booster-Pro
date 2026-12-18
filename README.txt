PC TURBO BOOSTER PRO 1.0 — Windows 10 / 11
==========================================
This is a Python desktop application source package, not a precompiled EXE.

INSTALL / RUN
1. Extract the entire ZIP into a regular folder you own.
2. Install Python 3.10 or newer from https://www.python.org/downloads/windows/
   with the Python launcher and Tcl/Tk support. No administrator is required
   for the app. If Python is already installed, skip this step.
3. Double-click Setup_and_Run.cmd. First-time installation asks permission
   to download dependencies from PyPI into a local .venv folder.
4. Use the dashboard and sidebar. The application itself works offline.
5. Optional: close the app and run Build_EXE.cmd to build a Windows executable
   under dist\PC-Turbo-Booster-Pro.exe. This requires internet for PyInstaller.
   The resulting executable is unsigned; do not bypass security warnings.

WHAT WORKS
Dashboard: CPU and memory history, reported clock, system-drive usage, network
and disk throughput, CSV export (last 2 hours at a 2-second sampling interval).
Smart Boost: identifies resource-heavy processes; no fake free-memory claims.
Processes: sort and filter running processes; on Windows only, send a normal
close request to explicitly selected same-user desktop applications. Save work
first; apps may refuse or prompt. No force termination. Protected processes,
Windows-directory executables and background apps without windows are skipped.
Gaming: session CPU/RAM tracking with average and peak; opens Windows Game Mode
and Graphics Settings. No FPS measurement, no service disabling.
Cleanup: scans only .tmp/.temp files within the user temporary directory, at
least seven days old based on timestamps. Skips reparse points, linked files,
recent/changed/locked files when detectable. Preview is bounded. Quarantine is
reversible; permanent deletion is a separate confirmed action. Quarantine does
not free space until files are purged. Restore never intentionally overwrites
existing files. Some old temporary files may still be useful; review first.
Startup: read-only inventory of common Run/RunOnce keys and Startup folders;
use Windows Startup Apps Settings to manage actual enabled status.
Power: selects an existing Windows plan only after confirmation. Can restore
the previous plan during this app session; if app is closed without restoring,
use Windows power settings. Balanced is recommended when diagnosing heat.
Hardware: battery status, CPU core counts, RAM and storage; optional NVIDIA
SMI GPU readings, Windows WMI GPU name / busiest engine estimate as fallback.
CPU/GPU temperatures from HWiNFO CSV may be imported (last complete record).
No guessed CPU temperatures. Driver/provider differences can limit readings.
Settings: scheduled read-only analysis while the app is open; shortcuts to
Storage Sense and Windows Update. No persistent background service.

PRIVACY AND LIMITATIONS
No network calls by the app, no registry writes, no security changes, no
administrator elevation, no voltage or BIOS changes, no overclocking.
No guaranteed FPS, RAM or clock improvement. Windows memory cache is useful.
CPU clock readings depend on Windows and drivers and may not reflect actual
per-core effective clocks. If the laptop is overheating or throttling, use
hardware diagnostics and professional repair rather than forcing clocks.

TEST STATUS
Source syntax and portable behavior were checked in a Linux environment. The
Windows-specific APIs and Windows EXE build must still be tested on Windows.
The package includes all application source and local setup/build scripts.
