# Gate batch 2026-12-21_130836_polish-smoke

Each cell: median across valid runs of each run's statistic, then [min-max].

| Config | Valid runs | GameThreadTime median (ms) | GameThreadTime p95 (ms) | FrameTime median (ms) | Injected median (ms) | Injected mean (ms) |
|---|---|---|---|---|---|---|
| X0 | 4 | 5.230 [5.034-5.274] | 5.975 [5.860-6.658] | 5.234 [5.032-5.282] | n/a | n/a |
| S4E16 | 4 | 5.198 [5.073-5.342] | 9.063 [8.950-9.178] | 5.214 [5.088-5.344] | 0.000 [0.000-0.000] | 0.247 [0.247-0.247] |

Invalid runs (never judged): none.

Raw files: `Benchmarks/Raw/2026-12-21_130836_polish-smoke_*`; environment and per-run statistics in `2026-12-21_130836_polish-smoke_manifest.json`.

```json
{
 "date": "2026-12-21T13:08:36",
 "engine": "5.8.4 (CL 58902052)",
 "build_config": "Development (packaged)",
 "compiler": "MSVC 14.44.35229, Windows SDK 10.0.22621.0",
 "cpu": "Intel(R) Core(TM) i7-14650HX",
 "gpus": "Intel(R) UHD Graphics (driver 32.0.101.7088); NVIDIA GeForce RTX 5070 Laptop GPU (driver 32.0.16.2147)",
 "ram_gb": "31.6",
 "os": "Microsoft Windows 11 Home Single Language build 26300",
 "power_plan": "Power Scheme GUID: 6fecc5ae-f350-48a5-b669-b472cb895ccf  (Turbo)",
 "on_ac_power": true,
 "cpu_affinity": "0xFFFF (performance cores only; hybrid CPU)",
 "common_args": "-windowed -ResX=1280 -ResY=720 -nosound -unattended -traceautostart=0 -deterministic -FPS=60 -novsync -csvStartOnEvent=BenchStart -csvStopOnEvent=BenchEnd -TTProbe -TTExit",
 "resolution": "1280x720 windowed, default scalability"
}
```
