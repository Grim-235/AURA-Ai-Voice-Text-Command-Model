"""
System Action Handler

Controls system-level operations:
- Application management (open, close, list)
- System settings (volume, brightness)
- Power management (shutdown, restart, sleep)
- Screenshots
- Shell command execution
"""

import os
import platform
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional

import psutil
import pyautogui
from rich.console import Console

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)
console = Console()


class SystemActionHandler:
    """
    Handler for system-level actions.
    
    Cross-platform support for Windows, macOS, and Linux.
    """
    
    def __init__(self, config):
        self.config = config
        self.platform = platform.system().lower()
        
        # Application name mappings
        self._app_mappings = self._build_app_mappings()
    
    def _build_app_mappings(self) -> Dict[str, List[str]]:
        """Build platform-specific application name mappings."""
        mappings = {
            # ---- Browsers ----
            "chrome": {
                "windows": ["chrome.exe", "google chrome"],
                "darwin": ["Google Chrome"],
                "linux": ["google-chrome", "chrome", "chromium"]
            },
            "google chrome": {
                "windows": ["chrome.exe", "google chrome"],
                "darwin": ["Google Chrome"],
                "linux": ["google-chrome"]
            },
            "firefox": {
                "windows": ["firefox.exe"],
                "darwin": ["Firefox"],
                "linux": ["firefox"]
            },
            "edge": {
                "windows": ["msedge.exe", "microsoft edge"],
                "darwin": ["Microsoft Edge"],
                "linux": ["microsoft-edge"]
            },
            "microsoft edge": {
                "windows": ["msedge.exe", "microsoft edge"],
                "darwin": ["Microsoft Edge"],
                "linux": ["microsoft-edge"]
            },
            "brave": {
                "windows": ["brave.exe"],
                "darwin": ["Brave Browser"],
                "linux": ["brave-browser"]
            },
            "opera": {
                "windows": ["opera.exe"],
                "darwin": ["Opera"],
                "linux": ["opera"]
            },
            "safari": {
                "darwin": ["Safari"],
            },
            # ---- Code Editors / IDEs ----
            "code": {
                "windows": ["code.exe", "visual studio code"],
                "darwin": ["Visual Studio Code"],
                "linux": ["code"]
            },
            "vscode": {
                "windows": ["code.exe", "visual studio code"],
                "darwin": ["Visual Studio Code"],
                "linux": ["code"]
            },
            "visual studio code": {
                "windows": ["code.exe", "visual studio code"],
                "darwin": ["Visual Studio Code"],
                "linux": ["code"]
            },
            "sublime": {
                "windows": ["sublime_text.exe", "Sublime Text"],
                "darwin": ["Sublime Text"],
                "linux": ["subl"]
            },
            "pycharm": {
                "windows": ["pycharm64.exe"],
                "darwin": ["PyCharm"],
                "linux": ["pycharm"]
            },
            "intellij": {
                "windows": ["idea64.exe"],
                "darwin": ["IntelliJ IDEA"],
                "linux": ["idea"]
            },
            # ---- Terminal / Shell ----
            "terminal": {
                "windows": ["wt.exe", "WindowsTerminal.exe", "cmd.exe"],
                "darwin": ["Terminal", "iTerm"],
                "linux": ["gnome-terminal", "konsole", "xterm", "terminator"]
            },
            "cmd": {
                "windows": ["cmd.exe"],
            },
            "powershell": {
                "windows": ["powershell.exe", "pwsh.exe"],
            },
            "windows terminal": {
                "windows": ["wt.exe", "WindowsTerminal.exe"],
            },
            "git bash": {
                "windows": ["git-bash.exe"],
            },
            # ---- File Manager ----
            "explorer": {
                "windows": ["explorer.exe"],
                "darwin": ["Finder"],
                "linux": ["nautilus", "dolphin", "thunar"]
            },
            "file explorer": {
                "windows": ["explorer.exe"],
                "darwin": ["Finder"],
                "linux": ["nautilus"]
            },
            "finder": {
                "darwin": ["Finder"],
            },
            # ---- Microsoft Office ----
            "word": {
                "windows": ["WINWORD.EXE", "Microsoft Word"],
                "darwin": ["Microsoft Word"],
            },
            "excel": {
                "windows": ["EXCEL.EXE", "Microsoft Excel"],
                "darwin": ["Microsoft Excel"],
            },
            "powerpoint": {
                "windows": ["POWERPNT.EXE", "Microsoft PowerPoint"],
                "darwin": ["Microsoft PowerPoint"],
            },
            "outlook": {
                "windows": ["OUTLOOK.EXE", "Microsoft Outlook"],
                "darwin": ["Microsoft Outlook"],
            },
            "onenote": {
                "windows": ["ONENOTE.EXE"],
            },
            "teams": {
                "windows": ["ms-teams.exe", "Teams.exe", "msteams.exe"],
                "darwin": ["Microsoft Teams"],
                "linux": ["teams"]
            },
            "microsoft teams": {
                "windows": ["ms-teams.exe", "Teams.exe", "msteams.exe"],
                "darwin": ["Microsoft Teams"],
            },
            # ---- Communication ----
            "spotify": {
                "windows": ["Spotify.exe"],
                "darwin": ["Spotify"],
                "linux": ["spotify"]
            },
            "discord": {
                "windows": ["Discord.exe", "DiscordPTB.exe"],
                "darwin": ["Discord"],
                "linux": ["discord"]
            },
            "slack": {
                "windows": ["slack.exe"],
                "darwin": ["Slack"],
                "linux": ["slack"]
            },
            "telegram": {
                "windows": ["Telegram.exe"],
                "darwin": ["Telegram"],
                "linux": ["telegram-desktop"]
            },
            "whatsapp": {
                "windows": ["WhatsApp.exe"],
                "darwin": ["WhatsApp"],
            },
            "zoom": {
                "windows": ["Zoom.exe"],
                "darwin": ["zoom.us"],
                "linux": ["zoom"]
            },
            "skype": {
                "windows": ["Skype.exe"],
                "darwin": ["Skype"],
                "linux": ["skypeforlinux"]
            },
            # ---- Media ----
            "vlc": {
                "windows": ["vlc.exe"],
                "darwin": ["VLC"],
                "linux": ["vlc"]
            },
            "media player": {
                "windows": ["wmplayer.exe", "Microsoft.Media.Player"],
            },
            "photos": {
                "windows": ["Microsoft.Photos.exe"],
                "darwin": ["Photos"],
            },
            "movies": {
                "windows": ["Microsoft.ZuneVideo"],
            },
            # ---- System Utilities ----
            "notepad": {
                "windows": ["notepad.exe"],
                "darwin": ["TextEdit"],
                "linux": ["gedit", "mousepad", "leafpad"]
            },
            "notepad++": {
                "windows": ["notepad++.exe"],
            },
            "calculator": {
                "windows": ["calc.exe", "Calculator.exe"],
                "darwin": ["Calculator"],
                "linux": ["gnome-calculator", "kcalc"]
            },
            "paint": {
                "windows": ["mspaint.exe"],
            },
            "snipping tool": {
                "windows": ["SnippingTool.exe"],
            },
            "task manager": {
                "windows": ["taskmgr.exe"],
            },
            "control panel": {
                "windows": ["control.exe"],
            },
            "settings": {
                "windows": ["ms-settings:"],
            },
            "device manager": {
                "windows": ["devmgmt.msc"],
            },
            "command prompt": {
                "windows": ["cmd.exe"],
            },
            "registry editor": {
                "windows": ["regedit.exe"],
            },
            "disk management": {
                "windows": ["diskmgmt.msc"],
            },
            "system information": {
                "windows": ["msinfo32.exe"],
            },
            "remote desktop": {
                "windows": ["mstsc.exe"],
            },
            # ---- Creative / Gaming ----
            "obs": {
                "windows": ["obs64.exe", "obs-studio"],
                "darwin": ["OBS"],
                "linux": ["obs"]
            },
            "obs studio": {
                "windows": ["obs64.exe", "obs-studio"],
            },
            "steam": {
                "windows": ["steam.exe"],
                "darwin": ["Steam"],
                "linux": ["steam"]
            },
            "epic games": {
                "windows": ["EpicGamesLauncher.exe"],
            },
            "photoshop": {
                "windows": ["Photoshop.exe"],
                "darwin": ["Adobe Photoshop"],
            },
            "premiere": {
                "windows": ["Adobe Premiere Pro.exe"],
                "darwin": ["Adobe Premiere Pro"],
            },
            "gimp": {
                "windows": ["gimp-2.10.exe", "gimp.exe"],
                "darwin": ["GIMP"],
                "linux": ["gimp"]
            },
            "audacity": {
                "windows": ["Audacity.exe"],
                "darwin": ["Audacity"],
                "linux": ["audacity"]
            },
            "blender": {
                "windows": ["blender.exe"],
                "darwin": ["Blender"],
                "linux": ["blender"]
            },
            # ---- Misc ----
            "7zip": {
                "windows": ["7zFM.exe"],
            },
            "winrar": {
                "windows": ["WinRAR.exe"],
            },
            "everything": {
                "windows": ["Everything.exe"],
            },
        }
        return mappings

    def detect_installed_apps(self, query: str = "", **kwargs) -> ActionResult:
        """
        Detect installed applications by scanning Start Menu and Program Files.
        
        Args:
            query: Optional search filter
        
        Returns:
            ActionResult with list of installed apps
        """
        try:
            apps = []
            
            if self.platform == "windows":
                import glob
                
                # Scan Start Menu shortcuts
                search_dirs = [
                    os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
                    os.path.expandvars(r"%AppData%\Microsoft\Windows\Start Menu\Programs"),
                ]
                
                for search_dir in search_dirs:
                    for lnk in glob.glob(os.path.join(search_dir, "**", "*.lnk"), recursive=True):
                        name = os.path.splitext(os.path.basename(lnk))[0]
                        if query and query.lower() not in name.lower():
                            continue
                        apps.append({"name": name, "path": lnk})
                
                # Deduplicate by name
                seen = set()
                unique_apps = []
                for app in apps:
                    if app["name"].lower() not in seen:
                        seen.add(app["name"].lower())
                        unique_apps.append(app)
                apps = sorted(unique_apps, key=lambda x: x["name"].lower())
            
            return ActionResult(
                success=True,
                message=f"Found {len(apps)} installed applications" + (f" matching '{query}'" if query else ""),
                data={"apps": apps[:50]}  # Limit to 50
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not detect apps: {e}")

    def empty_recycle_bin(self, **kwargs) -> ActionResult:
        """Empty the Recycle Bin."""
        try:
            if self.platform == "windows":
                import ctypes
                ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x07)
                return ActionResult(success=True, message="Recycle Bin emptied")
            elif self.platform == "darwin":
                subprocess.run(["osascript", "-e", 'tell app "Finder" to empty trash'], capture_output=True)
                return ActionResult(success=True, message="Trash emptied")
            else:
                trash_path = os.path.expanduser("~/.local/share/Trash/files")
                import shutil
                shutil.rmtree(trash_path, ignore_errors=True)
                os.makedirs(trash_path, exist_ok=True)
                return ActionResult(success=True, message="Trash emptied")
        except Exception as e:
            return ActionResult(success=False, message=f"Could not empty recycle bin: {e}")

    def get_battery_status(self, **kwargs) -> ActionResult:
        """Get battery percentage and charging status."""
        try:
            battery = psutil.sensors_battery()
            if battery is None:
                return ActionResult(success=True, message="No battery detected (desktop PC)")
            
            status = "Charging" if battery.power_plugged else "Discharging"
            time_left = ""
            if battery.secsleft > 0 and not battery.power_plugged:
                mins = battery.secsleft // 60
                hours = mins // 60
                mins = mins % 60
                time_left = f", {hours}h {mins}m remaining"
            
            return ActionResult(
                success=True,
                message=f"Battery: {battery.percent}% ({status}{time_left})",
                data={
                    "percent": battery.percent,
                    "plugged": battery.power_plugged,
                    "seconds_left": battery.secsleft if battery.secsleft > 0 else None
                }
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get battery status: {e}")

    def get_disk_info(self, **kwargs) -> ActionResult:
        """Get detailed disk partition info."""
        try:
            partitions = psutil.disk_partitions()
            disks = []
            for p in partitions:
                try:
                    usage = psutil.disk_usage(p.mountpoint)
                    disks.append({
                        "device": p.device,
                        "mountpoint": p.mountpoint,
                        "fstype": p.fstype,
                        "total_gb": round(usage.total / (1024**3), 1),
                        "used_gb": round(usage.used / (1024**3), 1),
                        "free_gb": round(usage.free / (1024**3), 1),
                        "percent": usage.percent
                    })
                except PermissionError:
                    continue
            
            summary = ", ".join([f"{d['device']} {d['free_gb']}GB free ({d['percent']}% used)" for d in disks])
            
            return ActionResult(
                success=True,
                message=f"Disks: {summary}",
                data={"partitions": disks}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get disk info: {e}")
    
    def open_application(self, target: str, **kwargs) -> ActionResult:
        """
        Open an application by name.
        
        Args:
            target: Application name or path
            
        Returns:
            ActionResult
        """
        try:
            target_lower = target.lower().strip()
            
            # Check if it's a known app
            if target_lower in self._app_mappings:
                app_names = self._app_mappings[target_lower].get(self.platform, [target])
            else:
                app_names = [target]
            
            # Try to open the application
            for app_name in app_names:
                if self._try_open_app(app_name):
                    logger.info(f"Opened application: {app_name}")
                    return ActionResult(
                        success=True,
                        message=f"Opened {target}",
                        data={"application": app_name}
                    )
            
            # Fallback: try to open as if it's a command
            subprocess.Popen(target, shell=True, 
                           stdout=subprocess.DEVNULL, 
                           stderr=subprocess.DEVNULL)
            
            return ActionResult(
                success=True,
                message=f"Launched {target}",
                data={"application": target}
            )
            
        except Exception as e:
            logger.error(f"Failed to open application {target}: {e}")
            return ActionResult(
                success=False,
                message=f"Could not open {target}: {str(e)}"
            )
    
    def _try_open_app(self, app_name: str) -> bool:
        """Try to open an application by name."""
        try:
            if self.platform == "windows":
                # Try using start command
                subprocess.Popen(f'start "" "{app_name}"', shell=True,
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
                return True
                
            elif self.platform == "darwin":
                subprocess.Popen(["open", "-a", app_name],
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
                return True
                
            else:  # Linux
                subprocess.Popen([app_name],
                               stdout=subprocess.DEVNULL, 
                               stderr=subprocess.DEVNULL)
                return True
                
        except Exception:
            return False
    
    def close_application(self, target: str, force: bool = False, **kwargs) -> ActionResult:
        """
        Close an application by name.
        
        Args:
            target: Application name
            force: If True, force kill the process
            
        Returns:
            ActionResult
        """
        try:
            target_lower = target.lower().strip()
            closed = []
            
            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                try:
                    proc_name = proc.info['name'] or ""
                    proc_exe = proc.info['exe'] or ""
                    
                    if target_lower in proc_name.lower() or target_lower in proc_exe.lower():
                        if force:
                            proc.kill()
                        else:
                            proc.terminate()
                        closed.append(proc_name)
                        
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            if closed:
                return ActionResult(
                    success=True,
                    message=f"Closed {target}",
                    data={"closed_processes": closed}
                )
            else:
                return ActionResult(
                    success=False,
                    message=f"Could not find running application: {target}"
                )
                
        except Exception as e:
            logger.error(f"Failed to close application {target}: {e}")
            return ActionResult(
                success=False,
                message=f"Error closing {target}: {str(e)}"
            )
    
    def list_applications(self, **kwargs) -> ActionResult:
        """
        List running applications.
        
        Returns:
            ActionResult with list of applications
        """
        try:
            apps = []
            for proc in psutil.process_iter(['pid', 'name', 'memory_percent']):
                try:
                    pinfo = proc.info
                    if pinfo['name'] and not pinfo['name'].startswith('['):
                        apps.append({
                            "pid": pinfo['pid'],
                            "name": pinfo['name'],
                            "memory": f"{pinfo.get('memory_percent', 0):.1f}%"
                        })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # Sort by memory usage
            apps.sort(key=lambda x: float(x['memory'].rstrip('%')), reverse=True)
            
            return ActionResult(
                success=True,
                message=f"Found {len(apps)} running processes",
                data={"applications": apps[:20]}  # Top 20 by memory
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Error listing applications: {str(e)}"
            )
    
    def set_volume(self, level: int, **kwargs) -> ActionResult:
        """
        Set system volume level.
        
        Args:
            level: Volume level (0-100)
            
        Returns:
            ActionResult
        """
        try:
            level = max(0, min(100, int(level)))
            
            if self.platform == "windows":
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                volume.SetMasterVolumeLevelScalar(level / 100, None)
                
            elif self.platform == "darwin":
                subprocess.run(["osascript", "-e", f"set volume output volume {level}"])
                
            else:  # Linux
                subprocess.run(["amixer", "set", "Master", f"{level}%"],
                             capture_output=True)
            
            return ActionResult(
                success=True,
                message=f"Volume set to {level}%",
                data={"volume": level}
            )
            
        except Exception as e:
            logger.error(f"Failed to set volume: {e}")
            return ActionResult(
                success=False,
                message=f"Could not set volume: {str(e)}"
            )
    
    def set_brightness(self, level: int, **kwargs) -> ActionResult:
        """
        Set screen brightness.
        
        Args:
            level: Brightness level (0-100)
            
        Returns:
            ActionResult
        """
        try:
            level = max(0, min(100, int(level)))
            
            if self.platform == "windows":
                try:
                    import screen_brightness_control as sbc
                    sbc.set_brightness(level)
                except ImportError:
                    return ActionResult(
                        success=False,
                        message="Brightness control requires 'screen-brightness-control' package"
                    )
                    
            elif self.platform == "darwin":
                subprocess.run(["brightness", str(level / 100)])
                
            else:  # Linux
                subprocess.run(["brightnessctl", "set", f"{level}%"],
                             capture_output=True)
            
            return ActionResult(
                success=True,
                message=f"Brightness set to {level}%",
                data={"brightness": level}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not set brightness: {str(e)}"
            )
    
    def system_shutdown(self, delay: int = 0, **kwargs) -> ActionResult:
        """Shutdown the system."""
        try:
            if delay > 0:
                time.sleep(delay)
            
            if self.platform == "windows":
                subprocess.Popen("shutdown /s /t 0", shell=True)
            elif self.platform == "darwin":
                subprocess.Popen("osascript -e 'tell app \"System Events\" to shut down'", shell=True)
            else:
                subprocess.Popen("shutdown -h now", shell=True)
            
            return ActionResult(success=True, message="Shutting down system")
            
        except Exception as e:
            return ActionResult(success=False, message=str(e))
    
    def system_restart(self, delay: int = 0, **kwargs) -> ActionResult:
        """Restart the system."""
        try:
            if delay > 0:
                time.sleep(delay)
            
            if self.platform == "windows":
                subprocess.Popen("shutdown /r /t 0", shell=True)
            elif self.platform == "darwin":
                subprocess.Popen("osascript -e 'tell app \"System Events\" to restart'", shell=True)
            else:
                subprocess.Popen("reboot", shell=True)
            
            return ActionResult(success=True, message="Restarting system")
            
        except Exception as e:
            return ActionResult(success=False, message=str(e))
    
    def system_sleep(self, **kwargs) -> ActionResult:
        """Put system to sleep."""
        try:
            if self.platform == "windows":
                subprocess.Popen("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
            elif self.platform == "darwin":
                subprocess.Popen("osascript -e 'tell app \"System Events\" to sleep'", shell=True)
            else:
                subprocess.Popen("systemctl suspend", shell=True)
            
            return ActionResult(success=True, message="Putting system to sleep")
            
        except Exception as e:
            return ActionResult(success=False, message=str(e))
    
    def take_screenshot(self, save_path: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Take a screenshot.
        
        Args:
            save_path: Path to save screenshot (optional)
            
        Returns:
            ActionResult
        """
        try:
            screenshot = pyautogui.screenshot()
            
            if save_path:
                path = Path(save_path).expanduser()
            else:
                # Default to Desktop with timestamp
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                desktop = Path.home() / "Desktop"
                path = desktop / f"screenshot_{timestamp}.png"
            
            path.parent.mkdir(parents=True, exist_ok=True)
            screenshot.save(path)
            
            return ActionResult(
                success=True,
                message=f"Screenshot saved to {path}",
                data={"path": str(path)}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Failed to take screenshot: {str(e)}"
            )
    
    def execute_shell(self, command: str, **kwargs) -> ActionResult:
        """
        Execute a shell command.
        
        Args:
            command: Shell command to execute
            
        Returns:
            ActionResult
        """
        try:
            # Security check
            blocked_patterns = ['rm -rf /', 'format', 'del /f /s /q c:', 'rd /s /q c:']
            if any(pattern in command.lower() for pattern in blocked_patterns):
                return ActionResult(
                    success=False,
                    message="Command blocked for security reasons"
                )
            
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            output = result.stdout if result.returncode == 0 else result.stderr
            
            return ActionResult(
                success=result.returncode == 0,
                message=output[:500] if output else "Command executed",
                data={
                    "returncode": result.returncode,
                    "output": output
                }
            )
            
        except subprocess.TimeoutExpired:
            return ActionResult(
                success=False,
                message="Command timed out after 60 seconds"
            )
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Command failed: {str(e)}"
            )
    
    def get_system_info(self, **kwargs) -> ActionResult:
        """
        Get system information.
        
        Returns:
            ActionResult with system info
        """
        try:
            info = {
                "platform": platform.system(),
                "platform_version": platform.version(),
                "architecture": platform.architecture()[0],
                "processor": platform.processor(),
                "hostname": platform.node(),
                "cpu_count": psutil.cpu_count(),
                "memory_total": f"{psutil.virtual_memory().total / (1024**3):.1f} GB",
                "memory_available": f"{psutil.virtual_memory().available / (1024**3):.1f} GB",
                "disk_usage": f"{psutil.disk_usage('/').percent}%",
                "boot_time": time.strftime("%Y-%m-%d %H:%M:%S", 
                                          time.localtime(psutil.boot_time()))
            }
            
            return ActionResult(
                success=True,
                message=f"System: {info['platform']} {info['architecture']}, "
                       f"{info['memory_total']} RAM, CPU: {info['cpu_count']} cores",
                data=info
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Error getting system info: {str(e)}"
            )