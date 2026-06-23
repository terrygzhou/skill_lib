# NVIDIA SMI Monitoring — Reference

## nvidia-smi CSV Parsing Pitfall

`nvidia-smi --format=csv` outputs values with **inline units** — `float()` fails:
- `"9.61 W"`, `"47 °C"`, `"32560 MiB"`, `"2880 MHz"`, `"30 %"`

**Always extract the number first:**
```python
import re
def parse_val(s):
    m = re.search(r'[\d.]+', s.strip())
    return m.group() if m else "0"
```

## Tested Monitoring Script

Location: `~/.hermes/scripts/gpu_monitor.py`

```python
#!/usr/bin/env python3
import subprocess, re

def run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
    return r.stdout.strip()

def parse_val(s):
    m = re.search(r'[\d.]+', s.strip())
    return m.group() if m else "0"

line = run("nvidia-smi --query-gpu=timestamp,driver_version,power.draw,power.limit,temperature.gpu,utilization.gpu,utilization.memory,memory.used,memory.total,fan.speed,clocks.current.graphics,clocks.current.memory,name --format=csv,noheader")
raw = [p.strip() for p in line.split(",")]

ts, driver, power, pwr_limit, temp, gpu_util, mem_util, mem_used, mem_total, fan, gpu_clk, mem_clk, name = [parse_val(p) for p in raw]

pmon = run("nvidia-smi pmon -c 1")
procs = [f"  PID {l.split()[1]} {l.split()[-1]} (SM {l.split()[3]}%)" for l in pmon.split("\n") if l.strip() and not l.startswith("#") and len(l.split()) >= 4]

print(f"**{name}** — {ts}")
print(f"⚡ Power: {power}W / {pwr_limit}W ({float(power)/float(pwr_limit)*100:.0f}%)")
print(f"🌡 Temp: {temp}°C")
print(f"📊 GPU: {gpu_util}% | VRAM: {mem_used}/{mem_total} MiB ({float(mem_used)/float(mem_total)*100:.0f}%)")
print(f"🌀 Fan: {fan}% | GPU clk: {gpu_clk} MHz | Mem clk: {mem_clk} MHz")
print(f"🔧 Driver: {driver}")
print(f"\n**Processes:**\n" + ("\n".join(procs) if procs else "  (none)"))
```

## Enabling nvidia-persistenced on Boot

The `nvidia-persistenced` service is a **static unit** (no `[Install]` section). `systemctl enable` fails.

**Fix — create a drop-in override:**
```bash
sudo mkdir -p /etc/systemd/system/nvidia-persistenced.service.d
sudo bash -c 'echo -e "[Install]\nWantedBy=multi-user.target" > /etc/systemd/system/nvidia-persistenced.service.d/enable.conf'
sudo systemctl daemon-reload
sudo systemctl enable nvidia-persistenced.service
```

## Cron Job Setup

Use `no_agent=True` for script-only monitoring (zero token cost, verbatim output):
```
cronjob(action='create', name='GPU Monitor', schedule='30m', script='gpu_monitor.py', no_agent=True)
```

## Field Names Reference

Use these exact field names in `--query-gpu`:
- GPU clock: `clocks.current.graphics` (NOT `clock.current.graphics`)
- Memory clock: `clocks.current.memory`
- Power draw: `power.draw`
- Power limit: `power.limit`
- VMMEM used: `vmmemory.used` (for virtual memory)
- Compute mode: `compute_mode`