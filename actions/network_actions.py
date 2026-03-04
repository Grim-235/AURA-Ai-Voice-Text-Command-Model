"""
Network Action Handler

Handles network-related operations:
- Get IP addresses (local and public)
- Check internet connectivity
- WiFi status and control
- List WiFi networks
- Ping hosts
- Basic speed test
"""

import platform
import re
import socket
import subprocess
import time
from typing import Optional

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class NetworkActionHandler:
    """
    Handler for network-related actions.
    
    Provides network information and basic control.
    """
    
    def __init__(self, config):
        self.config = config
        self.platform = platform.system().lower()

    def get_ip_address(self, **kwargs) -> ActionResult:
        """
        Get local and public IP addresses.
        
        Returns:
            ActionResult with local and public IP
        """
        try:
            # Local IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
            except Exception:
                local_ip = "127.0.0.1"
            finally:
                s.close()
            
            # Public IP
            public_ip = "Unknown"
            try:
                import urllib.request
                public_ip = urllib.request.urlopen(
                    'https://api.ipify.org', timeout=5
                ).read().decode('utf-8')
            except Exception:
                try:
                    import urllib.request
                    public_ip = urllib.request.urlopen(
                        'https://ifconfig.me/ip', timeout=5
                    ).read().decode('utf-8').strip()
                except Exception:
                    pass
            
            return ActionResult(
                success=True,
                message=f"Local IP: {local_ip}, Public IP: {public_ip}",
                data={"local_ip": local_ip, "public_ip": public_ip}
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get IP: {e}")

    def check_internet(self, **kwargs) -> ActionResult:
        """
        Check internet connectivity and latency.
        
        Returns:
            ActionResult with connectivity status and latency
        """
        try:
            hosts = ["8.8.8.8", "1.1.1.1", "208.67.222.222"]
            results = []
            
            for host in hosts:
                start = time.time()
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(3)
                    s.connect((host, 53))
                    latency = (time.time() - start) * 1000
                    s.close()
                    results.append({"host": host, "latency_ms": round(latency, 1), "status": "ok"})
                except Exception:
                    results.append({"host": host, "latency_ms": None, "status": "failed"})
            
            connected = any(r["status"] == "ok" for r in results)
            avg_latency = None
            if connected:
                latencies = [r["latency_ms"] for r in results if r["latency_ms"]]
                avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else None
            
            return ActionResult(
                success=True,
                message=f"Internet: {'Connected' if connected else 'Disconnected'}"
                        f"{f', Latency: {avg_latency}ms' if avg_latency else ''}",
                data={
                    "connected": connected,
                    "avg_latency_ms": avg_latency,
                    "details": results
                }
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Connectivity check failed: {e}")

    def wifi_status(self, **kwargs) -> ActionResult:
        """
        Get current WiFi connection status.
        
        Returns:
            ActionResult with WiFi info (SSID, signal, etc.)
        """
        try:
            if self.platform == "windows":
                result = subprocess.run(
                    ['netsh', 'wlan', 'show', 'interfaces'],
                    capture_output=True, text=True, timeout=10
                )
                output = result.stdout
                
                # Parse output
                info = {}
                for line in output.split('\n'):
                    if ':' in line:
                        key, _, value = line.partition(':')
                        key = key.strip().lower()
                        value = value.strip()
                        if 'ssid' in key and 'bssid' not in key:
                            info['ssid'] = value
                        elif 'signal' in key:
                            info['signal'] = value
                        elif 'state' in key:
                            info['state'] = value
                        elif 'radio type' in key:
                            info['radio_type'] = value
                        elif 'band' in key:
                            info['band'] = value
                        elif 'channel' in key:
                            info['channel'] = value
                        elif 'receive rate' in key:
                            info['receive_rate'] = value
                        elif 'transmit rate' in key:
                            info['transmit_rate'] = value
                
                if info.get('ssid'):
                    return ActionResult(
                        success=True,
                        message=f"WiFi: Connected to {info['ssid']} (Signal: {info.get('signal', 'N/A')})",
                        data=info
                    )
                else:
                    return ActionResult(
                        success=True,
                        message="WiFi: Not connected",
                        data={"state": "disconnected"}
                    )
            
            elif self.platform == "darwin":
                result = subprocess.run(
                    ['/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport', '-I'],
                    capture_output=True, text=True
                )
                output = result.stdout
                info = {}
                for line in output.split('\n'):
                    if ':' in line:
                        key, _, value = line.partition(':')
                        info[key.strip()] = value.strip()
                
                return ActionResult(
                    success=True,
                    message=f"WiFi: {info.get('SSID', 'Unknown')}",
                    data=info
                )
            
            else:
                result = subprocess.run(
                    ['nmcli', '-t', 'device', 'wifi', 'show'],
                    capture_output=True, text=True
                )
                return ActionResult(
                    success=True,
                    message=f"WiFi status:\n{result.stdout[:300]}",
                    data={"raw": result.stdout}
                )
                
        except Exception as e:
            return ActionResult(success=False, message=f"Could not get WiFi status: {e}")

    def toggle_wifi(self, enable: Optional[bool] = None, **kwargs) -> ActionResult:
        """
        Enable or disable WiFi.
        
        Args:
            enable: True to enable, False to disable. None to toggle.
        """
        try:
            if self.platform == "windows":
                if enable is None:
                    # Check current state
                    result = subprocess.run(
                        ['netsh', 'wlan', 'show', 'interfaces'],
                        capture_output=True, text=True
                    )
                    is_connected = 'connected' in result.stdout.lower()
                    enable = not is_connected
                
                action = "enable" if enable else "disable"
                # Get adapter name
                result = subprocess.run(
                    ['netsh', 'interface', 'show', 'interface'],
                    capture_output=True, text=True
                )
                # Find WiFi adapter
                adapter_name = "Wi-Fi"
                for line in result.stdout.split('\n'):
                    if 'wireless' in line.lower() or 'wi-fi' in line.lower():
                        parts = line.split()
                        if len(parts) >= 4:
                            adapter_name = parts[-1]
                            break
                
                subprocess.run(
                    ['netsh', 'interface', 'set', 'interface',
                     adapter_name, action],
                    capture_output=True
                )
                return ActionResult(
                    success=True,
                    message=f"WiFi {'enabled' if enable else 'disabled'}"
                )
            
            elif self.platform == "darwin":
                action = "on" if enable else "off"
                subprocess.run(['networksetup', '-setairportpower', 'en0', action])
                return ActionResult(success=True, message=f"WiFi {'enabled' if enable else 'disabled'}")
            
            else:
                action = "on" if enable else "off"
                subprocess.run(['nmcli', 'radio', 'wifi', action])
                return ActionResult(success=True, message=f"WiFi {'enabled' if enable else 'disabled'}")
                
        except Exception as e:
            return ActionResult(success=False, message=f"Could not toggle WiFi: {e}")

    def list_wifi_networks(self, **kwargs) -> ActionResult:
        """
        Scan and list available WiFi networks.
        
        Returns:
            ActionResult with list of available networks
        """
        try:
            if self.platform == "windows":
                result = subprocess.run(
                    ['netsh', 'wlan', 'show', 'networks', 'mode=Bssid'],
                    capture_output=True, text=True, timeout=15
                )
                output = result.stdout
                
                networks = []
                current = {}
                for line in output.split('\n'):
                    line = line.strip()
                    if line.startswith('SSID') and 'BSSID' not in line:
                        if current.get('ssid'):
                            networks.append(current)
                        ssid = line.split(':', 1)[1].strip() if ':' in line else ''
                        current = {"ssid": ssid}
                    elif 'Signal' in line and ':' in line:
                        current['signal'] = line.split(':')[1].strip()
                    elif 'Authentication' in line and ':' in line:
                        current['security'] = line.split(':')[1].strip()
                    elif 'Channel' in line and ':' in line:
                        current['channel'] = line.split(':')[1].strip()
                    elif 'Band' in line and ':' in line:
                        current['band'] = line.split(':')[1].strip()
                
                if current.get('ssid'):
                    networks.append(current)
                
                # Filter out empty SSIDs and sort by signal
                networks = [n for n in networks if n.get('ssid')]
                networks.sort(
                    key=lambda x: int(x.get('signal', '0%').rstrip('%')),
                    reverse=True
                )
                
                return ActionResult(
                    success=True,
                    message=f"Found {len(networks)} WiFi networks",
                    data={"networks": networks}
                )
            
            elif self.platform == "darwin":
                result = subprocess.run(
                    ['/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport', '-s'],
                    capture_output=True, text=True
                )
                return ActionResult(
                    success=True,
                    message=f"Available networks:\n{result.stdout[:500]}",
                    data={"raw": result.stdout}
                )
            
            else:
                result = subprocess.run(
                    ['nmcli', '-t', 'device', 'wifi', 'list'],
                    capture_output=True, text=True
                )
                return ActionResult(
                    success=True,
                    message=f"Available networks:\n{result.stdout[:500]}",
                    data={"raw": result.stdout}
                )
                
        except Exception as e:
            return ActionResult(success=False, message=f"Could not scan networks: {e}")

    def ping(self, host: str, count: int = 4, **kwargs) -> ActionResult:
        """
        Ping a host.
        
        Args:
            host: Hostname or IP address
            count: Number of pings
        """
        try:
            if self.platform == "windows":
                cmd = ['ping', '-n', str(count), host]
            else:
                cmd = ['ping', '-c', str(count), host]
            
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30
            )
            
            output = result.stdout
            success = result.returncode == 0
            
            # Parse average latency
            avg_latency = None
            if self.platform == "windows":
                match = re.search(r'Average = (\d+)ms', output)
                if match:
                    avg_latency = int(match.group(1))
            else:
                match = re.search(r'avg.*= [\d.]+/([\d.]+)/', output)
                if match:
                    avg_latency = float(match.group(1))
            
            return ActionResult(
                success=success,
                message=f"Ping {host}: {'OK' if success else 'Failed'}"
                        f"{f', avg {avg_latency}ms' if avg_latency else ''}",
                data={
                    "host": host,
                    "reachable": success,
                    "avg_latency_ms": avg_latency,
                    "output": output[:500]
                }
            )
        except subprocess.TimeoutExpired:
            return ActionResult(success=False, message=f"Ping {host}: Timed out")
        except Exception as e:
            return ActionResult(success=False, message=f"Ping failed: {e}")

    def speedtest(self, **kwargs) -> ActionResult:
        """
        Run a basic download speed test.
        
        Returns:
            ActionResult with download speed estimate
        """
        try:
            import urllib.request
            
            # Use a known file for speed testing (1MB test file)
            test_url = "http://speedtest.tele2.net/1MB.zip"
            
            start = time.time()
            response = urllib.request.urlopen(test_url, timeout=30)
            data = response.read()
            elapsed = time.time() - start
            
            size_mb = len(data) / (1024 * 1024)
            speed_mbps = (size_mb * 8) / elapsed  # Convert to Mbps
            
            return ActionResult(
                success=True,
                message=f"Download speed: {speed_mbps:.1f} Mbps ({size_mb:.1f} MB in {elapsed:.1f}s)",
                data={
                    "speed_mbps": round(speed_mbps, 2),
                    "size_mb": round(size_mb, 2),
                    "elapsed_s": round(elapsed, 2)
                }
            )
        except Exception as e:
            return ActionResult(success=False, message=f"Speed test failed: {e}")
