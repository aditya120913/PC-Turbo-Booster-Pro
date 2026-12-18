"""Local system helpers. No elevation, network requests, registry writes or forced kills."""
import csv, ctypes, json, os, platform, re, shutil, stat, subprocess, tempfile, time, uuid
from pathlib import Path
import psutil

WINDOWS = os.name == 'nt'
HOME = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'PC Turbo Booster Pro'
TEMP = Path(tempfile.gettempdir()).resolve()
QUARANTINE = HOME / 'Quarantine'
MIN_AGE = 7 * 86400
GUID = re.compile(r'\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b')


def command(args, timeout=10):
    return subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=timeout,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)


def human(n):
    n = float(n)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if abs(n) < 1024 or unit == 'TB': return f'{n:.1f} {unit}'
        n /= 1024


def protected_path(p):
    """Reject symlinks and Windows reparse points along the entire path."""
    p = Path(p)
    for item in (p, *p.parents):
        try:
            s = item.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
                return True
        except FileNotFoundError:
            continue
        except OSError:
            return True
    return False


def within(p, root):
    try: return Path(p).resolve().is_relative_to(Path(root).resolve())
    except (OSError, ValueError): return False


def eligible(p, expected=None):
    p = Path(p)
    try:
        if not within(p, TEMP) or protected_path(p) or within(p, HOME): return False
        s = p.stat()
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or p.suffix.lower() not in ('.tmp', '.temp'):
            return False
        if time.time() - max(s.st_mtime, s.st_ctime) < MIN_AGE: return False
        if expected and (s.st_size != expected['size'] or s.st_mtime_ns != expected['mtime'] or s.st_ino != expected['ino']): return False
        return True
    except OSError: return False


def scan_temp(limit=2000, max_seen=30000):
    rows, seen, limited = [], 0, False
    for folder, dirs, files in os.walk(TEMP, followlinks=False):
        dirs[:] = [d for d in dirs if not protected_path(Path(folder) / d) and not within(Path(folder) / d, HOME)]
        for name in files:
            seen += 1
            if seen > max_seen or len(rows) >= limit:
                limited = True; break
            p = Path(folder) / name
            if p.suffix.lower() not in ('.tmp', '.temp') or not eligible(p): continue
            try:
                s = p.stat(); rows.append({'path': str(p), 'size': s.st_size, 'mtime': s.st_mtime_ns, 'ino': s.st_ino})
            except OSError: pass
        if limited: break
    return sorted(rows, key=lambda r: r['size'], reverse=True), limited


def quarantine(rows):
    if protected_path(QUARANTINE): raise RuntimeError('Quarantine path is not safe.')
    QUARANTINE.mkdir(parents=True, exist_ok=True)
    moved, skipped = 0, 0
    for row in rows:
        p = Path(row['path'])
        if not eligible(p, row): skipped += 1; continue
        folder = QUARANTINE / uuid.uuid4().hex
        try:
            folder.mkdir()
            if protected_path(folder): raise OSError('Unsafe folder')
            (folder / 'record.json').write_text(json.dumps({'path': str(p), 'size': row['size'], 'date': time.time()}), encoding='utf-8')
            # Rename only: never copy/delete across filesystems, never touch active/locked files.
            p.rename(folder / 'payload')
            moved += 1
        except OSError:
            skipped += 1
            if not (folder / 'payload').exists():
                try: (folder / 'record.json').unlink(missing_ok=True); folder.rmdir()
                except OSError: pass
    return moved, skipped


def quarantine_list():
    rows = []
    if not QUARANTINE.is_dir() or protected_path(QUARANTINE): return rows
    for folder in QUARANTINE.iterdir():
        if not re.fullmatch('[a-f0-9]{32}', folder.name) or protected_path(folder): continue
        try:
            if protected_path(folder / 'payload') or protected_path(folder / 'record.json'): continue
            if not (folder / 'payload').is_file(): continue
            data = json.loads((folder / 'record.json').read_text(encoding='utf-8'))
            data['id'] = folder.name; data['size'] = (folder / 'payload').stat().st_size; rows.append(data)
        except (OSError, ValueError, KeyError): pass
    return rows


def recover(ids, purge=False):
    done, skipped = 0, 0
    lookup = {r['id']: r for r in quarantine_list()}
    for key in ids:
        if key not in lookup: skipped += 1; continue
        folder = QUARANTINE / key; payload = folder / 'payload'; dest = Path(lookup[key]['path'])
        try:
            if protected_path(folder) or protected_path(payload): raise OSError('Unsafe payload')
            if purge: payload.unlink()
            else:
                if not within(dest, TEMP) or protected_path(dest) or dest.exists() or not dest.parent.is_dir(): raise OSError('Restore destination unavailable')
                # Windows rename fails if destination exists. On other OS use a no-overwrite hard link.
                if WINDOWS: payload.rename(dest)
                else: os.link(payload, dest); payload.unlink()
            done += 1
            try: (folder / 'record.json').unlink(); folder.rmdir()
            except OSError: pass
        except OSError: skipped += 1
    return done, skipped


def power_active():
    if not WINDOWS: return None, 'Windows only'
    r = command(['powercfg', '/getactivescheme'])
    match = GUID.search(r.stdout)
    return (match.group(0), r.stdout.strip()) if match else (None, r.stderr.strip() or 'Unavailable')


def power_plans():
    if not WINDOWS: return []
    r = command(['powercfg', '/list']); result = []
    for line in r.stdout.splitlines():
        m = GUID.search(line)
        if m: result.append((m.group(0), line[m.end():].strip().rstrip('*').strip()))
    return result


def switch_power(guid):
    if not WINDOWS or not GUID.fullmatch(guid): raise RuntimeError('Invalid or unavailable power plan')
    if guid.lower() not in {g.lower() for g, _ in power_plans()}: raise RuntimeError('Power plan no longer exists')
    r = command(['powercfg', '/setactive', guid])
    if r.returncode: raise RuntimeError(r.stderr.strip() or r.stdout.strip() or 'Windows denied this change.')
    actual, _ = power_active()
    if not actual or actual.lower() != guid.lower(): raise RuntimeError('Could not verify selected plan.')


def startup_items():
    if not WINDOWS: return []
    import winreg
    result = []
    for label, hive in [('Current user', winreg.HKEY_CURRENT_USER), ('All users', winreg.HKEY_LOCAL_MACHINE)]:
        for path in [r'Software\Microsoft\Windows\CurrentVersion\Run', r'Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run', r'Software\Microsoft\Windows\CurrentVersion\RunOnce']:
            try:
                with winreg.OpenKey(hive, path) as k:
                    for i in range(winreg.QueryInfoKey(k)[1]):
                        name, value, _ = winreg.EnumValue(k, i); result.append((name, label + (' / once' if path.endswith('RunOnce') else ''), str(value)))
            except OSError: pass
    for label, root in [('User startup folder', os.getenv('APPDATA')), ('All users startup folder', os.getenv('ProgramData'))]:
        if root:
            p = Path(root) / 'Microsoft/Windows/Start Menu/Programs/Startup'
            try:
                for f in p.iterdir():
                    if f.name.lower() != 'desktop.ini': result.append((f.name, label, str(f)))
            except OSError: pass
    return result


def process_snapshot():
    rows = []
    for p in psutil.process_iter(['pid','name','username','memory_info','create_time'], ad_value=None):
        try:
            a = p.info; mem = a['memory_info']; cpu = p.cpu_percent(None)
            rows.append({'pid': p.pid, 'name': a['name'] or '?', 'user': a['username'] or '', 'ram': mem.rss if mem else 0, 'cpu': cpu, 'created': a['create_time']})
        except (psutil.Error, OSError): pass
    return rows


def close_apps(rows):
    """Ask visible top-level windows of explicitly selected same-user apps to close."""
    if not WINDOWS: return 0, len(rows)
    from ctypes import wintypes
    u = ctypes.WinDLL('user32', use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.IsWindowVisible.argtypes = [wintypes.HWND]; u.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]; u.GetWindow.restype = wintypes.HWND
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]; u.PostMessageW.restype = wintypes.BOOL
    me = psutil.Process().username().casefold()
    blocked = {'explorer.exe','dwm.exe','taskmgr.exe','winlogon.exe','csrss.exe','services.exe','lsass.exe','svchost.exe','system','registry','smss.exe','wininit.exe','securityhealthsystray.exe','msmpeng.exe','sihost.exe','ctfmon.exe','fontdrvhost.exe','audiodg.exe','searchhost.exe','startmenuexperiencehost.exe','shellexperiencehost.exe','applicationframehost.exe','runtimebroker.exe','python.exe','pythonw.exe','powershell.exe','cmd.exe','windowsterminal.exe','pc turbo booster pro.exe','pcturboboosterpro.exe'}
    allowed = {}
    for r in rows:
        try:
            p = psutil.Process(r['pid']); name = p.name().casefold()
            if p.pid <= 4 or p.pid == os.getpid() or name in blocked or not r['created'] or abs(p.create_time()-r['created']) > .01 or p.username().casefold() != me: continue
            exe = p.exe(); systemroot = os.environ.get('SystemRoot', r'C:\Windows')
            if within(exe, systemroot): continue
            allowed[p.pid] = r['created']
        except (psutil.Error, OSError): pass
    sent = set()
    @callback
    def visit(hwnd, _):
        pid = wintypes.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in allowed and u.IsWindowVisible(hwnd) and not u.GetWindow(hwnd, 4):
            try:
                if abs(psutil.Process(pid.value).create_time() - allowed[pid.value]) <= .01 and u.PostMessageW(hwnd, 0x0010, 0, 0): sent.add(pid.value)
            except (psutil.Error, OSError): pass
        return True
    u.EnumWindows(visit, 0)
    return len(sent), len(rows)-len(sent)


def gpu_info():
    """NVIDIA readings where available; Windows WMI otherwise, explicitly approximate."""
    exe = shutil.which('nvidia-smi')
    if not exe and WINDOWS:
        p = Path(os.getenv('ProgramFiles', r'C:\Program Files')) / 'NVIDIA Corporation/NVSMI/nvidia-smi.exe'
        if p.is_file(): exe = str(p)
    if exe:
        try:
            r = command([exe, '--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'], 5)
            if not r.returncode:
                lines = []
                for row in csv.reader(r.stdout.splitlines()):
                    if len(row) == 5: lines.append(f'{row[0].strip()} | load {row[1].strip()}% | {row[2].strip()} °C | VRAM {row[3].strip()}/{row[4].strip()} MiB')
                if lines: return '\n'.join(lines)
        except (OSError, subprocess.TimeoutExpired): pass
    if WINDOWS:
        try:
            script = "$g=Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue; $g | ForEach-Object { $_.Name }; $e=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -ErrorAction SilentlyContinue; if($e){$m=($e | Measure-Object UtilizationPercentage -Maximum).Maximum; 'Busiest GPU engine (approx): '+$m+'%'}"
            r = command(['powershell.exe','-NoProfile','-NonInteractive','-Command',script], 9)
            if r.stdout.strip(): return r.stdout.strip() + '\nGPU temperature / VRAM: not available via this provider.'
        except (OSError, subprocess.TimeoutExpired): pass
    return 'GPU readings unavailable. Use the hardware vendor utility or HWiNFO.'


def sensor_csv(path):
    """Read the last complete HWiNFO CSV record, including CPU/GPU temperature columns."""
    last = None
    for enc in ('utf-8-sig', 'cp1252'):
        try:
            with open(path, encoding=enc, newline='') as f:
                sample = f.read(8192); f.seek(0)
                try: dialect = csv.Sniffer().sniff(sample, delimiters=',;\t')
                except csv.Error: dialect = csv.excel
                reader = csv.reader(f, dialect); header = next(reader, [])
                for row in reader:
                    if len(row) == len(header): last = row
            break
        except UnicodeDecodeError: last = None; continue
    if not last: return []
    output = []
    for i, h in enumerate(header):
        if re.search(r'(cpu|gpu|core|package|junction|hot spot|tctl|tdie)', h, re.I) and re.search(r'(temp|°C|\[C\]|\[F\]|°F)', h, re.I): output.append((h, last[i]))
    return output
