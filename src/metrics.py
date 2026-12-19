"""Coleta universal de métricas de hardware (CPU, GPU, RAM, VRAM, temperaturas e clocks)."""

from __future__ import annotations

import contextlib
import ctypes
import io
import logging
import os
import subprocess
import sys
import tempfile
import threading
import urllib.request
import winreg
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psutil

try:
    from .config import get_app_dir, get_resource_path
except ImportError:
    from config import get_app_dir, get_resource_path


PAWNIO_REG_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO"
PAWNIO_DOWNLOAD_URL = "https://github.com/namazso/PawnIO.Setup/releases/latest/download/PawnIO_setup.exe"


def is_admin() -> bool:
    """Retorna True se o processo atual possui privilégios de Administrador."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def is_pawnio_installed() -> bool:
    """Verifica se o driver PawnIO está instalado no registro do Windows."""
    try:
        access_flags = winreg.KEY_READ
        if sys.maxsize < 2**32:
            access_flags |= winreg.KEY_WOW64_64KEY
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PAWNIO_REG_KEY, 0, access_flags):
            return True
    except OSError:
        return False


def ensure_pawnio_if_needed() -> bool:
    """Instala silenciosamente o driver PawnIO se faltar e o app estiver elevado."""
    if is_pawnio_installed():
        return True
    if not is_admin():
        return False

    bundled_candidates = [
        get_app_dir() / "bin" / "PawnIO_setup.exe",
        get_resource_path("bin/PawnIO_setup.exe"),
    ]
    setup_path: Path | None = next((p for p in bundled_candidates if p.is_file()), None)
    temp_file: Path | None = None

    try:
        if setup_path is None:
            fd, tmp_name = tempfile.mkstemp(prefix="PawnIO_setup_", suffix=".exe")
            temp_file = Path(tmp_name)
            with os.fdopen(fd, "wb") as fh:  # type: ignore[name-defined]
                with urllib.request.urlopen(PAWNIO_DOWNLOAD_URL, timeout=15) as resp:
                    fh.write(resp.read())
            setup_path = temp_file

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            [str(setup_path), "-install", "-silent"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            timeout=30,
            creationflags=creationflags,
            check=False,
        )
    except Exception:
        pass
    finally:
        if temp_file is not None and temp_file.exists():
            try:
                temp_file.unlink()
            except Exception:
                pass

    return is_pawnio_installed()


@dataclass
class HardwareSnapshot:
    """Leitura instantânea de métricas de hardware."""

    cpu_usage_pct: float | None = None
    cpu_temp_c: float | None = None
    cpu_clock_mhz: float | None = None
    ram_used_gb: float | None = None
    ram_total_gb: float | None = None
    gpu_usage_pct: float | None = None
    gpu_temp_c: float | None = None
    gpu_clock_mhz: float | None = None
    vram_used_gb: float | None = None
    vram_total_gb: float | None = None
    gpu_name: str | None = None


def _safe_float(value: Any) -> float | None:
    """Converte valor numérico para float válido, ignorando NaN/None."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN check
        return None
    return f


def _mb_to_gb(value_mb: float | None) -> float | None:
    if value_mb is None:
        return None
    return value_mb / 1024.0


class MetricsCollector:
    """Coletor universal compatível com Intel, AMD e NVIDIA com fallback seguro."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._computer: Any = None
        self._sensor_type: Any = None
        self._hardware_type: Any = None
        self._nvml_handle: Any = None
        self._nvml_initialized = False
        self._closed = False

        # Inicializa psutil cpu_percent para a primeira leitura já ter referência
        psutil.cpu_percent(interval=None)

        self._init_libre_hardware_monitor()
        self._init_nvml()

    def _init_libre_hardware_monitor(self) -> None:
        """Inicializa LibreHardwareMonitorLib via pacote HardwareMonitor sem travar sem Admin."""
        try:
            logging.getLogger("HardwareMonitor").setLevel(logging.ERROR)
            logging.getLogger("PyHardwareMonitor").setLevel(logging.ERROR)
            with contextlib.redirect_stdout(io.StringIO()):
                from HardwareMonitor.Hardware import Computer, HardwareType, SensorType

            computer = Computer()
            computer.IsCpuEnabled = True
            computer.IsGpuEnabled = True
            computer.IsMemoryEnabled = False  # psutil já cobre RAM com menor overhead
            computer.Open()

            self._computer = computer
            self._sensor_type = SensorType
            self._hardware_type = HardwareType
        except Exception:
            self._computer = None

    def _init_nvml(self) -> None:
        """Inicializa NVML (nvidia-ml-py) como fallback leve para GPUs NVIDIA."""
        try:
            import pynvml

            pynvml.nvmlInit()
            if pynvml.nvmlDeviceGetCount() > 0:
                self._nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                self._nvml_initialized = True
        except Exception:
            self._nvml_handle = None
            self._nvml_initialized = False

    def collect(self) -> HardwareSnapshot:
        """Coleta todas as métricas disponíveis de forma segura e não-bloqueante."""
        with self._lock:
            if self._closed:
                return HardwareSnapshot()

            snap = HardwareSnapshot()
            self._collect_psutil(snap)
            self._collect_lhm(snap)
            self._collect_nvml_fallback(snap)
            return snap

    def _collect_psutil(self, snap: HardwareSnapshot) -> None:
        try:
            snap.cpu_usage_pct = _safe_float(psutil.cpu_percent(interval=None))
        except Exception:
            pass

        try:
            mem = psutil.virtual_memory()
            snap.ram_used_gb = mem.used / (1024 ** 3)
            snap.ram_total_gb = mem.total / (1024 ** 3)
        except Exception:
            pass

        try:
            freq = psutil.cpu_freq()
            if freq and freq.current and freq.current > 0:
                snap.cpu_clock_mhz = float(freq.current)
        except Exception:
            pass

    def _collect_lhm(self, snap: HardwareSnapshot) -> None:
        if self._computer is None:
            return

        try:
            gpu_candidates: list[dict[str, Any]] = []

            for hw in self._computer.Hardware:
                hw.Update()
                for sub in hw.SubHardware:
                    sub.Update()

                hw_type_str = str(hw.HardwareType)
                if "Cpu" in hw_type_str:
                    self._parse_cpu_lhm(hw, snap)
                elif "Gpu" in hw_type_str:
                    gpu_data = self._parse_gpu_lhm(hw, hw_type_str)
                    gpu_candidates.append(gpu_data)

            if gpu_candidates:
                selected = self._select_primary_gpu(gpu_candidates)
                snap.gpu_name = selected.get("name")
                snap.gpu_usage_pct = selected.get("usage")
                snap.gpu_temp_c = selected.get("temp")
                snap.gpu_clock_mhz = selected.get("clock")
                snap.vram_used_gb = selected.get("vram_used_gb")
                snap.vram_total_gb = selected.get("vram_total_gb")
        except Exception:
            pass

    def _parse_cpu_lhm(self, hw: Any, snap: HardwareSnapshot) -> None:
        temp_package: float | None = None
        temp_fallback: list[float] = []
        core_clocks: list[float] = []

        for sensor in hw.Sensors:
            val = _safe_float(sensor.Value)
            if val is None:
                continue
            stype = str(sensor.SensorType)
            sname = str(sensor.Name)

            if stype == "Load" and sname == "CPU Total":
                snap.cpu_usage_pct = val
            elif stype == "Temperature":
                lower = sname.lower()
                if any(tag in lower for tag in ("package", "tctl", "tdie", "ccd1")):
                    temp_package = val
                elif "core" in lower or "cpu" in lower:
                    temp_fallback.append(val)
            elif stype == "Clock":
                lower = sname.lower()
                if "core" in lower and "effective" not in lower and val > 0:
                    core_clocks.append(val)

        if temp_package is not None:
            snap.cpu_temp_c = temp_package
        elif temp_fallback:
            snap.cpu_temp_c = max(temp_fallback)

        if core_clocks:
            snap.cpu_clock_mhz = sum(core_clocks) / len(core_clocks)

    def _parse_gpu_lhm(self, hw: Any, hw_type_str: str) -> dict[str, Any]:
        usage_core: float | None = None
        usage_3d: float | None = None
        temp_core: float | None = None
        temp_fallback: float | None = None
        clock_core: float | None = None
        vram_used_mb: float | None = None
        vram_total_mb: float | None = None
        d3d_dedicated_mb: float | None = None
        d3d_shared_mb: float | None = None
        d3d_shared_total_mb: float | None = None

        for sensor in hw.Sensors:
            val = _safe_float(sensor.Value)
            if val is None:
                continue
            stype = str(sensor.SensorType)
            sname = str(sensor.Name)
            lower = sname.lower()

            if stype == "Load":
                if sname == "GPU Core":
                    usage_core = val
                elif sname == "D3D 3D":
                    usage_3d = val
            elif stype == "Temperature":
                if sname == "GPU Core":
                    temp_core = val
                elif temp_fallback is None and ("gpu" in lower or "edge" in lower):
                    temp_fallback = val
            elif stype == "Clock":
                if sname == "GPU Core" and val > 0:
                    clock_core = val
            elif stype == "SmallData":
                if sname == "GPU Memory Used":
                    vram_used_mb = val
                elif sname == "GPU Memory Total":
                    vram_total_mb = val
                elif sname == "D3D Dedicated Memory Used":
                    d3d_dedicated_mb = val
                elif sname == "D3D Shared Memory Used":
                    d3d_shared_mb = val
                elif sname == "D3D Shared Memory Total":
                    d3d_shared_total_mb = val
            elif stype == "Data":
                if sname == "GPU Memory Used":
                    vram_used_mb = val * 1024.0
                elif sname == "GPU Memory Total":
                    vram_total_mb = val * 1024.0

        used_mb = vram_used_mb
        if used_mb is None:
            used_mb = d3d_dedicated_mb if d3d_dedicated_mb is not None else d3d_shared_mb

        total_mb = vram_total_mb if vram_total_mb is not None else d3d_shared_total_mb
        has_dedicated = (
            "Nvidia" in hw_type_str
            or "Amd" in hw_type_str
            or (vram_total_mb is not None and vram_total_mb > 128.0)
            or (d3d_dedicated_mb is not None and d3d_dedicated_mb > 0.0)
        )

        return {
            "name": str(hw.Name),
            "hw_type": hw_type_str,
            "is_discrete": has_dedicated,
            "usage": usage_core if usage_core is not None else usage_3d,
            "temp": temp_core if temp_core is not None else temp_fallback,
            "clock": clock_core,
            "vram_used_gb": _mb_to_gb(used_mb),
            "vram_total_gb": _mb_to_gb(total_mb),
        }

    @staticmethod
    def _select_primary_gpu(candidates: list[dict[str, Any]]) -> dict[str, Any]:
        """Prioriza GPU dedicada (NVIDIA/AMD/Arc) sobre iGPU integrada."""
        def sort_key(item: dict[str, Any]) -> tuple[int, float, float]:
            discrete_rank = 1 if item.get("is_discrete") else 0
            usage = item.get("usage") or 0.0
            vram_total = item.get("vram_total_gb") or 0.0
            return (discrete_rank, usage, vram_total)

        return max(candidates, key=sort_key)

    def _collect_nvml_fallback(self, snap: HardwareSnapshot) -> None:
        if not self._nvml_initialized or self._nvml_handle is None:
            return

        try:
            import pynvml

            if snap.gpu_name is None:
                name = pynvml.nvmlDeviceGetName(self._nvml_handle)
                snap.gpu_name = name.decode("utf-8", errors="ignore") if isinstance(name, bytes) else str(name)

            if snap.gpu_usage_pct is None:
                util = pynvml.nvmlDeviceGetUtilizationRates(self._nvml_handle)
                snap.gpu_usage_pct = float(util.gpu)

            if snap.gpu_temp_c is None:
                temp = pynvml.nvmlDeviceGetTemperature(self._nvml_handle, pynvml.NVML_TEMPERATURE_GPU)
                snap.gpu_temp_c = float(temp)

            if snap.vram_used_gb is None or snap.vram_total_gb is None:
                mem = pynvml.nvmlDeviceGetMemoryInfo(self._nvml_handle)
                if snap.vram_used_gb is None:
                    snap.vram_used_gb = mem.used / (1024 ** 3)
                if snap.vram_total_gb is None:
                    snap.vram_total_gb = mem.total / (1024 ** 3)

            if snap.gpu_clock_mhz is None:
                clk = pynvml.nvmlDeviceGetClockInfo(self._nvml_handle, pynvml.NVML_CLOCK_GRAPHICS)
                if clk and clk > 0:
                    snap.gpu_clock_mhz = float(clk)
        except Exception:
            pass

    def close(self) -> None:
        """Libera handles do LibreHardwareMonitor e NVML."""
        with self._lock:
            self._closed = True
            if self._computer is not None:
                try:
                    self._computer.Close()
                except Exception:
                    pass
                self._computer = None
            if self._nvml_initialized:
                try:
                    import pynvml

                    pynvml.nvmlShutdown()
                except Exception:
                    pass
                self._nvml_initialized = False
                self._nvml_handle = None
