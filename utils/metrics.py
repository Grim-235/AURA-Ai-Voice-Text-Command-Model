"""
Performance metrics and monitoring for AURA.

Tracks execution times and system performance.
"""

import time
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from rich.console import Console
from rich.table import Table

console = Console()


@dataclass
class Metric:
    """Single metric measurement."""
    name: str
    value: float
    timestamp: float
    metadata: Dict = field(default_factory=dict)


@dataclass
class MetricStats:
    """Statistics for a metric."""
    count: int = 0
    total: float = 0.0
    min: float = float('inf')
    max: float = 0.0
    
    @property
    def avg(self) -> float:
        return self.total / self.count if self.count > 0 else 0.0
    
    def add(self, value: float):
        self.count += 1
        self.total += value
        self.min = min(self.min, value)
        self.max = max(self.max, value)


class PerformanceMonitor:
    """
    Performance monitoring for AURA components.
    
    Tracks:
    - STT latency
    - LLM response time
    - TTS synthesis time
    - Action execution time
    - End-to-end latency
    
    Usage:
        monitor = PerformanceMonitor()
        with monitor.track("stt"):
            result = stt.transcribe(audio)
    """
    
    def __init__(self):
        """Initialize performance monitor."""
        self._metrics: Dict[str, List[Metric]] = defaultdict(list)
        self._stats: Dict[str, MetricStats] = defaultdict(MetricStats)
        self._enabled = True
    
    @contextmanager
    def track(self, component: str):
        """
        Context manager for tracking component execution time.
        
        Args:
            component: Component name (stt, llm, tts, action, etc.)
        """
        if not self._enabled:
            yield
            return
        
        start_time = time.time()
        try:
            yield
        finally:
            elapsed = time.time() - start_time
            self.record(component, elapsed)
    
    def record(self, name: str, value: float, metadata: Optional[Dict] = None):
        """
        Record a metric value.
        
        Args:
            name: Metric name
            value: Metric value
            metadata: Optional metadata
        """
        metric = Metric(
            name=name,
            value=value,
            timestamp=time.time(),
            metadata=metadata or {}
        )
        
        self._metrics[name].append(metric)
        self._stats[name].add(value)
        
        # Keep only last 100 measurements
        if len(self._metrics[name]) > 100:
            self._metrics[name] = self._metrics[name][-100:]
    
    def get_stats(self, name: Optional[str] = None) -> Dict:
        """
        Get statistics for a metric or all metrics.
        
        Args:
            name: Metric name (None for all)
            
        Returns:
            Dictionary of statistics
        """
        if name:
            stats = self._stats.get(name)
            if stats:
                return {
                    "count": stats.count,
                    "avg": stats.avg,
                    "min": stats.min,
                    "max": stats.max,
                    "total": stats.total
                }
            return {}
        
        return {
            name: {
                "count": s.count,
                "avg": s.avg,
                "min": s.min,
                "max": s.max
            }
            for name, s in self._stats.items()
        }
    
    def print_summary(self):
        """Print performance summary table."""
        if not self._stats:
            return
        
        table = Table(title="Performance Summary")
        table.add_column("Component", style="cyan")
        table.add_column("Calls", justify="right", style="green")
        table.add_column("Avg (s)", justify="right", style="yellow")
        table.add_column("Min (s)", justify="right", style="blue")
        table.add_column("Max (s)", justify="right", style="red")
        table.add_column("Total (s)", justify="right", style="magenta")
        
        for name, stats in sorted(self._stats.items()):
            table.add_row(
                name,
                str(stats.count),
                f"{stats.avg:.3f}",
                f"{stats.min:.3f}",
                f"{stats.max:.3f}",
                f"{stats.total:.3f}"
            )
        
        console.print()
        console.print(table)
    
    def reset(self):
        """Reset all metrics."""
        self._metrics.clear()
        self._stats.clear()
    
    def enable(self):
        """Enable monitoring."""
        self._enabled = True
    
    def disable(self):
        """Disable monitoring."""
        self._enabled = False


class LatencyTracker:
    """
    Simple latency tracker for specific operations.
    
    Usage:
        tracker = LatencyTracker()
        with tracker.measure("operation"):
            do_something()
    """
    
    def __init__(self):
        self._latencies: Dict[str, List[float]] = defaultdict(list)
    
    @contextmanager
    def measure(self, operation: str):
        """Measure latency of an operation."""
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            self._latencies[operation].append(elapsed)
    
    def get_average(self, operation: str) -> float:
        """Get average latency for an operation."""
        latencies = self._latencies.get(operation, [])
        return sum(latencies) / len(latencies) if latencies else 0.0
    
    def report(self):
        """Print latency report."""
        for op, latencies in sorted(self._latencies.items()):
            avg = sum(latencies) / len(latencies)
            console.print(f"[dim]{op}:[/dim] avg={avg:.3f}s, n={len(latencies)}")