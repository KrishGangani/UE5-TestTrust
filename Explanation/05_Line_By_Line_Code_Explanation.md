# 05 · Line By Line Code Explanation: TestTrust

**Rule:** every file that exists in `TestTrust\` and `Tools\` is explained here, in the same step it is written. **Phase 6 pass (2026-11-21):** every file was re-read against this text; stale rows were corrected and the pieces the step-by-step writing had left out were added (rows marked *Phase 6*). Sections follow the build order in [03_Implementation_Roadmap.md](03_Implementation_Roadmap.md). C++ and build files are explained line by line; Python is explained block by block (each function's job, its inputs and the decisions inside it).

| Part | Step | Files |
|---|---|---|
| A | Phase 4, F1 (project and modules) | `.uproject`, two `Target.cs`, three `Build.cs`, three module `.cpp`, `.uplugin`, three `.ini` |
| B | Phase 4, F2 (sample rules and tests); Phase 7 (edge cases) | `TTSampleRules.h`, `TTSampleRules.cpp`, `TTSampleRulesTests.cpp`; `TTSampleEdgeCases.h/.cpp`, `TTSampleEdgeCasesTests.cpp` |
| C | Phase 4, F3 (scripts) | `Tools\*.bat` |
| D | Phase 2, Phase 4 F4, Phase 5 S6/S8 (Python and campaign configs) | `probe_build_cost.py`, `tt_common.py`, `tt_mutants.py`, `tt_mutate.py`, `mutation\sample.json`, `mutation\sample_review.json`, `mutation\sample_repeat.json`, `mutation\updatebudget.json`, `mutation\updatebudget_review.json` |
| E | Phase 5, S1 (the probe plugin) | `TTProbeWindow.h/.cpp`, `TTProbeSubsystem.h/.cpp`, `Tests\TTProbeTests.cpp`, `Tools\csv_stats.py`, `Tools\run_checks.py` |
| F | Phase 5, S2 (the workload) | `TTWorkloadBrainComponent.h/.cpp`, `TTWorkloadAgent.h/.cpp`, `TTWorkloadSubsystem.h/.cpp` |
| G | Phase 5, S3 (the gate tools) | `Tools\run_bench.py`, `Tools\tt_gate.py` |
| H | Phase 5, S7 (survivor tests as a patch) | `mutation\patches\updatebudget_boundary_tests.patch`, `tt_mutate.apply_patch()`, `mutation\updatebudget_after.json` |
| N | Stage B, 2026-12-21 (Showcase director, media only) | `TTShowcaseDirector.h/.cpp` |
| S | Stage B, 2026-12-21 (Showcase media pipeline, media only) | `Tools\fetch_assets.py`, `Tools\annotate.py`, `Tools\fiverr_kit.py`, `Tools\package.bat` (one line), `Tools\showcase\*` |

---

## Part A · Project and modules (Phase 4, F1)

### A1. `TestTrust.uproject`

```json
{
	"FileVersion": 3,
	"EngineAssociation": "5.8",
	"Description": "P03 TestTrust: ...",
	"Modules": [
		{ "Name": "TestTrust",       "Type": "Runtime", "LoadingPhase": "Default" },
		{ "Name": "TestTrustSample", "Type": "Runtime", "LoadingPhase": "Default" }
	],
	"Plugins": [ { "Name": "TestTrustProbe", "Enabled": true }, { "Name": "AndroidFileServer", "Enabled": false } ]
}
```

| Line | What it does, and why |
|---|---|
| `"FileVersion": 3` | The descriptor schema version UE 5.8 expects (the same value UE5-UpdateBudget's hand-written project uses, taken from Epic's templates) |
| `"EngineAssociation": "5.8"` | Which installed engine opens the project. A launcher engine is identified by its version string; blank would make the shell ask |
| `"Modules"` | The C++ modules the project owns. UBT builds exactly these plus plugin modules |
| `"TestTrust"` | The primary game module (the workload, Phase 5). Its name must match `Source\TestTrust\` and the class in `TestTrust.Build.cs` |
| `"TestTrustSample"` | The mutation target M-S. A separate module so mutants never rebuild or test the workload (`02` §3). Also `Runtime`, so its tests exist in the editor and in Development games |
| `"Type": "Runtime"` | Built into game and editor targets. *Alternative:* `Editor` for the sample, which would hide it from `-game` runs; `Runtime` keeps both test contexts usable |
| `"LoadingPhase": "Default"` | Loads after engine start-up and before the first world, early enough for automation tests to be registered before `Automation RunTests` looks for them |
| `"Plugins"` / `"TestTrustProbe"` | Enables the project's own plugin explicitly, so the dependency is visible in one place even though the plugin is `EnabledByDefault` |
| `"AndroidFileServer"`, `"Enabled": false` | The engine plugin is `EnabledByDefault` (`Engine/Plugins/Runtime/AndroidFileServer/AndroidFileServer.uplugin:15`), and its editor module (`:25–26`) writes a `[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]` block with a random `SecurityToken` into `DefaultEngine.ini` on the first editor run. This project never deploys to Android, and a token must not reach a public repository (portfolio rule, 2026-11-21). Disabling the plugin stops the write at its source |

### A2. `Source\TestTrust.Target.cs` and `TestTrustEditor.Target.cs`

```csharp
using UnrealBuildTool;

public class TestTrustTarget : TargetRules
{
	public TestTrustTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V7;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
		ExtraModuleNames.AddRange(new string[] { "TestTrust", "TestTrustSample" });
	}
}
```

| Line | What it does, and why |
|---|---|
| `using UnrealBuildTool;` | Target files are C#, compiled by UBT itself. This brings `TargetRules` and friends into scope |
| `class TestTrustTarget : TargetRules` | UBT finds a target by class name `<Name>Target`: this defines the target `TestTrust`, which is why `build.bat TestTrust` works |
| `Type = TargetType.Game` | A standalone, **monolithic** game executable: the target that gets packaged and that the perf gate runs. The editor file sets `TargetType.Editor`: **modular** DLLs loaded by `UnrealEditor.exe`, which is what the mutation runner builds, because a mutant then relinks one small DLL (`01b #8`) |
| `DefaultBuildSettings = BuildSettingsVersion.V7` | The newest default build settings for 5.8 (the brief's toolchain rule; UE5-UpdateBudget uses the same) |
| `IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8` | Pins 5.8's engine include order, so an engine upgrade can't silently change what our files include |
| `ExtraModuleNames.AddRange(...)` | Both project modules are built. Without `TestTrustSample` here, the editor would not load its tests, and the runner's baseline would find zero tests (it refuses then, `02` §8) |

### A3. `Source\TestTrust\TestTrust.Build.cs`

```csharp
PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
PrivateDependencyModuleNames.AddRange(new string[] { "TestTrustProbe" });
```

| Line | What it does, and why |
|---|---|
| `class TestTrust : ModuleRules` | The class name must equal the module name |
| `PCHUsage = UseExplicitOrSharedPCHs` | Uses a shared precompiled header unless the module names its own: each `.cpp` compiles faster. This matters twice here, because every mutant is one `.cpp` compile |
| `Core`, `CoreUObject`, `Engine` (public) | The workload's public headers declare an actor, a component and a world subsystem (Part F), which need these headers |
| `TestTrustProbe` (private) | The workload uses the probe only inside `.cpp` files; no public header exposes a probe type, so the rule "private unless a public header needs it" says private |

### A4. `Source\TestTrustSample\TestTrustSample.Build.cs`

```csharp
PublicDependencyModuleNames.AddRange(new string[] { "Core" });
```

| Line | What it does, and why |
|---|---|
| `Core` only | The rules use `FVector` and `int32`; the tests use the Core automation framework (`Misc/AutomationTest.h` lives in Core). Public, because the public header `TTSampleRules.h` includes `CoreMinimal.h`. No `Engine`: a smaller module compiles faster per mutant and can't accidentally depend on a world |
| *Not added:* `CQTest` | The sample's tests use the plain automation macros, the same style as UE5-UpdateBudget's scheduler suite (the runner's first real target). The runner doesn't care which framework a suite uses (`01b #6`) |

### A5. Module registration files

```cpp
// Source\TestTrust\Private\TestTrustModule.cpp
#include "Modules/ModuleManager.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, TestTrust, "TestTrust");

// Source\TestTrustSample\Private\TestTrustSampleModule.cpp
IMPLEMENT_MODULE(FDefaultModuleImpl, TestTrustSample);

// Plugins\TestTrustProbe\Source\TestTrustProbe\Private\TestTrustProbeModule.cpp
IMPLEMENT_MODULE(FDefaultModuleImpl, TestTrustProbe);
```

| Line | What it does, and why |
|---|---|
| `#include "Modules/ModuleManager.h"` | Declares the macros and the default module classes (`Core/Public/Modules/ModuleManager.h:884, 892`) |
| `IMPLEMENT_PRIMARY_GAME_MODULE(...)` | The project's main game module entry point; in packaged (monolithic) builds it also defines the project-name globals (`ModuleManager.h:1100–1136`). Exactly one per project. The third argument is ignored in 5.8 (`DEPRECATED_GameName`, `:1100`) but the macro still takes it |
| `IMPLEMENT_MODULE(FDefaultModuleImpl, X)` | A normal module's entry point (`ModuleManager.h:946, 955`). Used for the sample module and the plugin module |
| `FDefaultGameModuleImpl` / `FDefaultModuleImpl` | Engine classes with empty start-up and shut-down. None of our modules needs start-up logic, so a custom class would be an extra class with no reason |
| The mutation config excludes `*Module.cpp` | A registration file has nothing to mutate; listing it would only cost a lexer pass |

### A6. `Plugins\TestTrustProbe\TestTrustProbe.uplugin` and `TestTrustProbe.Build.cs`

| Field / line | Value | Why |
|---|---|---|
| `FriendlyName`, `Description`, `Category` | "TestTrust Probe", …, "Testing" | Shown in the Plugins window; the description says what makes it reusable: any workload becomes gate-able |
| `EnabledByDefault` | `true` | A project that copies the plugin gets it without editing its `.uproject` (the reuse path for later portfolio projects) |
| `CanContainContent` | `false` | Code only |
| `IsBetaVersion`, `IsExperimentalVersion` | `false`, `false` | No warning badge. It is small, tested code; not a claim of production readiness |
| `Modules[0]` | `TestTrustProbe`, `Runtime`, `Default` | Must run in packaged games, where the gate measures |
| `Build.cs`: `Core`, `CoreUObject`, `Engine` (public) | | Its subsystem (Phase 5) derives from `UTickableWorldSubsystem`, an Engine type, in a public header |
| No game-module dependency | | The plugin must work in any project; the dependency goes game → plugin only |

### A7. `Config\DefaultEngine.ini`, `DefaultGame.ini` and `DefaultInput.ini`

| Key | Why |
|---|---|
| `GameDefaultMap`, `EditorStartupMap` = `/Engine/Maps/Templates/Template_Default` | An engine map with a floor and lights. No map is authored: the workload spawns everything from code (as in UE5-UpdateBudget). The editor also opens this map when the runner starts `UnrealEditor-Cmd` |
| `bSmoothFrameRate=False`, `bUseFixedFrameRate=False` | Restate engine defaults on purpose: a later change can't silently cap or smooth frame times. Gate runs use `-deterministic` anyway, where smoothing is skipped (`01b` B-1) |
| `r.VSync=0` under `[SystemSettings]` | Present never blocks the frame |
| `r.AllowStaticLighting=False` | No baked lighting is needed, so no lighting-build warnings for the template map |
| `DefaultGraphicsRHI_DX12`, SM6 only | One shader format to compile and cook (the RTX 5070 supports SM6), so packaging is shorter |
| *(no Android File Server block)* | The first uncooked run (F-3) appended an `AndroidFileServerEditor` block with a random `SecurityToken`. It was deleted, and the plugin is now disabled in the `.uproject` (A1) so it can't come back |
| `DefaultGame.ini`: `ProjectName`, `Description` | The project's display name |
| `+DirectoriesToAlwaysCook=(Path="/Engine/BasicShapes")` | The workload's agents use the engine cube, referenced only from C++ (F2); a cooker follows references from maps, not from C++ strings, so the folder is cooked explicitly (UE5-UpdateBudget found this the hard way) |
| `DefaultInput.ini`: `DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput`, `DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent` | The engine's default player input class is the legacy `UPlayerInput` (`Runtime/Engine/Private/UserInterface/InputSettings.cpp:52–53`). The Enhanced Input plugin, on by default, casts it to `UEnhancedPlayerInput` (`Engine/Plugins/EnhancedInput/Source/EnhancedInput/Private/EnhancedInputSubsystems.cpp:79`) and logs a warning on every map load when that fails (`:118`). These are the two values Epic's 5.8 templates ship with. Learned from a sibling portfolio project's Phase 4 log and re-checked in the source here; added before this project's first run |

## Part B · Sample rules and tests (Phase 4, F2)

### B1. `Source\TestTrustSample\Public\TTSampleRules.h`

| Line | What it does, and why |
|---|---|
| `#pragma once` | Include this header at most once per `.cpp` (`04` §6) |
| `#include "CoreMinimal.h"` | `int32`, `FVector`, `FMath`. Core's standard "minimal" header |
| `#define UE_API TESTTRUSTSAMPLE_API` | The 5.8 export alias (`04` §10). `TESTTRUSTSAMPLE_API` is generated by UBT from the module name |
| `struct FTTSampleRules` | `F` prefix: a plain C++ type, not a UObject. No reflection, no GC, no world needed: tests are microseconds |
| `static constexpr int32 MinDamage = 1;` | The floor of damage. In the header so tests use the same constant (`04` §2). The runner never mutates headers, so this value can't be a mutant |
| `static UE_API int32 ComputeDamage(int32 BaseDamage, int32 Armor, bool bCritical);` | `int32`: UE's fixed-width integer, the same size on every platform. `bCritical`: UE's `b` prefix for booleans |
| `static UE_API bool IsInRange(const FVector& Origin, const FVector& Target, double Range);` | `const FVector&`: no copy (`04` §3). `double`: UE 5's `FVector` is double precision, so the range is too, avoiding a float/double mix |
| `static UE_API float TickCooldown(float Remaining, float DeltaSeconds);` | `float` like engine delta times |
| `#undef UE_API` | Ends the alias so it doesn't leak into includers |

### B2. `Source\TestTrustSample\Private\TTSampleRules.cpp`

```cpp
int32 FTTSampleRules::ComputeDamage(int32 BaseDamage, int32 Armor, bool bCritical)
{
	int32 Damage = BaseDamage - Armor;
	if (Damage < MinDamage)
	{
		Damage = MinDamage;
	}
	if (bCritical)
	{
		Damage *= 2;
	}
	return Damage;
}
```

| Line | What it does, and why | Mutants the runner makes here (`02` §7) |
|---|---|---|
| `#include "TTSampleRules.h"` | Its own header first: proves the header compiles on its own (UE's include-what-you-use rule) | — |
| `int32 Damage = BaseDamage - Armor;` | Flat armour. A declaration, so it is never deleted (SDL skips declarations) | AOR `-` → `+` |
| `if (Damage < MinDamage)` | The floor | ROR `<` → `<=` (**equivalent**: when `Damage == MinDamage` both set it to the same value), `<` → `>=`; COND `!(…)` |
| `Damage = MinDamage;` | Clamp | SDL (delete) |
| `if (bCritical)` | Critical hit | COND `!(bCritical)` |
| `Damage *= 2;` | Double | AOR `*=` → `/=`; SDL |
| `return Damage;` | Result. `return` statements are never deleted | — |

```cpp
bool FTTSampleRules::IsInRange(const FVector& Origin, const FVector& Target, double Range)
{
	return FVector::DistSquared(Origin, Target) <= Range * Range;
}
```

| Line | What it does, and why | Mutants |
|---|---|---|
| `FVector::DistSquared(Origin, Target)` | Static `TVector<T>::DistSquared` (`Core/Public/Math/Vector.h:1041`). Squared distance avoids a square root; both sides are non-negative, so comparing squares gives the same answer | — |
| `<= Range * Range` | Inclusive limit: a target exactly at the range counts. **No test checks the exact limit** (B3) | ROR `<=` → `<` (**the deliberate survivor**), `<=` → `>`; AOR `*` → `/` |

```cpp
float FTTSampleRules::TickCooldown(float Remaining, float DeltaSeconds)
{
	const float Next = Remaining - DeltaSeconds;
	return Next > 0.f ? Next : 0.f;
}
```

| Line | What it does, and why | Mutants |
|---|---|---|
| `const float Next = Remaining - DeltaSeconds;` | Time left after this frame | AOR `-` → `+` |
| `return Next > 0.f ? Next : 0.f;` | Clamp at zero (`04` §4) | ROR `>` → `>=` (**equivalent**: at exactly zero both return zero, `04` §11), `>` → `<=` |

**Total: 14 mutants**, listed by `python -I Tools\tt_mutants.py <file>` and predicted in `09` before the run.

### B3. `Source\TestTrustSample\Private\Tests\TTSampleRulesTests.cpp`

| Line | What it does, and why |
|---|---|
| File comment "DELIBERATE GAP" | States in the code itself which test is missing and why, so nobody "fixes" it before the smoke test has shown the survivor. Phase 7 adds the boundary test and re-runs (`03` S8) |
| `#include "Misc/AutomationTest.h"` | The automation framework: macros, `FAutomationTestBase`, `TestEqual`/`TestTrue`/`TestFalse` |
| `#include "TTSampleRules.h"` | The code under test |
| `#if WITH_DEV_AUTOMATION_TESTS` … `#endif` | Compile the tests only where dev tests exist: Development, not Test/Shipping (`01b #7`, `04` §7) |
| `namespace TTSampleTests { constexpr EAutomationTestFlags Flags = EditorContext \| ClientContext \| ProductFilter; }` | One place for the flags. **Contexts:** the tests run in the editor *and* in `-game` (`01b #7`); the runner uses the editor. **Filter:** exactly one filter flag is required (the macro's `static_assert`, `AutomationTest.h:4126–4133`); `ProductFilter` is the one for project-level tests. The named namespace avoids clashes in unity builds (`04` §8) |
| `IMPLEMENT_SIMPLE_AUTOMATION_TEST(FTTSampleDamageArmorTest, "TestTrust.Sample.Damage.ArmorSubtracts", TTSampleTests::Flags)` | Declares a test class and one static instance that registers it under that dotted name when the module loads (`04` §9). The name's prefix `TestTrust.Sample.` is what the runner's filter `StartsWith:TestTrust.Sample` selects (`01b #5`) |
| `bool F…::RunTest(const FString& Parameters)` | The test body. `Parameters` is used only by complex tests; returning `true` means "the test ran to the end": failures are recorded by the `Test…` calls, not by the return value |
| `TestEqual(TEXT("10 damage against 3 armour"), FTTSampleRules::ComputeDamage(10, 3, false), 7);` | Records a failure (with the description) if the values differ (`AutomationTest.h:1985` for `int32`). Kills `-`→`+` (13 ≠ 7) and `<`→`>=` (1 ≠ 7) |
| `CriticalDoubles`: `ComputeDamage(10, 3, true) == 14` | Kills `*=`→`/=` (3), deleting `Damage *= 2;` (7), and inverting `if (bCritical)` |
| `NeverBelowMinimum`: `ComputeDamage(2, 5, false) == MinDamage` | Kills deleting the clamp (−3 ≠ 1) |
| `Range.InsideAndOutside`: `TestTrue(5 units, range 10)`, `TestFalse(20 units, range 10)` | Kills `<=`→`>` and `*`→`/` (25 ≤ 1 is false). **Doesn't** test 10 units at range 10: `<=`→`<` survives |
| `Cooldown.CountsDown`: `TickCooldown(1.0f, 0.25f) == 0.75f` | `TestEqual` for `float` uses a tolerance (`AutomationTest.h:1988`). Kills `-`→`+` (1.25) and `>`→`<=` (0) |
| `Cooldown.StopsAtZero`: `TickCooldown(0.1f, 0.5f) == 0.0f` | Checks the clamp |

### B4. *Phase 7:* `TTSampleEdgeCases.h`, `TTSampleEdgeCases.cpp`, `Tests\TTSampleEdgeCasesTests.cpp`

Two functions written so that the runner's rarer fates really happen on a real build, instead of only in the self-test. They live in the sample module, so the campaign that exercises them (`09` Phase 7) can't touch the probe or the workload.

| Line | What it does, and why |
|---|---|
| `struct FTTSampleMoney { int32 Cents; operator+; operator*(int32) }` (header) | Money that can be added and multiplied by a count, **and nothing else**. A mutant that turns `+` into `-` or `*` into `/` then names an operator that doesn't exist: it fails to compile, so it is *stillborn*. The struct is in the header, which the runner never mutates, so its own operators stay intact |
| `TotalPrice`: `return Unit * Count + Fee;` | Two AOR mutants (`*` → `/`, `+` → `-`), both stillborn by construction. They show that a compile failure is excluded from M1, not counted as a kill (M1-naive counts it) |
| `TicksToDrain`: `while (Remaining > 0.0f) { Remaining -= Step; ++Ticks; }` | Six mutants. **Four of them never end** with this test: `-=` → `+=` (the amount grows), deleting `Remaining -= Step;` (it never shrinks), and, **found by the real run (`09` mega-polish, P7-1)**, `>` → `<=` and the inverted condition: with nothing to drain, `while (Remaining <= 0.0f)` is entered and `Remaining` only goes further below zero. Their test run is stopped by the runner's test timeout, max(120 s, 3 × the baseline's test time), and classified *timeout*. The other two (`>=`, deleting `++Ticks;`) change the count and are killed |
| `TestTrust.Sample.Edge.TotalPrice`: 3 × 250 + 100 = 850 cents | Kills nothing (both mutants are stillborn) but makes the baseline exercise the function |
| `TestTrust.Sample.Edge.TicksToDrain`: (1.0, 0.25) → 4 and (0.0, 0.25) → 0 | 0.25 is an exact binary fraction, so 1.0 reaches exactly 0.0 after four steps: `>=` then gives 5. For `<=` and the inverted condition the first case already fails (0 ticks instead of 4), but `TestEqual` records a failure and **goes on**, so the second case runs and hangs. The first version of this row predicted "killed" for both; the real run gave *timeout*. Both count as detected, so no score changes, but each costs 131 s instead of 10 s. Not changed in the code: the hang is the behaviour the sample exists to show, and the campaign's commit is pinned |
| `namespace TTSampleEdgeTests` | Its own namespace for `Flags`: in a unity build this file and `TTSampleRulesTests.cpp` can share one translation unit, and two definitions of `TTSampleTests::Flags` would not compile |
| *Phase 7:* `TestTrust.Sample.Range.ExactlyAtLimit` (in `TTSampleRulesTests.cpp`) | The deliberate gap of Phase 4 closed from its survivor (`62c038c366`, `<=` → `<` in `IsInRange`): a target exactly 10 units away with range 10 (10 × 10 = 100 exactly in `double`) is in range |

## Part C · Scripts (Phase 4, F3)

All of them are adapted from UE5-UpdateBudget's scripts and must be run **through the machine queue**.

| File | Lines that matter | Why |
|---|---|---|
| `build.bat` | `call "%UE_ROOT%\Engine\Build\BatchFiles\Build.bat" %TARGET% Win64 %CONFIG% -Project="%PROJECT%" -WaitMutex -NoHotReloadFromIDE` | Builds from the command line, reproducibly. `-WaitMutex` waits for UBT's single-instance mutex instead of failing; `-NoHotReloadFromIDE` keeps a running editor from being patched. `Build.bat` also holds its own lock file, per user and per engine install (`01b` B4) |
| `package.bat` | `RunUAT.bat BuildCookRun ... -clientconfig=%CONFIG% -build -cook -stage -pak -archive` | Packaged Development is the gate's build (the launcher engine can't build Test) |
| `smoke_game.bat` | `UnrealEditor-Cmd.exe "%PROJECT%" -game -nullrhi -nosound -unattended -nosplash -traceautostart=0 -ExecCmds="quit"` | The uncooked project loads its modules and the default map, then quits. UE5-UpdateBudget's version also passed `-ExitAfterSeconds=0`; nothing in 5.8.4's `Engine/Source/Runtime`, `Editor` or `Developer` reads that switch (grep, 2026-11-21), so it was dropped: the run exits because of `quit` |
| `smoke_packaged.bat` | `nullrhi`: `TestTrust.exe -nullrhi ... -ExecCmds="quit"`; `gpu`: `-windowed -ResX=960 -ResY=540 ...` | The packaged build starts with and without the GPU; the GPU run's log names the chosen adapter. It launches the real game `Build\Windows\TestTrust\Binaries\Win64\TestTrust.exe`, not the bootstrap `Build\Windows\TestTrust.exe`, so the exit code is the game's own (changed with the rule-12 fix below; the Phase 4 runs used the bootstrap, and their pass rests on the game log's 0 errors, `09`) |
| `run_tests.bat` | `UnrealEditor-Cmd.exe "%PROJECT%" -ExecCmds="Automation RunTests %FILTER%;Quit" -unattended -nullrhi ... -ReportExportPath="%REPORT%"` | The suite by hand. Exit 0 = all passed (`01b #4`). Default filter `StartsWith:TestTrust` |
| `phase4_checks.bat` | `call :step F-1 ...` then `if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%`, seven times | Every foundation check in one queue job, stopping at the first failure. `:step` prints start/end and the exit code so the queue log is self-explanatory. **Fixed (portfolio brief rule 12, found by a sibling project):** the first version wrote `call :step ... \|\| exit /b`. Started as `cmd /c script.bat`, which is how the queue runs it, that form stops the chain but exits with **0**: reproduced here with a step that returns 3 or −1 (`09` Phase 5 · rule 12). The explicit check returns the step's code, negative crash codes included |
| *Phase 6:* the details of each script | `build.bat`: defaults `TestTrustEditor` and `Development`. `package.bat`: `-noP4` (no source control), `-utf8output`, `-unattended` (no dialogs), `-archivedirectory=..\Build` (git-ignored). `smoke_game.bat`: `-abslog=..\TestTrust\Saved\Logs\SmokeGame.log`, and `%*` passes extra arguments through. `smoke_packaged.bat`: exit 2 if the packaged exe is missing. `run_tests.bat`: report into `TestTrust\Saved\Automation\Reports\`, engine log `TestTrust\Saved\Logs\Tests.log` | Every one ends in `exit /b %ERRORLEVEL%`, which passes the program's code through however it is started (`09` Rule 12) |

## Part D · Python tools

### D1. `Tools\probe_build_cost.py` (Phase 2 instrumentation)

| Part | What, why |
|---|---|
| Module docstring | How to run it (only through the queue) and the five things it does. It is research instrumentation: the runner was designed from its numbers |
| `TARGET_*` constants | UE5-UpdateBudget at commit `c25a996`, its UE subfolder, project file and editor target. Read-only for this project |
| `MUTATIONS` | One exact text change per code path: a game-module `.cpp` (`<` → `<=`), a plugin `.cpp` (`!=` → `==`), a UObject header default (`300.f` → `301.f`). `mutate()` insists the original text occurs exactly once, so a changed file can't be silently mis-mutated |
| `snapshot()` | Refuses a destination inside the target; `git rev-parse <commit>^{commit}` (a full hash, and proof the commit exists); `git archive` of the UE subfolder piped into Python's `tarfile` with `filter="data"` (no absolute paths or links escaping the folder). The target's working tree is never read: it is being developed in parallel |
| `run_logged()` | One command string (quoted by hand, as UE5-UpdateBudget's runner does, so `-ExecCmds="..."` reaches Unreal as written), its output into a step log, a timeout, and the wall time |
| `build()` | `Build.bat <EditorTarget> Win64 Development "-Project=..." -WaitMutex -NoHotReloadFromIDE "-Log=<step>_ubt.txt"`. Parses the console output for action lines (`[n/m] Compile …`, `Link …`) and the UBT debug log for "Parsing headers for" (UHT ran) and "Generated code is up to date" (`01b #2`), and for working-set messages (`01b #3`) |
| `editor_tests()` | `UnrealEditor-Cmd <uproject> [-game] -nullrhi ... -ExecCmds="Automation RunTests StartsWith:System.Core.HAL.FileManager;Quit" -ReportExportPath=...`: a fast engine test (`Core/Private/Tests/HAL/FileManagerTest.cpp:9`, all contexts) that exists in every Development editor, so the launch cost is measured even before the target has tests. Reads `index.json` |
| `main()` | Cold build, no-op build, three mutate/restore pairs, three test launches (editor cold, editor warm, `-game`); the manifest is rewritten after every step |
| *Phase 6:* the rest | `PROBE_TEST_FILTER` (the engine test above); timeouts 1,500 s per build and 420 s per test launch; `ACTION_LINE` (the regex for `[n/m] Compile/Link` lines); a local `sanitize()` and `git()` (the file predates `tt_common.py`); each step records errors, warnings, compile and link actions, UBT's total and its `Result:` line; the probe stops at the first failed build |
| What it does **not** do | Pin to the P-cores: the probe ran before the pinning rule existed, and its test launches measure cost, not performance. Builds are never pinned. Recorded in `09` |

### D2. `Tools\tt_common.py`

| Part | What, why |
|---|---|
| `performance_core_mask()` | Copied from UE5-UpdateBudget's `run_bench.py`: `GetLogicalProcessorInformationEx(RelationProcessorCore)` lists physical cores with an efficiency class; the P-cores have the higher class; their group-0 masks are OR-ed. On this i7-14650HX: `0xFFFF` (logical CPUs 0–15). Returns `None` on a non-hybrid CPU, so the code still works elsewhere |
| *Phase 6:* `PERFORMANCE_CORE_MASK` | Computed once at import; every caller uses this value |
| *Phase 6:* `ENGINE_ROOT`, `PROJECT_DIR`, `PACKAGED_GAME`, `PACKAGED_EXE`, `PACKAGED_SAVED`, `GATE_ARGS` | The engine install; this project; the packaged build's real executable (`Binaries\Win64\TestTrust.exe`, not the bootstrap) and its `Saved` folder; and the gate's command line, one definition shared by `run_checks.py` and `run_bench.py` (S3 simplify pass) |
| `pinned(command, console)` | Wraps a command as `cmd /v:on /s /c "start "" [/B] /wait /affinity <MASK> <command> & exit !errorlevel!"`. **Why this exact form:** a plain `cmd /c start "" /wait …` returns 0 whatever the program returns (tested: exit 3 and −1 both gave 0). `start` does set `ERRORLEVEL`, so the line ends with `exit !errorlevel!`; `/v:on` enables delayed expansion so the value is read *after* `start` returns (`%errorlevel%` would be expanded before); `/s` strips exactly the outer quotes. `/B` keeps a console program's output in our log. Tested: 3 → 3, −1 → 4294967295, quoted arguments intact (`01b #14`). Because delayed expansion would rewrite any `!…!` in the command, `pinned()` refuses a command containing `!` (self-review). Without a mask (a non-hybrid CPU) it returns the command unchanged |
| `pin_self(mask)`, `applied_mask()` | Copied from UE5-UpdateBudget's `run_bench.py`: `SetProcessAffinityMask` on the current process, so every child inherits the mask from its first instruction; `GetProcessAffinityMask` reads back what Windows actually applied (tested: a child process pinned itself and read back `0xFFFF`). For the Phase 5 gate script, whose every child is a timed run. **The mutation runner doesn't pin itself**, because it also starts builds, which keep all 24 logical CPUs; it pins each test launch with `pinned()` |
| `sanitize()` and `write_json()` | `sanitize` replaces the user profile path in its three spellings (as JSON escapes it, as Windows writes it, with forward slashes). **Phase 6:** it existed but nothing called it; now every manifest (`tt_mutate`, `run_bench`, `run_checks`) is written by `write_json()`, which sanitises the JSON text and writes it atomically (a temporary file, then `os.replace`) |
| `environment_record()` | Engine version from `Build.version`, compiler, CPU, GPU and driver, RAM, OS build, power plan, AC power, **CPU affinity**: written into every manifest (`Benchmarks/README.md`) |
| *Phase 6:* `affinity_description()`, `powershell()` | The mask as text for the record; one PowerShell query per fact (CPU, GPUs and drivers, RAM, OS build, power plan, AC power). The compiler entry is a fixed string (MSVC 14.44.35229, Windows SDK 10.0.22621.0, read from the Phase 4 build log), not detected at run time |

### D3. `Tools\tt_mutants.py` (the mutant generator)

| Part | What, why |
|---|---|
| `OPERATORS` (longest first) | So `>>=` is one token, not `>` `>` `=`; `->`, `::`, `++` are single tokens and can never be mistaken for `-`, `:` or `+` |
| *Phase 6:* `ASSIGNMENTS`, `ALL_OPERATORS`, `NO_MUTATE_MARKER` | The assignment operators (what makes a statement deletable); the six families in their fixed order; the text `tt-nomutate` |
| *Phase 6:* `Token` (dataclass) | `kind` (`ident`, `number`, `string`, `op`), `text`, `start`/`end` offsets, `line`, `col`, and whether whitespace touches it on the left and on the right |
| `SKIP_MACROS` | Arguments of `check`, `ensure`, `verify`, `UE_LOG`, `TEXT`, `CSV_*`, `TRACE_*`, `SCOPE_*`, `DECLARE_*`, `DEFINE_*`, `IMPLEMENT_*`, … are never mutated: assertions and logging aren't behaviour, and mutating a test-registration macro would mutate the tests |
| `NOT_DELETABLE_START` | Statement deletion never removes control flow (`return`, `break`, `if`, …) or a declaration (`const`, `auto`, built-in types) |
| `ROR`, `AOR`, `LCR` tables | The replacements per operator (`02` §7). ROR gives two mutants per ordering operator (`<` → `<=`, `>=`): a boundary shift and a negation, the reduced set that keeps the mutant count low while covering both kinds of comparison bug; `==` and `!=` give one each (each other) |
| `Mutant` (frozen dataclass) | File, operator, `start`/`end` offsets, original and replacement text, line, column, and a stable `id` = first 10 hex digits of SHA-1 of `file|start|end|operator|replacement`. Same commit → same ids, so reviews of equivalent mutants carry over between campaigns. **Phase 6:** the offsets are of the bytes as `git archive` writes them (CRLF here), so the same file with LF endings gives other ids; the command line now reads files with `newline=""` like the runner, so run on a snapshot it prints the campaign's ids. `apply()` refuses if the text at the offsets is not the expected original |
| `tokenize()` | One pass over the source: skips whitespace, `//` and `/* */` comments and whole preprocessor lines (with `\` continuations); keeps string, char and raw-string literals (`R"x(...)x"`) as single tokens so nothing inside them is mutated; records each token's line and column, and whether whitespace touches it on either side |
| *Phase 6:* literals and numbers | String and char literals may carry a `u8`, `u`, `U` or `L` prefix; a number is one token including hex digits, `'` separators and suffixes (`0x1Fu`, `1'000`, `2.5f`); `#` starts a preprocessor line only at the start of a line |
| `mark_mutable()` | A token can be mutated only inside a code block: a brace whose head (tokens since the last `;`, `{` or `}`) contains `namespace` is a namespace scope, `class`/`struct`/`enum`/`union` without `(` is a type body, anything else is code. Namespace-scope initialisers and class bodies are therefore never mutated. Tokens inside a skipped macro's parentheses are excluded, and so is every token on a line that contains the text `tt-nomutate` anywhere (meant for a comment, but not checked to be one) |
| `generate()` | Walks the mutable tokens. ROR/AOR/LCR only for **binary** operators, defined as whitespace on both sides (UE style), which excludes `TArray<int32>`, `AActor* A`, `T&& V` and unary minus. COND wraps an `if`/`while` condition in `!(…)`, unless it declares a variable or has an init-statement. SDL deletes assignment, increment and call statements |
| *Phase 6:* BOOL | `true` ↔ `false`, any identifier token with that text |
| *Phase 6:* the COND exclusion, exactly | Not mutated if the condition has a top-level `=` or `;` (a declaration or init-statement) or starts with `const` |
| *Phase 6:* `_matching`, `_top_level`, `_starts_statement`, `_statement_end` | The bracket that closes a given one; the tokens at depth 0 of a range; whether a token starts a statement (after `;`, `{`, `}` or `)` of a control header); where that statement ends |
| `_statement_level()` | **Fixed during F4:** the first version treated `I < N;` inside `for (…; I < N; ++I)` as a statement and planned to delete it. Each `{` now remembers the bracket depth it opened at; a statement must start at exactly that depth. Lambda bodies passed as arguments still count, because their `{` records the deeper level |
| `_deletable()` | An expression statement with a visible effect: a top-level assignment operator, `++`/`--`, or ending in `)` (a call). `Type Name …`, `TArray<…> X` and `AActor* X` patterns are declarations and are skipped |
| `--selftest` and the command line | A source with a define, a namespace-scope constant, `check`, `UE_LOG`, a template, a pointer, a declaration-condition `if`, a `for` loop, a raw string and a unary minus. The expected mutant list is written out by hand; any lexer change that alters it fails. It also checks that every mutant changes the text and that all ids are unique. Without `--selftest`, the script prints one line per mutant: `id file:line:col OP 'original' -> 'replacement'` |

### D4. `Tools\tt_mutate.py` (the runner)

| Part | What, why |
|---|---|
| Module docstring | The five commands, the safety rules and the fates, in one place |
| `manifest_path`, `load`, `save` | One JSON manifest per campaign in `Benchmarks/Raw/`. `save` uses `tt_common.write_json()`: atomic (a batch killed by the queue's timeout never leaves half a manifest) and sanitised |
| *Phase 6:* `BUILD_TIMEOUT_S` (1,200), `MIN_TEST_TIMEOUT_S` (120), `COMPILE_ERROR`, `KILLED_LIKE` | The build timeout; the floor of the test timeout; `error Cxxxx`, `error LNKxxxx` or `fatal error Cxxxx` (what makes a mutant stillborn); the fates that count as kills (killed, timeout, crash) |
| *Phase 6:* `git()`, `project_root`, `pristine_root`, `log_dir`, `read_text` | Read-only git calls with `--no-optional-locks` (no index refresh, so even `git status` writes nothing into a target); the snapshot's UE project; `_pristine/`; `Benchmarks/Raw/<campaign>/`; a text read that returns "" for a missing file |
| `check_destination()` | Allowed: outside the target repository, or inside it only if `git check-ignore` says the path is ignored (this project's own `Tools/_work/`). Anything else is refused |
| `snapshot()` | As in the probe: a commit object via `git archive`, never the working tree |
| `files_to_mutate()` | `.cpp` files under the UE project that match a `mutate` glob and no `exclude` glob, sorted (a stable order means stable batches) |
| `cmd_plan()` | Campaign id = timestamp + `_mut-<name>`, or `--campaign <id>` to **re-plan** an existing campaign that has no result and no baseline yet (it keeps the campaign's place in the machine queue; refused once anything ran, so results from two commits can never mix; used once, `09` P4-R); snapshot; a pristine copy of each target file in `_pristine/`; every mutant with `fate = None`; the environment record (with a `pinning` note: `cpu_affinity` applies to test launches, while builds stay unpinned); the config without the local repository path |
| `run_step()` | `Popen` with output to a log; on timeout `taskkill /PID <pid> /T /F` kills the whole tree (cmd → UnrealEditor-Cmd → any shader workers) |
| `build()` | Same command as the probe. Counts compile actions and looks for `error Cxxxx` / `error LNKxxxx`: a compile error makes the mutant *stillborn*; a failure without one is an infrastructure *error* |
| `run_tests()` | A fresh `UnrealEditor-Cmd` per mutant, pinned (`tt_common.pinned(..., console=True)`), with `-ExecCmds="Automation Now;RunTests <filter>;Quit"`: `Now` first skips the controller's fixed 5 s start delay (`01b #9`; the probe measured it in every launch), and its report in the snapshot's `Saved\TestTrustReports\` folder (git-ignored, and skipped by the portfolio link checker, because the engine also writes an HTML page with absolute asset links). Reads `succeeded`, `succeededWithWarnings`, `failed`, `notRun` and the names of failed tests from `index.json` (`01b #5`) |
| *Phase 6:* the engine log | `-abslog=<campaign>/<id>_a<n>_engine.log` keeps each launch's full engine log next to its build log (Rule 12's cross-check read them). `test_complete` records whether it contains `TEST COMPLETE`; it is stored, not used for the fate |
| `classify()` | The fate table of `02` §9 as a pure function. Order matters: a hung build is an error; no test result after a good build (the mutant couldn't be applied) is an error; a non-zero build exit is stillborn only with a compile error; a test timeout beats everything else; a missing report is a crash; then killed if anything failed, fewer tests completed than in the baseline, or the exit code was non-zero; otherwise survived |
| `restore()` | Writes every target file back from `_pristine/` if it differs, comparing the bytes (`newline=""` on both sides). **Fixed in Phase 7:** it compared through `read_text()`, which turns CRLF into LF, so a CRLF file never compared equal and was rewritten, with a new timestamp, at every batch start; UBT then recompiles it (`01b #1`) **[inferred; no campaign so far had more than one batch]**. Called at the start of every batch (undoes a batch killed mid-mutant) and after every mutant (in a `finally`) |
| `pending()` | Mutants without a fate, plus *error* fates with fewer than two attempts |
| `estimate_seconds()` | The median cost of mutants already run, or baseline + 60 s before any has run; used to stop **before** the budget would be exceeded |
| `cmd_batch()` | Restore → build and test the unmutated snapshot → refuse (exit 3) unless it built, exited 0, ran ≥ 1 test and failed none → test timeout = max(120 s, 3 × baseline) → for each pending mutant while the budget allows: apply, build, test, restore, classify, save. The build result starts as "nothing ran", and `OSError`/`ValueError` (a locked file, a file that changed since planning) are caught and stored in `detail`, so such a mutant becomes an *error* (retried once) instead of crashing the batch (found in the Phase 4 self-review, `07`) |
| *Phase 6:* resuming | Each run of `batch` is batch n+1 (`batch_index` = batches so far + 1). Its baseline gets a fixed 360 s test timeout. A mutant's `attempts` counts its runs, and each run's logs are named `<id>_a<attempt>_*`, so a retried *error* never overwrites the first attempt's evidence. Because the manifest is saved after every mutant, a batch killed at any point resumes at the next pending mutant |
| Stop reason, `stop_reason()` | `record["stopped"]` is `None` while the batch runs and is set when the loop ends: "time budget reached", or what `stop_reason()` returns: "errors left to retry in the next batch" (something is still pending, which after the loop can only be an *error* with an attempt left), "remaining mutants are errors with no attempts left" (nothing pending, but some fate is *error*), or "all mutants have a fate" (no *error* at all). **Fixed after P4-R:** the first version set it before the loop, so a running batch already claimed a reason. **Fixed in the mega-polish pass:** the last two reasons were the wrong way round (the code tested `not pending()`, and `pending()` is empty exactly when the errors are out of attempts), so a campaign that ended with errors said "all mutants have a fate". Found by `refusal_selftest`; no fate or score was affected (`09`) |
| `cmd_queue()` | Submits `batch` jobs to `tools\ue_queue.py` (`--timeout` = budget + 1,200 s, `--idle 900`, `--watch` the campaign's log folder) until nothing is pending, then writes the report; the command is passed as one pre-quoted string because the queue joins its arguments with spaces (a lesson from the first probe submission, `09` P2). Stops if a batch makes no progress |
| `scores()` | M1, M1 before review, M1-naive (`02` §9) |
| `cmd_report()` | The summary page: fates, the three scores, a per-operator table, cost per mutant and per batch, and the survivor table with review verdicts from `Tools/mutation/<name>_review.json` |
| `main()` | Reconfigures `stdout` to UTF-8 with `errors="replace"`. **Fixed after P4-R:** the Windows console's cp1252 couldn't print the report's `→`, and the driver crashed *after* a successful batch |
| *Phase 6:* defaults | `batch --max-seconds 1800`, `queue --batch-seconds 1800` (`02` §7). `main()` also clears an inherited `GIT_DIR`/`GIT_WORK_TREE` (H2) |
| `cmd_selftest()` / `safety_selftest()` / `patch_selftest()` / `crash_selftest()` | Eight classification cases (including the 4294967295 exit code of a failed run); the three scores on a known example; SC2: a throwaway repository with an **uncommitted edit** is snapshotted, and its tree hash, status and file time must be unchanged and the edit must not appear in the snapshot; the patch path (H2); and **crash recovery** (Phase 7): a child process runs `batch` with Unreal replaced by fakes and is killed (`os._exit`) right after a mutant was written and built. Then the manifest must still load, the mutant must still be pending, the file must still be mutated, and the interrupted batch must have no stop reason; a second child must restore the file first, run the mutant again and finish with "all mutants have a fate" |
| *Mega-polish:* `FAKE_BATCH_CHILD`, `FakeCampaign` | The child-process script of the crash self-test, now with two knobs: `crash` (kill the process during a mutant's test run) and `tests` (how many tests the fake run reports). `FakeCampaign` builds the one-mutant, one-file CRLF campaign those self-tests need (a "project" file, its pristine copy and a manifest under `Tools/_work/`) and, as a context manager, removes every trace afterwards, also when a check fails. It exists because a second self-test needed the same forty lines of set-up and clean-up; the crash self-test's checks are unchanged |
| *Mega-polish:* `refusal_selftest()` | The two refusals of `03` Phase 7 that need no Unreal. **(1) A filter that matches no test:** the fake baseline reports 0 tests; `batch` must exit 3 with "baseline not green", never attempt the mutant and leave the file alone. Without that rule a typo in the filter would make every mutant "survive" a suite that never ran. **(2) A file that changed since planning:** the pristine copy is edited so the mutant's recorded text is no longer at its recorded offsets. `Mutant.apply()` raises, so the mutant is never built: it becomes an *error* with the reason in `detail`, the second batch retries it once, a third batch runs nothing, the file stays as the pristine copy, and the three batches' stop reasons come out in order ("errors left to retry in the next batch", then "remaining mutants are errors with no attempts left" twice). This case found the stop-reason bug above |

### D5. `Tools\mutation\sample.json`

| Key | Value | Why |
|---|---|---|
| `name` | `sample` | Campaign ids and the review file name |
| `repo_name`, `repo`, `commit` | `UE5-TestTrust`, this folder, `HEAD` | The sample lives in this repository. `HEAD` is resolved to a full hash at plan time and stored, so the campaign stays pinned. The local path is not copied into the manifest |
| `project_subdir`, `uproject`, `editor_target` | `TestTrust`, `TestTrust.uproject`, `TestTrustEditor` | What to snapshot and build |
| `mutate` / `exclude` | `Source/TestTrustSample/Private/*.cpp` / `*/Tests/*`, `*Module.cpp` | Only the rules file remains |
| `test_filter` | `StartsWith:TestTrust.Sample` | Exactly this suite (`01b #5`) |
| `operators` | all six | |

### D6. `Tools\mutation\sample_review.json`

| Key | Why |
|---|---|
| `8125da701a`, `1c78e5d36c`: `equivalent` | The two equivalent survivors predicted in `09` P4-R, each with the reason no input can tell it from the original. `report` removes them from both sides of M1 and still prints M1 before the review |
| `62c038c366`: `real gap` | The deliberate boundary gap. Recorded, never excluded: it stays a survivor in M1 |
| Keys are mutant ids | Ids hash the file path, offsets, operator and replacement (D3), so the review carries over to any later campaign at a commit where that file is unchanged |

### D7. *Phase 6:* the other campaign configs (`Tools\mutation\`)

| File | What, why |
|---|---|
| `sample_repeat.json` | `sample.json` with `commit` pinned to `03771bf` instead of `HEAD`: S8 repeats the P4-R campaign on exactly the same snapshot, after `HEAD` had moved on |
| `updatebudget.json` | M-P1: `repo_name` UE5-UpdateBudget, its local path, `commit` `b890bc6`, `project_subdir` `UpdateBudget`, `mutate` only `Plugins/UpdateBudgetCore/Source/UpdateBudgetCore/Private/UpdateBudgetScheduler.cpp`, `test_filter` `StartsWith:UpdateBudget.Scheduler`, all six operators. The local path is used only by `git archive` and never copied into the manifest |
| `updatebudget_review.json` | The S6 review: `fbd237213c` equivalent (the tie-break, with the `IntroSort` reason); `0072839e65`, `84989a4f35`, `60ff682b30` real gaps, each with the input no test uses. Shared by the before and after campaigns, because their ids are identical |

---

### D8. `Tools\make_charts.py` (Phase 10)

Draws `Media\gate_rates.png` (the S5 table: each rule's flag rate per config, both baselines, with the 5% line) and `Media\gate_runs.png` (every S4 run's median `GameThreadTime` by batch and config) from the committed manifests only. It reuses `tt_gate.evaluate`, so the chart can't disagree with the evaluation report. `matplotlib` with the `Agg` backend (no window).

---

## Part E · Step S1: the probe plugin (`Plugins\TestTrustProbe\`)

### E1. `Public\TTProbeWindow.h` and `Private\TTProbeWindow.cpp`

The arithmetic of a gate run, kept free of UObjects so it can be tested frame by frame without a world (the same split as UE5-UpdateBudget's pure scheduler).

| Line | What it does, and why |
|---|---|
| `enum class ETTProbeEvent : uint8 { None, Start, Stop }` | What the subsystem must do on the frame just advanced. `enum class` keeps the names scoped and stops accidental conversion to `int` (`04` §12); `uint8` because three values need one byte |
| `struct FTTProbeWindow` with `WarmupSeconds = 5.0`, `CaptureSeconds = 20.0` | Plain public data with the gate's defaults (`02` §7); the subsystem copies the command-line values in |
| `ETTProbeEvent Advance(double DeltaSeconds)` | Called once per frame with that frame's delta. It returns `Start` once, then `Stop` once, and `None` otherwise |
| `const double Step = FMath::Max(DeltaSeconds, 0.0);` | A negative delta can't move time backwards into the window (tested: `IgnoresNegativeDelta`) |
| `PhaseElapsed + HalfFrame >= WarmupSeconds` | **The half-frame rule.** A fixed 1/60 s step reaches the engine as the float 0.016666668 s, so after 300 frames the sum is a hair above or below 5.0 depending on rounding. Comparing with half a frame of slack makes the window open after exactly round(5.0 / step) = 300 frames and last exactly round(20.0 / step) = 1,200 frames (tested: `FixedStepFrames`). *Alternative:* counting frames directly, which would break real-time runs whose deltas vary; time with a half-frame tolerance serves both |
| `PhaseElapsed = 0.0` on `Start` | The capture is measured from its own start, so a long warm-up's rounding error can't leak into the capture length |
| `++CapturedFrames` before the stop check | The Stop frame belongs to the capture: 1,200 frames means frames 301–1,500 at 60 fps. So a capture always has at least one frame, and `CaptureSeconds = 0` captures exactly one (documented in the header and tested, after the code review asked) |
| `private: enum class EPhase { Warmup, Capture, Done }` | The three states. Private, because callers only need `IsDone()`; the inline getter may use it although it is declared below it (a class body is complete inside its own member functions, `04` §13). (An `IsCapturing()` getter was removed in the simplify pass: nothing called it) |
| `struct FTTInjectionSchedule { Milliseconds, Every }` | The injected regression: how much, and on which frames |
| `ShouldInject(int64 FrameIndex)` | `IsActive() && (Every <= 1 \|\| FrameIndex % Every == 0)`: every frame by default, every Nth for the exploratory spiky experiment (`02` §12). `int64` because a frame counter at 60 fps passes `int32` after about 414 days: cheap insurance |
| `static double Spin(double Milliseconds)` | Busy-waits on `FPlatformTime::Seconds()` (QueryPerformanceCounter on Windows, `Core/Public/Windows/WindowsPlatformTime.h:23`) until the time has passed. The loop compares the same expression it returns (`(Now − Start) × 1000`), so the result can never come out a rounding error short of the request (code review: comparing against an absolute end time could return 0.4999… ms for 0.5). **Wall time, not a loop count**, so the injected cost is the same at any CPU clock, which is what makes the regression's size known. It returns the time actually spent, which the test checks is never shorter than asked |

### E2. `Public\TTProbeSubsystem.h` and `Private\TTProbeSubsystem.cpp`

| Line | What it does, and why |
|---|---|
| `struct FTTProbeOptions` | The run's options in one place, with the defaults of `02` §7. A plain struct (not a `USTRUCT`): nothing needs reflection. It holds an `FTTInjectionSchedule` directly, so the metadata and the spin read one copy of the injection settings (simplify pass) |
| `static FTTProbeOptions FromCommandLine(const TCHAR* CommandLine)` | Takes the command line as a parameter instead of reading `FCommandLine::Get()` itself, so the parsing is testable with a fake command line (`Options.Parse` test) |
| `FParse::Param(CommandLine, TEXT("TTProbe"))` | True if the token `-TTProbe` is present (`Core/Public/Misc/Parse.h:127`) |
| `FParse::Value(..., TEXT("TTWarmup="), Read.WarmupSeconds)` etc. | The `double`, `int32` and `FString` overloads (`Parse.h:58, 60, 71`). A missing value leaves the default untouched. The run tag is read with `bShouldStopOnSeparator = false`, so only whitespace ends it, not `,` or `)` (`Core/Private/Misc/Parse.cpp:299`; code review) |
| `TTProbe::ClampFinite(Value, Default, Max)` | A finite value clamped to [0, Max]; `nan` or `inf` fall back to the default. **Code review:** `FMath::Max(0.0, NaN)` is NaN, and `-TTWarmup=inf` would have kept the window shut forever, so the run would never end. Warm-up and capture are capped at 3,600 s, the injection at 100 ms; `InjectEvery` ≥ 1 |
| `ShouldCreateSubsystem(Outer)`: `Super::…` and `FParse::Param(..., "TTProbe")` | **Simplify pass:** without `-TTProbe` the subsystem is never created, so a normal game pays nothing, not even a tick (`Runtime/Engine/Public/Subsystems/WorldSubsystem.h:34`; the world-type filter still applies through `Super`) |
| `UCLASS(MinimalAPI) class UTTProbeSubsystem : public UTickableWorldSubsystem` | A world subsystem has the world's lifetime: created with the world, destroyed with it, one per world, no actor to place or lose. The tickable variant ticks every frame **on the game thread after `TG_PostPhysics`, inside the frame** (`Runtime/Engine/Private/LevelTick.cpp:1750, 1778, 1821`), so time spent in its `Tick` is part of `GameThreadTime` (`01b #12`). It becomes tickable only after `Initialize` (`Runtime/Engine/Private/Subsystems/WorldSubsystem.cpp:68–78`). `MinimalAPI` + `UE_API` on members is 5.8's export convention (`04` §10) |
| `DoesSupportWorldType`: **Game only** | **Code review:** with PIE allowed, `-TTExit` would have quit the whole editor (`RequestExit` ends the process), and every PIE client would have opened its own window. Editor worlds never run the probe either |
| `TTProbe::GWindowStartedThisProcess` | One window per process. **Code review:** a second world (a map change) would otherwise open a second window and fire a second `BenchStart`. The gate's workload never changes map; map travel during a run is a stated limit (header comment, `02` §12), not something the probe tries to survive. A game-instance subsystem would survive travel, but it would replace the world-scoped design for a case the gate never has (altitude review, kept as is) |
| *Phase 6:* `bRunning`, `FrameIndex`, the "already ran" line | `bRunning` is set only in the world that opened the window; any later world logs `Probe already ran its window in an earlier world of this process; inactive here.` and does nothing. `FrameIndex` counts this subsystem's ticks: the injection schedule and the `BenchStart on frame N` line use it |
| `OnWorldBeginPlay(UWorld& InWorld)` | Reads the options once the world is playing. Not in `Initialize`: the world exists earlier than play begins, and the window must count from play |
| `CSV_METADATA(TEXT("TTRunTag"), …)` and the other four keys | The run's description goes into the capture's metadata row (`Core/Public/ProfilingDebugging/CsvProfiler.h:85`), so each CSV says which tag, window and injection produced it; `csv_stats.py` reads it back (keys lower-cased: `ttruntag`, `ttinjectms`, …) |
| `if (!Window.IsDone() && Options.Injection.ShouldInject(FrameIndex)) { CSV_SCOPED_TIMING_STAT(TestTrustProbe, Injected); Spin(...); }` | Injection from the first frame (so the warm-up reaches the injected steady state) until `BenchEnd`. **Code review:** the first version kept spinning after the window, forever without `-TTExit`. The scoped stat records the time spent in the braces as the CSV column `TestTrustProbe/GameThread/Injected` (`CsvProfiler.h:120–122`). **Found in S1's check:** timing stats get the thread's name as a middle segment; the first scripts looked for `TestTrustProbe/Injected` and found nothing |
| `case Start:` `CSV_EVENT(TestTrustProbe, TEXT("BenchStart"))` and a log line | The event the run's `-csvStartOnEvent=BenchStart` waits for (`Runtime/Core/Private/ProfilingDebugging/CsvProfiler.cpp:5081`). The capture begins at the next frame, so the event and the log line are outside the measured frames (and `BenchStart` never appears in the CSV itself, `09` S1) |
| `case Stop:` `CSV_EVENT_NOLOG(TestTrustProbe, TEXT("BenchEnd"))` | `-csvStopOnEvent=BenchEnd` (`CsvProfiler.cpp:5090`) ends the capture after this frame, so this frame **is** measured. **Simplify pass:** `CSV_EVENT` would also write a log line (`CsvProfiler.cpp:4797–4799`), a run-to-run-variable cost in the last captured frame; the `NOLOG` variant (`CsvProfiler.h:64`) doesn't, and the "BenchEnd on frame…" line moved to the first frame after the window |
| `case Stop:` `EndFrame = GFrameCounter` | The engine's frame number on the `BenchEnd` frame (`06` §16). **Altitude review (S2):** the frames since the end are counted from it, and `IsCaptureDone()` uses it, instead of a counter the probe increments in its own tick |
| `default:` with `FramesSinceEnd = GFrameCounter - EndFrame`, `== 1` (log), `== ExitDelayFrames` (exit) | After the window: log once, then quit `ExitDelayFrames` (3) frames later so the CSV profiler finishes its file first (UE5-UpdateBudget's value). `RequestExit(false, ...)` is a normal, non-forced exit (`Core/Public/GenericPlatform/GenericPlatformMisc.h:1086`). **Simplify pass:** `==` makes both one-time actions without the old "set `bExitWhenDone` to false" latch, which made `GetOptions()` stop matching the command line |
| `IsCaptureDone()`: `Window.IsDone() && GFrameCounter > EndFrame` | For a workload's end-of-run report. **Altitude review (S2):** the first version returned `Window.IsDone()`, which is already true on the last captured frame, so the workload had to wait one more tick itself, and which frame it reported on depended on whether the probe or the workload ticked first. `GFrameCounter` is the same in every tick of a frame and grows by 1 after all of them (`06` §16), so "true from the first frame after `BenchEnd`" holds in either tick order, for every workload |
| `DEFINE_LOG_CATEGORY_STATIC(LogTTProbe, Log, All)` | A log category private to this file; its lines (`Probe active…`, `BenchStart on frame…`, `BenchEnd on frame…`) are what the step checks read |
| `CSV_DEFINE_CATEGORY(TestTrustProbe, true)` | `true` = enabled by default, so a capture contains the category without `-csvCategories` (`CsvProfiler.h:50`) |
| `GetStatId()` → `RETURN_QUICK_DECLARE_CYCLE_STAT(..., STATGROUP_Tickables)` | Required by `FTickableGameObject` (pure virtual in `UTickableWorldSubsystem`, `Runtime/Engine/Public/Subsystems/WorldSubsystem.h:92`); groups the tick under "Tickables" in `stat` views |

### E3. `Private\Tests\TTProbeTests.cpp`

| Test | What it proves |
|---|---|
| `TestTrust.Probe.Window.FixedStepFrames` | At the engine's float 1/60 s step: `Start` on frame 300, `Stop` on frame 1,500, 1,200 captured frames, exactly two events |
| `Window.ZeroWarmup` | No warm-up: `Start` on the first frame; a 0.1 s capture is 6 frames; a 0 s capture is exactly 1 frame (the documented minimum) |
| `Window.VariableStep` | Alternating 10 ms / 30 ms frames (real-time runs): `Start` on frame 6, `Stop` on frame 12. **Found while writing it:** 10 ms / 20 ms frames put a running sum exactly on 0.1 s, a floating-point tie whose outcome depends on rounding; the test uses values with a clear margin, and the expected frames of every window test were simulated in Python before the build |
| `Window.IgnoresNegativeDelta` | Time can't run backwards into the window |
| `Injection.Schedule` | 0 ms never injects; every frame by default; with `Every = 3`, frames 0 and 3 inject and frames 1 and 2 don't |
| `Injection.Spin` | Never shorter than asked; under 50 ms for a 0.5 ms request (a loose bound on purpose, so preemption can't make the test flaky) |
| `Options.Parse` | Every option parsed; clamps applied; `inf` and `nan` fall back to the defaults; a run tag keeps its commas; nothing enabled without `-TTProbe` |
| Shared helper `TTProbeTests::Run` | One frame loop for every window test, with a per-frame delta function (the constant-delta form forwards to it); the variable-step and negative-delta tests use it instead of their own copies (simplify pass) |
| *Phase 6:* `FixedStep60`, `FWindowTrace` | The engine's float 1/60 s step as a constant; the record a run returns (the 1-based frame of `Start`, of `Stop`, and the number of events) |

### E4. `Tools\csv_stats.py` and `Tools\run_checks.py`

| Part | What, why |
|---|---|
| `csv_stats.py` | Copied from UE5-UpdateBudget's `Tools\csv_stats.py` at `b890bc6`; only the default columns, the run-tag key (`ttruntag`) and the self-test's event names changed. *Phase 6*, function by function: `percentile` (linear interpolation on a sorted list); `summarize` (n, mean, min, median, p95, p99, max); `load_capture` (a capture is **finalised** when it has ≥ 3 rows, the last starts with `[` (the metadata row) and the second-to-last extends the first header: then the **end** header is authoritative, because columns can be added during a capture, and the metadata keys are lower-cased); `frame_events` (the `EVENTS` cell split on `;`, timestamps after `##` removed); `column_values` (empty cells skipped); `summarize_rows`; `analyse` (optional `--skip` of leading frames, events counted with every `PSO/…` grouped as `PSO`, optional `--split-event` into pre / event frame / post). `DEFAULT_COLUMNS` = `FrameTime`, `GameThreadTime`, `RenderThreadTime`, `GPUTime`, `TestTrustProbe/GameThread/Injected`; `csv.field_size_limit` is raised for very wide rows. `--selftest` checks `percentile`, `summarize` and `frame_events` against hand-worked values; `load_capture` is exercised by every real run, not by the self-test |
| `run_checks.py` | The checks of one step as **one queue job**: both builds (counting `warning Cxxxx` / `error Cxxxx`, and requiring `Result: Succeeded`), the automation tests (`StartsWith:TestTrust`, `index.json` from `TestTrust\Saved\Automation\Reports`), a packaged Development build (`BUILD SUCCESSFUL`, plus the cook's summary line), then the step's own runs. Builds are unpinned; packaged runs go through `tt_common.pinned()`. *Phase 6:* `run()` (one logged step, a tree kill on timeout), `common()` (the four shared checks, stopping at the first failure), timeouts 3,600 s per build, 900 s for tests, 600 s per run; the manifest is written by `write_json()` after every step; exit 1 if any step failed, 2 for an unknown step |
| `packaged_run()` | Deletes `GameUserSettings.ini` first (it can override VSync and frame-rate caps), launches `TestTrust.exe` with the gate arguments (fixed step 60, 1280×720 windowed, `-novsync`, `-nosound`, `-traceautostart=0`, CSV start and stop on the probe's events, `-TTProbe -TTExit`), then moves the newest CSV into `Benchmarks\Raw\`, analyses it, and keeps the probe's log lines |
| `step_s1()` | Two runs with the same 3 s warm-up and 10 s capture: `X10` (1.0 ms injected per frame) and `X0` (none). Expected: 600 captured frames each; `BenchStart` on frame 180; `Injected` ≈ 1.0 ms only in `X10`; `GameThreadTime` higher by about 1.0 ms in `X10`. Results in `09` S1 |
| *Phase 6:* `step_s2()`, `step_s2editor()`, `editor_run()`, `STEPS` | S2: the S1 runs again, a priming run, W = 64 / 128 / 256 at N = 1,000 and a repeat without `-TTWork` (`09` S2). `s2editor`: two uncooked, unpinned runs in the editor's `-game -nullrhi` mode (nothing is timed), reading the probe and workload lines from the engine log. `STEPS` maps the step names to these functions |


---

## Part F · Step S2: the deterministic workload (`Source\TestTrust\`)

The gate needs a workload whose frames cost the same in every run and whose cost is on the game thread, so that an injected 0.25 ms shows up in `GameThreadTime`. It is adapted from UE5-UpdateBudget's demo (`b890bc6`): the same "sense → decide → act" agent and compute knob, without that project's budget scheduler. It lives in the **game module**, not in the plugin: the plugin is the reusable part (window, injection, metadata, exit), and any project brings its own workload (`02` §4.2).

### F1. `Public\TTWorkloadBrainComponent.h` and `Private\TTWorkloadBrainComponent.cpp`

| Line | What it does, and why |
|---|---|
| `UENUM() enum class ETTBrainState : uint8 { Patrol, Alert }` | The agent's state. `UENUM` makes it visible to reflection (and so to the details panel and the debugger's watch formatting); `uint8` keeps it one byte (`04` §12) |
| `UCLASS(ClassGroup = (TestTrust)) class UTTWorkloadBrainComponent : public UActorComponent` | A component, so the per-agent work ticks once per agent through the engine's own tick system, as gameplay code usually does. `ClassGroup` only sorts it in the editor's "Add Component" menu |
| *Phase 6:* the tunables (`UPROPERTY(EditAnywhere)`) | `PatrolRadius` 300 cm, `PatrolAngularSpeed` 0.5 rad/s (1.5 m/s at that radius), `AlertRadius` 1,500 cm, `AlertConeCos` 0.5 (a 60° half-angle), `ComputeIterations` 128. Editable in a Blueprint subclass; the gate uses the C++ defaults |
| *Phase 6:* `GetPatrolAngle(TotalTime)`, `GetStateChanges()` | The one angle formula, shared by `GetPatrolPosition` and the tick (`PhaseRadians + PatrolAngularSpeed × TotalTime`); the count the end-state hash includes |
| Constructor: `PrimaryComponentTick.bCanEverTick = true; TickGroup = TG_PrePhysics` | Components don't tick unless asked (`bCanEverTick` defaults to false, `Runtime/Engine/Classes/Engine/EngineBaseTypes.h:213`). `TG_PrePhysics` (`EngineBaseTypes.h:86`) is where UE5-UpdateBudget's native baseline ran; it is before the probe's tick (after `TG_PostPhysics`), but both are inside the game thread's frame, so both count in `GameThreadTime` |
| `InitPatrol(Center, Phase)` | Sets the patrol circle. Called between `SpawnActorDeferred` and `FinishSpawning`, so the brain is set up before `BeginPlay` and before its first tick |
| `SetComputeIterations` / `GetComputeIterations` | The calibration knob, clamped to ≥ 0. The getter is also read from the class default object, so the workload subsystem knows the default without spawning anything |
| `GetPatrolPosition(TotalTime)` | The patrol position as a closed-form function of time: the subsystem places each agent at its time-0 position, so the start-position hash doesn't depend on the first tick |
| `TickComponent`: `PatrolTime += DeltaTime` | Accumulated time. Under `-deterministic` (fixed step 1/60 s), every run adds the same floats in the same order, so every run computes the same positions to the bit |
| One angle → `Cos`, `Sin`, `Position`, `Forward` | Position and walking direction (the tangent of a counter-clockwise circle) from one pair of trig calls |
| **Sense:** `GetFirstPlayerController()`, `PlayerCameraManager`, `GetCameraLocation()` | Each agent asks for the player's camera itself, as real perception code would; that per-agent lookup is part of the deliberate workload. The cone test compares `dot(F, v) > cos · |v|`, which equals the normalised test without a division |
| **Decide:** `Patrol` ↔ `Alert`, `++StateChanges` | A state that depends on the camera's path, so two runs agree only if they sensed the same thing; the state-change count goes into the end-state hash |
| **Act:** `SetActorLocationAndRotation(Position, FacingDirection.Rotation())` | One transform update per frame (location and rotation together, so the scene is updated once, not twice) |
| The compute loop, stored in `ComputeSink` | Stand-in for heavier logic: `ComputeIterations` rounds of `Fmod(Sink * 1.000123 + Sin(Sink + i), 1000)`. Storing the result in a member keeps the optimiser from deleting the loop. Calibrated in S2 (`09`) so the frame is game-thread bound |

### F2. `Public\TTWorkloadAgent.h` and `Private\TTWorkloadAgent.cpp`

| Line | What it does, and why |
|---|---|
| `PrimaryActorTick.bCanEverTick = false` | The actor itself has no per-frame work; only its brain ticks, so the tick count is one per agent |
| `CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"))`, `RootComponent = Mesh` | The visible cube, as the root, so moving the actor moves the mesh |
| `SetCollisionEnabled(NoCollision)`, `SetGenerateOverlapEvents(false)`, `SetCastShadow(false)` | The gate measures gameplay logic, not physics, overlaps or shadow rendering: these keep the cost on the game thread's gameplay code |
| `static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"))` | Engine content loaded in the constructor (`Runtime/CoreUObject/Public/UObject/ConstructorHelpers.h:77`). `static`: the lookup runs once per class, not once per agent. The packaged build contains the cube because `Config\DefaultGame.ini` lists `+DirectoriesToAlwaysCook=(Path="/Engine/BasicShapes")` |
| *Phase 6:* `SetRelativeScale3D(FVector(0.5))`, `if (CubeMesh.Succeeded())` | The engine cube is 1 m; half of it is a 50 cm agent. If the cube isn't found (uncooked content missing) the agent has no mesh but still works: the workload is the brain, not the drawing |
| `Brain = CreateDefaultSubobject<UTTWorkloadBrainComponent>(TEXT("Brain"))` | The brain, created with the actor; `UPROPERTY` + `TObjectPtr` keep both components visible to the garbage collector |

### F3. `Public\TTWorkloadSubsystem.h` and `Private\TTWorkloadSubsystem.cpp`

| Line | What it does, and why |
|---|---|
| `struct FTTWorkloadOptions` and `FromCommandLine(CommandLine)` | `-TTAgents=` (0 to 20,000; 0 = no workload), `-TTSeed=`, `-TTWork=` (≥ 0). **Simplify pass:** the defaults come first (the work default is read from the brain's class default object, `GetDefault<UTTWorkloadBrainComponent>()`), then the command line, then the clamps: the probe's own pattern. The first version kept a `-1` "use the default" sentinel plus a second `EffectiveComputeIterations` member; now `Options` holds the value actually used. A negative `-TTWork=` now means 0, no longer "the default" |
| *Phase 6:* `TTWorkload::GridSpacing` 400, `GridJitter` 100, `AgentHeight` 25, `CameraHeight` 400, `CameraMinRadius` 1,500, `CameraPitchDegrees` −15, `CameraLapSeconds` 20 | All in cm, degrees or seconds. The camera circle's radius is max(15 m, half the arena's half-width) |
| `ShouldCreateSubsystem`: `Super::…` and `NumAgents > 0` | **Code review:** without `-TTAgents` there is no subsystem at all, so a normal game or PIE session pays nothing (the same gate as the probe's `-TTProbe`) |
| `DoesSupportWorldType`: Game and PIE | Unlike the probe, the workload is harmless in PIE (it never quits the process), so it can be watched in the editor with `-TTAgents=` on the editor's command line |
| `OnWorldBeginPlay`: options, `SpawnAgents`, the spawn log line, the camera, `CSV_METADATA` | Spawning in `OnWorldBeginPlay`, so it happens during the warm-up, never in the capture. The log line (`Spawned N agents (seed, work) in X ms; start-position hash 0x…`) is what the determinism check reads. Metadata `TTAgents`, `TTSeed`, `TTWork` sit next to the probe's in the capture |
| `TTWorkload::ArenaHalfExtent(Count)` | Half the width of the square grid, shared by the spawn and the camera path. **Simplify pass:** the camera radius is computed once in `OnWorldBeginPlay`, not every frame from a member that `SpawnAgents` set as a side effect |
| `SpawnAgents`: `FRandomStream Random(Options.Seed)` | A seeded linear congruential generator (`Runtime/Core/Public/Math/RandomStream.h:19, 364`): the same seed gives the same jitter and phases on every machine and run, unlike `FMath::FRand` |
| *Phase 6:* the grid | `Side` = ⌈√N⌉; agent `i` sits in column `i mod Side`, row `i / Side`, centred on the origin, plus a jitter of ±1 m in x and y; then a random phase in [0, 2π). Three random draws per agent (x jitter, y jitter, phase) in a fixed order, so the same seed gives the same layout |
| *Phase 6:* a failed spawn | Logged as an `Error` (`Spawning agent N failed; the workload is incomplete.`), which makes the run invalid in `run_bench.py`; the loop goes on, so the log shows how many failed |
| `SpawnActorDeferred` … `InitPatrol` … `FinishSpawning(FTransform(StartPosition))` | Deferred spawn (`Runtime/Engine/Classes/Engine/World.h:3851`, `Runtime/Engine/Classes/GameFramework/Actor.h:3117`): the actor exists but hasn't run its construction script or `BeginPlay`, so the brain is configured first. `AlwaysSpawn`: agents never collide, so there is nothing to adjust |
| `PositionHash = FCrc::TypeCrc32(FVector3f(StartPosition), PositionHash)` | A running CRC over the bytes of each start position (`Runtime/Core/Public/Misc/Crc.h:36`); chaining gives one CRC over all positions without buffering them. `FVector3f`: 12 bytes with no padding, so the bytes hashed are exactly the three coordinates |
| `Tick`: `UpdateCamera(GetWorld()->GetTimeSeconds() - BeginPlayTime)` | The camera's path depends only on world time, which is the same in every fixed-step run, so the agents sense the same camera in every run |
| *Phase 6:* `if (Agents.IsEmpty()) return;`, `LogTTWorkload` | No agents, nothing to move or report. The log category of the spawn and end-state lines that the scripts read |
| `Tick`: end-of-run report when `Probe->IsCaptureDone()`, once (`bEndReported`) | The determinism check: `HashState` over every agent's location, rotation and state-change count, logged as `End-state hash 0x… (N state changes) at world time T s`. **Altitude review:** the first version waited one extra tick with a three-state counter, because the probe said "done" already on the last captured frame and the two subsystems tick in no guaranteed order, so the hashed frame depended on the order. The fix moved into the probe: `IsCaptureDone()` is true only from the first frame after `BenchEnd` (E2), so the report always lands on that frame, outside the capture, in either order |
| `HashState(OutStateChanges)` | **Code review:** the position alone is a closed-form function of time and would match even if two runs sensed or decided differently; adding rotation (which faces the player when alert) and the state-change count makes the hash notice that |
| `UpdateCamera`: a circle of `CameraRadius`, 4 m up, pitch −15°, one lap per 20 s | Spawned as an `ACameraActor` and made the view target. Re-applied each frame only if something else changed the view target (`APlayerController::SetViewTarget`, `Runtime/Engine/Classes/GameFramework/PlayerController.h:2154`), so the default pawn can't take the view back |
| `GetStatId()` | As in the probe: required by `FTickableGameObject` |


---

## Part G · Step S3: the gate tools (`Tools\run_bench.py`, `Tools\tt_gate.py`)

### G1. `Tools\run_bench.py` (copied and adapted from UE5-UpdateBudget's, `b890bc6`)

| Part | What, why |
|---|---|
| `EXE`, `SAVED`, `COMMON_ARGS` = `tt_common.PACKAGED_EXE`, `PACKAGED_SAVED`, `GATE_ARGS` | The **real** game `Build\Windows\TestTrust\Binaries\Win64\TestTrust.exe`, not the bootstrap `Build\Windows\TestTrust.exe`, which only starts it: launching the real one makes the game a direct child, so its exit code and its kill are reliable (UE5-UpdateBudget's finding). The arguments: fixed step 60, 1280×720 windowed, `-novsync`, `-nosound`, `-unattended`, `-traceautostart=0`, CSV start and stop on the probe's events, `-TTProbe -TTExit`. **Simplify pass:** one definition in `tt_common.py`, shared with `run_checks.py`, so the gate measures under exactly the string the S1/S2 checks proved |
| `COLUMNS` = `csv_stats.DEFAULT_COLUMNS` | The columns every run's statistics are kept for |
| `CONFIGS` | Each name maps to (milliseconds, every N-th frame). `X0`, `X025`, `X05`, `X10`: 0, 0.25, 0.5 and 1.0 ms of injected game-thread time on every frame, passed as `-TTInjectMs=`. **Mega-polish:** two spiky configurations for the exploratory batch only, `S4E16` (4 ms on every 16th frame: the same 0.25 ms per frame on average as `X025`, in 6.25% of the frames, so above the p95's 5%) and `S8E64` (8 ms on every 64th frame: 0.125 ms on average, in 1.6% of the frames, so below the p95 and above the p99's 1%). `launch()` adds `-TTInjectEvery=N` only when N > 1, so the four standard command lines are byte-identical to v1's. The manifest records `inject_ms` and `inject_every` per run |
| *Phase 6:* the flags | `--configs` (default `X0`), `--rounds` (required), `--agents` 1,000, `--work` 128, `--seed` 1, `--warmup` 5, `--capture` 20, `--cooldown` 3 s between runs, `--label`, `--primes` (discarded priming runs: default 1, the v1 protocol; gate v2 uses 2; 0 for none. **Mega-polish:** it replaces the old on/off `--no-prime`, because v2 needs a count, `02` §7). A warning if the rounds aren't a multiple of the configs (the rotation would be unbalanced) |
| `SetThreadExecutionState(ES_CONTINUOUS \| ES_SYSTEM_REQUIRED \| ES_DISPLAY_REQUIRED)` | The laptop must not sleep or blank the display during a 20-minute batch (copied from UE5-UpdateBudget) |
| `pin_self(mask)` before anything else | Every child inherits the P-core mask from its first instruction; `applied_mask()` (read back from Windows) goes into the environment record. Refuses to measure if pinning fails, **or if the mask is unknown** (code review: the first version then ran unpinned without a word) |
| `launch()` | `Popen` the real exe, `wait(timeout)`, and in `finally` kill the tree if it is still alive, so a hung run can't run into the next one |
| *Phase 6:* `STARTUP_MARGIN_SECONDS` = 180 | A run's timeout is warm-up + capture + 180 s: generous for a cold start, short enough that a hung game can't hold the queue |
| Rotation | In round r the configs start at position (r − 1) mod k, so with a multiple of k rounds every config sits in every position equally often |
| `collect()` / `problems()` | Moves the CSV and the game log into `Benchmarks\Raw\<batch>_<Config>_r<round>.*` (never overwriting), analyses the capture with `csv_stats.py`, keeps the workload's start-position and end-state hash lines. `problems()` is **the one definition of validity**: a run is valid only if it exited 0 (else `exit code N` or `timed out`), its capture is readable, finalised, has exactly the expected frame count and contains `BenchEnd` (`BenchStart` starts the capture, so it is never inside it: `09` S1), and its log has no errors. Invalid runs stay in the manifest, with their reasons, and are never judged. **Code review:** a crashed run's stub CSV made the analysis raise and stopped the whole batch; it is now one more reason (`capture unreadable`). **Altitude review:** the exit code was checked outside `problems()`, so a run could be invalid with no reason listed |
| `write_manifest()`, `unique_path()`, `write_summary()` | The manifest, through `tt_common.write_json()` after every run (atomic, sanitised), so a killed batch loses nothing. `unique_path` refuses to overwrite any raw file. The summary: per config, the median across valid runs of each run's statistic with [min–max], the invalid runs, and the environment record |
| *Phase 6:* the priming run and the exit code | A priming run (round 0, the first config) is recorded with `priming: true` and never judged. The first is named `<batch>_<Config>_r0_prime`, as in v1; a second is `_r0_prime2`, so raw names never collide. Each run expects exactly round(capture × 60) frames. `main` exits 1 if any non-priming run is invalid |
| *Mega-polish:* the summary's `Injected mean` column | The median of the `Injected` stat is 0 for a spiky configuration (most frames have no spin), so the summary also prints its mean: 0.25 ms for both `X025` and `S4E16` if the injection worked |

### G2. `Tools\tt_gate.py`

| Part | What, why |
|---|---|
| `Z = 3.0`, `FLOOR_MS = 0.10`, `MAD_TO_SIGMA = 1.4826`, `N1_RATIO = 1.05`, `N2_SIGMAS = 2.0`, `N3_ALPHA = 0.05` | The rule parameters of `01` §6.2 and `02` §7, **fixed in code before any gate data exists** |
| `robust_limit(values)` | median + max(floor, Z × 1.4826 × MAD). The median and the MAD ignore one bad run; 1.4826 makes MAD estimate σ for normal noise |
| `rule_tt(baseline, run, stats)` | TestTrust's gate: flagged if any of the run's listed statistics of `GameThreadTime` is above the baseline's robust limit for that statistic. `stats` is `V1_STATS` = median **or** p95 (the default, gate v1) or `V2_STATS` = the median only (gate v2). Returns the values and limits, so a verdict can be explained |
| *Mega-polish:* `K_V2 = 3`, `V1_STATS`, `V2_STATS` | Gate v2's two parameters (`02` §7, fixed before any v2 data): three runs per decision, and the median only. Named constants, so the two gates differ in exactly these places in the code |
| *Mega-polish:* `combine(members)` | A v2 candidate, **in the shape of a run**: `stats.GameThreadTime.median` = the median of the three runs' medians (what TT v2 reads), `…mean` and `FrameTime.mean` = the mean of the three means (what N2 and N1 read), and `members` = the three runs (N3 pools their frames). Because it looks like a run, `rule_tt`, `rule_n1`, `rule_n2`, `rule_n3` and the tally judge it without a second code path. *Rejected:* separate v2 rule functions (four copies of the same comparisons) |
| *Mega-polish:* `candidates_v2(runs, k)` | One batch's v2 decisions: per configuration, the runs of rounds 1–3, 4–6, and so on (`(round − 1) // k`). The grouping uses only the round number, which exists before the run does. `runs` holds valid runs only, so a group that lost a run has fewer than k members and is dropped; it is never refilled from another round, which would let the data choose its own groups |
| `rule_n1`, `rule_n2` | The naive comparisons: "+5% average `FrameTime` vs one reference run" and "mean + 2 sd of the baseline runs' means" |
| `mann_whitney_greater(sample, reference)` | One-sided Mann–Whitney U with average ranks for ties, the tie-corrected variance and a continuity correction; p from the normal tail (`erfc`). Written out because no statistics package is assumed; checked by the self-test on shifted and identical samples |
| `rule_n3`, `frames(run, cache)` | The frame-level test (H5): every frame of the run against every frame of one reference run; flagged only if p < 0.05 **and** the run's median frame is higher than the reference's. `frames` reads a run's `GameThreadTime` column once (cached by run name); for a v2 candidate it returns its members' frames pooled (3,600 frames against the reference's 1,200) |
| `evaluate(stored, batches, use_frames, k)` and `judge()` | `k = 1` judges every run (v1); `k = 3` judges the batch's v2 candidates. **(a) interleaved:** the batch's `X0` runs that are not the candidate's own are the baseline (v1: 7 for an `X0` candidate, 8 for an injected one; v2: 9 and 12; `02` §7); N1 and N3 use `reference_x0`. **(b) stored:** the earlier baseline batch, `X0` only; its last run is the N1/N3 reference. `judge()` runs every rule on one candidate, so **every rule judges the same candidates** and their rates share denominators. **Code review:** N1 and N3 used to skip the runs before a batch's first `X0` while TT and N2 judged them. Counts are kept as [flagged, judged] |
| *Mega-polish:* `reference_x0(runs, members)` | The last `X0` run before the candidate's **last** run that is not one of the candidate's own runs; if there is none, the next one after it. For one run this is exactly the v1 rule (checked: the v1 tables on the S5 data are identical before and after the change). For a v2 `X0` decision of rounds 1–3 there is no earlier `X0` run that isn't its own, so it takes round 4's |
| *Mega-polish:* the `TT-median` row (k = 1 only) | The v1 rule without its p95 half, tallied on the same runs. It is **not a gate and not a criterion**: it separates the two v2 changes. `TT` → `TT-median` shows what dropping the p95 does; `TT-median` (k = 1) → `TT` (k = 3) shows what three runs do. On the S5 data it reproduces the exploratory re-count of `09` S5 exactly (2/32 false positives, 12/32 at 0.25 ms under (a)) |
| `baseline_runs(path)` | A baseline manifest's valid `X0` runs. **Code review:** refuses a manifest with injected runs (they would raise the baseline) or with fewer than `MIN_BASELINE` (3) runs |
| `criteria(table, unit)`, `has_standard_configs(table)` | SC5 (false positives ≤ 5% **of ≥ 30 judged unchanged runs**), SC6 (detection 100% / 95% / 80% at 1.0 / 0.5 / 0.25 ms) and SC7 (TT no worse than any naive rule on every rate), **for both conditions**. **Code review:** SC5 used to pass on any number of runs (0 of 8 printed PASS). *Mega-polish:* the same thresholds serve v2 (`01` §6.5); `unit` only changes the word in the text ("runs" or "decisions"). The criteria are printed only when the table holds all four standard configurations, so the exploratory spiky batch gets a rate table and no pass/fail rows |
| `decide` | The everyday use: a candidate against a baseline manifest; exit code 3 means "regression". `--run` takes one run name (v1: median or p95) or three (v2: the median of their medians); any other count, a repeated name or a missing run is a clear error. **Code review:** the candidate's runs are left out of the baseline by name (so runs from the baseline's own batch never judge against themselves); *mega-polish:* if fewer than `MIN_BASELINE` baseline runs are left, it refuses |
| *Phase 6:* `load_runs`, `write_report`, `cmd_evaluate`, `GT`/`FT` | A manifest's valid, non-priming runs; the report `Benchmarks\Summaries\<label>_gate_evaluation.md` (both conditions, all rules, the criteria rows, the parameters); the `evaluate` command; the two column names. Under (a) a candidate is judged only if its batch has at least `MIN_BASELINE` other `X0` runs. *Mega-polish:* the report's columns are the configurations the batches contain (the four standard ones first), and its first line says whether runs or three-run decisions were counted |
| `counts()`, `INJECTED`, `CONDITIONS` | **Simplify pass:** one lookup for [flagged, judged], and the configuration and condition lists once, instead of repeated literals |
| `selftest` | The robust limit on two hand-worked samples (floor-bound and spread-bound), Mann–Whitney on identical, shifted and reversed samples, `rule_tt` and `rule_n1` on synthetic runs (a 0.25 ms shift is caught by TT and missed by N1), `rule_n2` through the evaluation tally, the reference fallback before a batch's first `X0` (every rule judges every run), and SC5 failing on fewer than 30 runs. *Phase 6:* N3 is not run by the self-test (it needs capture files); `mann_whitney_greater` is. *Mega-polish, v2:* a synthetic batch of 6 rounds with one 5.9 ms outlier run: the groups are rounds 1–3 and 4–6 per configuration; the median of three ignores the outlier while the mean of the three means doesn't; a lost run drops its whole group; the reference is never one of the candidate's own runs; the single-run rule flags the outlier run and the v2 decision that contains it doesn't; and `TT-median` ignores a run whose p95 alone is over the limit |

---

## Part H · Step S7: tests written from survivors, applied as a patch

### H1. `Tools\mutation\patches\updatebudget_boundary_tests.patch`

A unified diff against UE5-UpdateBudget's `UpdateBudgetSchedulerTests.cpp` at `b890bc6`, adding three tests before the file's `#endif`. It is applied **only to this project's snapshot**; UE5-UpdateBudget's repository is never edited (owner rule). Its maintainer can apply the same file with `git apply --ignore-whitespace` (see "How it was made").

| Test | The survivor it targets | Why the expected values are exact |
|---|---|---|
| `UpdateBudget.Scheduler.DeadlineAtNextFrameIsOptional` | line 47, `Deadline < NextFrameTime` → `<=` | One client with deadline 1.0, `NextFrameTime` 1.0, budget 0: a deadline exactly at the next frame can still wait, so it is not mandatory and doesn't run (`MandatoryRuns` 0, `Runs` 0, `Deferred` 1). The header defines mandatory as "deadline before the next frame", so this pins the documented meaning |
| `UpdateBudget.Scheduler.ExactFitStillRuns` | line 56, `SpentMs + Predicted > BudgetMs` → `>=` | Predicted and measured cost 0.25 ms, budget 0.5 ms, four optional clients: 0.25 and 0.5 are exact binary fractions, so the second update fills the budget **exactly** (0.25 + 0.25 = 0.5 with no rounding) and must still run; the third must not (`Runs` 2) |
| `UpdateBudget.Scheduler.ExactlyOnBudgetIsNotOverBudget` | line 70, `bOverBudget = SpentMs > BudgetMs` → `>=` (and line 56 again) | One update costing exactly the 0.5 ms budget runs and leaves `bOverBudget` false |

**How it was made:** the pinned test file was copied out of the S6 snapshot (CRLF line endings, as `git archive` wrote it), the tests were inserted before `#endif // WITH_DEV_AUTOMATION_TESTS`, and `git diff --no-index` produced the patch. **Found in the code review:** the patch came out with LF line endings, because `git diff` ran inside this repository and its `* text=auto` attribute normalised the text; so the runner applies it with `--ignore-whitespace`, which lets the LF context match the CRLF file; git then writes the added lines with CRLF as well (checked: all 265 lines of the patched file end in CRLF). To apply it in UE5-UpdateBudget: `git apply --ignore-whitespace <patch>`. `.gitattributes` gains `*.patch -text`, so the committed bytes never change in any checkout and the SHA-256 that the campaign manifest records (`38b3f333…`) keeps matching the file.

**Skipped review finding:** `ExactFitStillRuns` checks the counts, not which two clients ran. Asserting the order too would change the patch, and with it the measured campaign; the order is already pinned by UE5-UpdateBudget's own `DeadlineOrder` and `BudgetCutOff` tests, which record the run order, and every comparator mutant on line 42 except the reviewed-equivalent tie-break was killed in both campaigns.

### H2. `Tools\tt_mutate.py`: `apply_patches()`, and `Tools\mutation\updatebudget_after.json`

| Part | What, why |
|---|---|
| `"patches": ["patches/updatebudget_boundary_tests.patch"]` in the config | The "after" campaign is the "before" campaign plus this key; the commit, files, filter and operators are identical, so the 39 mutants and their ids are identical and the review file (`updatebudget_review.json`, keyed by id) applies to both |
| `apply_patch(path, root)` (one patch) and `apply_patches(config, root)` (the config's list) | Runs `git apply -p1 --ignore-whitespace --whitespace=nowarn <patch>` in the campaign folder, **with `GIT_CEILING_DIRECTORIES` set to the folder's parent**. **Found while building it:** the campaign folder lies inside this repository's ignored tree, and there a plain `git apply` resolves paths against this repository and silently changes nothing (tested: exit 0, file unchanged). The ceiling stops git's repository search at the snapshot, so it patches like a plain `patch` tool. **Code review:** an inherited `GIT_DIR` or `GIT_WORK_TREE` would override the search, so they are removed from the child's environment; a failed apply now raises with git's own message (which hunk failed) instead of a bare exit status |
| `git apply --numstat -z` | Lists the files the patch touches before applying it. **Code review:** the first version read the `+++ b/` lines with a regex that cut paths at a space and missed deleted files; git's own list has neither problem |
| The "every target really changed" check | Each listed file must differ after the patch (or appear, or disappear), or planning stops. A silent no-op patch would otherwise produce an "after" score identical to "before" and look like a result |
| `target.patches` in the manifest | Each patch's file name, SHA-256 and target files, so the "after" campaign records exactly which tests it measured |
| Order: snapshot → patch → pristine copies | Mutants are planned on the patched tree. The patch here touches only the test file, which is never mutated, but the order keeps any future patch to a mutated file consistent |
| `patch_selftest()` (in `selftest`) | **Code review:** the ceiling trick had been tested only by hand. The self-test applies an LF patch with a space in its path to a CRLF file inside `Tools\_work\`, checks that the file changed and this repository's `git status` didn't, and that applying it twice raises |
| `main()` removes `GIT_DIR` and `GIT_WORK_TREE` | **Altitude review:** an inherited value would redirect every git call of the runner (the snapshot's `git archive` too), not only the patch, so it is cleared once for the whole process instead of in `apply_patch` |
| After the reviews | The final code re-applied the patch to a copy of the S6 snapshot's test file: same SHA-256, same target, and a byte-identical result to the file the S7 campaign measured |

---

## Part N · The Showcase director (game module, media only, 2026-12-21)

### N1. `TTShowcaseDirector.h` / `.cpp`: the gate's workload agents, dressed, with a scheduled injected cost

The Showcase map (Part S) is a dressed scene for screenshots and videos: a timber test shed on an autumn morning. This actor spawns **the gate's own workload class** (`ATTWorkloadAgent` with its `UTTWorkloadBrainComponent`, unchanged: patrol circle, view-cone check against the player's camera, Patrol ↔ Alert, the calibrated compute step, Part F) and gives each agent a rubber-duck prop. It can also inject the **probe's own busy-wait** (`FTTInjectionSchedule::Spin`, Part E) on the game thread in timed steps, so the real-time recording shows what the gate's injected runs do. Nothing in the bench path places or references it: the bench world is `/Engine/Maps/Templates/Template_Default`, and `UTTWorkloadSubsystem` / `UTTProbeSubsystem` exist only with `-TTAgents` / `-TTProbe`, which no Showcase run passes.

**The header**

| Line(s) | What, why, and what breaks if it changes |
|---|---|
| `#include "GameFramework/Actor.h"`, `#include "TTShowcaseDirector.generated.h"` | The base class, and the file UHT writes for this class's reflection. The generated include must be the last include, or UHT stops with an error |
| `class ATTWorkloadAgent; class UStaticMesh;` | Forward declarations: the header only holds pointers to these, so it does not need their headers. That keeps every file that includes this header from recompiling when the agent's header changes |
| `UCLASS() class ATTShowcaseDirector : public AActor` | **A placed actor, not a subsystem.** The centres, the prop and the steps belong to one dressed map and are saved with it (the scene script writes them). A world subsystem would exist in every world, the bench world included, and would need its own "not here" rule. No `Blueprintable`: nothing derives from it. No module API macro: nothing outside the game module uses the class |
| `GENERATED_BODY()` | The code UHT generates (constructors for reflection, `StaticClass`, …) goes here |
| `virtual void Tick(float DeltaSeconds) override;` (public), `virtual void BeginPlay() override;` (protected) | The two engine hooks used, with the same access the engine gives them. `override` makes the compiler check the signature |
| `void ReadCommandLine(); void SpawnAgents(); int32 StepAt(double) const; void ShowStatusLine() const;` | Private helpers, one job each. `StepAt` and `ShowStatusLine` are `const`: they only read |
| `UPROPERTY(EditAnywhere, Category = "Showcase") TObjectPtr<UStaticMesh> AgentMesh;` | The prop. A **hard** reference on purpose: cooking the live map cooks the duck with it. `EditAnywhere` so the scene script (`set_editor_property`) and the Details panel can set it per placed instance. Not `BlueprintReadWrite`: no Blueprint reads it |
| `FTransform AgentMeshTransform;` | Where the prop sits under the agent's root. The script computes it from the mesh's bounds: centred over the root, its lowest point on the floor, scale 1.6, and yaw −90° so the duck's beak (its +Y in the scan) points along the agent's +X, the walking direction |
| `TArray<FVector> Centers;`, `TArray<float> Phases;` | One patrol-circle centre and start angle (radians) per agent, computed by the scene script so that no two ducks can ever meet (Part S, S5). `float` because `InitPatrol` takes a `float` phase |
| `TArray<float> InjectSteps;`, `float StepSeconds = 12.f` (`ClampMin 1`), `float FirstStepSeconds = 0.f` (`ClampMin 0`) | The step plan: milliseconds per frame for each step, how long each step lasts in world seconds, and when the first one starts. **Empty by default**, so the stills and camera moves render the workload with nothing injected. `ClampMin` makes the editor refuse a step shorter than a second |
| `UPROPERTY(Transient) TArray<TObjectPtr<ATTWorkloadAgent>> Agents;` | The spawned agents. `UPROPERTY` so the garbage collector sees the references (a raw `TArray<ATTWorkloadAgent*>` would not keep them visible to it); `Transient` so they are never saved into the map |
| `int32 MaxAgents = -1; bool bHud = false; int32 Step = INDEX_NONE; double LastSpentMs = 0.0;` | Run state from the command line and the tick. Plain members, no `UPROPERTY`: none is an object reference and nothing edits or saves them. `INDEX_NONE` (−1) means "no step yet", so the first tick always logs |

**The source**

| Line(s) | What, why, and what breaks if it changes |
|---|---|
| `#include "TTProbeWindow.h"` | `FTTInjectionSchedule::Spin`, exported from the `TestTrustProbe` plugin (`UE_API`). The game module already depends on the plugin privately (`TestTrust.Build.cs`); no build file changed |
| `#include UE_INLINE_GENERATED_CPP_BY_NAME(TTShowcaseDirector)` | Includes UHT's generated `.gen.cpp` into this file (the UE 5 pattern the project's other classes use), so it compiles in the same unit |
| `DEFINE_LOG_CATEGORY_STATIC(LogTTShowcase, Log, All);` | A log category private to this file (06 §15). The capture script reads its "Showcase: inject …" lines from the packaged game's log |
| Constructor: `PrimaryActorTick.bCanEverTick = true; PrimaryActorTick.TickGroup = TG_PostPhysics;` | The director ticks for three things: the step clock, the upright props and the injected cost. **`TG_PostPhysics`, after the brains** (`TG_PrePhysics`, Part F): the upright fix must come after the brain has set the rotation in the same frame, or the frame would be drawn tilted. The injected cost lands in the same frame either way |
| `RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));` | Gives the placed actor a transform; it has no visual of its own |
| `BeginPlay`: `ReadCommandLine(); SpawnAgents();`, then one `UE_LOG(... Display, "Showcase: %d agents; injected steps [%s] ms, %.1f s each from %.1f s.")` | The setup line in every log, so a render or capture log says what it ran with. `Display` verbosity so a packaged Development build writes it |
| `ReadCommandLine`: `FParse::Value(CommandLine, TEXT("TTShowcaseSteps="), StepsText, false)` | **`false` = do not stop at a comma:** with `bShouldStopOnSeparator = false` the value ends only at white space (`Parse.cpp:299`), so `0,1,0,0.5` arrives as one string. With the default (`true`) only `0` would be read |
| `StepsText.ParseIntoArray(Parts, TEXT(","))` and `FMath::Clamp(FCString::Atof(*Part), 0.f, 100.f)` | One step per entry, clamped to the probe's own 0–100 ms range (`TTProbeSubsystem.cpp`), so a typo can't freeze the game in a minutes-long busy-wait |
| `FParse::Value(…"TTShowcaseStepSeconds="…)`, `"TTShowcaseFirstStep="`, `"TTShowcaseAgents="`; `FParse::Param(…"TTShowcaseHud")` | Optional overrides. `FParse::Value` leaves the variable unchanged when the switch is absent, so the map's saved values are the defaults. `FParse::Param` is for a switch without a value |
| `StepSeconds = FMath::Max(StepSeconds, 1.f); FirstStepSeconds = FMath::Max(FirstStepSeconds, 0.f);` | The `ClampMin` metadata only guards the editor, not the command line. A zero step length would divide by zero in `StepAt` |
| `SpawnAgents`: `Count = MaxAgents < 0 ? Centers.Num() : FMath::Min(MaxAgents, Centers.Num())` | All agents by default; `-TTShowcaseAgents=0` gives an empty floor |
| `World->SpawnActorDeferred<ATTWorkloadAgent>(…, ESpawnActorCollisionHandlingMethod::AlwaysSpawn)` | **The workload subsystem's own pattern** (`TTWorkloadSubsystem.cpp`, 06 §18): deferred, so the patrol is set **before** `BeginPlay`. `AlwaysSpawn`: the agents have no collision to resolve, and an adjusted spawn would move a circle |
| `Brain->InitPatrol(Centers[Index], Phases.IsValidIndex(Index) ? Phases[Index] : 0.f); Agent->FinishSpawning(FTransform(Brain->GetPatrolPosition(0.0)));` | The circle and start angle, then the agent is finished **at the point where its patrol starts**, so the first frame does not show it jumping from the centre. `IsValidIndex` lets a short `Phases` array fall back to 0 |
| `Cast<UStaticMeshComponent>(Agent->GetRootComponent())`; `Root->SetStaticMesh(nullptr); Root->SetRelativeScale3D(FVector::OneVector);` | The agent's own visual is its root cube at scale 0.5. The cube is emptied (the component stays: it is the root the brain moves) and the scale reset, so the prop's transform is relative to an unscaled parent. `Cast` returns null rather than crashing if the class ever changes its root |
| `NewObject<UStaticMeshComponent>(Agent, TEXT("ShowcaseProp"))`, `SetStaticMesh`, `SetCollisionEnabled(NoCollision)`, `SetupAttachment(Root)`, `SetRelativeTransform(AgentMeshTransform)`, `RegisterComponent()` | A runtime component owned by the agent (the agent as outer keeps it alive with the agent). **Attached to the root, so it follows every move and turn the brain makes** without any per-frame code. No collision: nothing should collide. `RegisterComponent` creates its render state; without it nothing is drawn |
| `StepAt`: `INDEX_NONE` before `FirstStepSeconds` or with no steps; else `FloorToInt32((t − First) / StepSeconds) % Num` | Which step holds now, looping over the list |
| `Tick`: `if (NewStep != Step) { Step = NewStep; UE_LOG(…"Showcase: inject %.2f ms (step %d) at %.2f s"…) }` | One log line per change, with the step's size, its index and the world time. **The capture script places the video's labels at these times** (it reads them with a regular expression and turns their log time stamps into capture times) |
| The upright loop: `if (Rotation.Pitch != 0.0 \|\| Rotation.Roll != 0.0) Agent->SetActorRotation(FRotator(0.0, Rotation.Yaw, 0.0));` | An Alert agent faces the camera **including pitch** (Part F), which would tip a duck into the floor. The yaw is kept, so the turn towards the camera still shows. Presentation only: the brain sets the full rotation again next frame and never reads it back, so its decisions and its cost are unchanged. The test skips agents already upright (`SetActorRotation` would still move components) |
| `LastSpentMs = Ms > 0.0 ? FTTInjectionSchedule::Spin(Ms) : 0.0;` | **The gate's injected regression, the same call.** `Spin` busy-waits until `Ms` milliseconds have passed and returns what it really took. On the game thread, after the brains, every frame of the step |
| `#include "ProfilingDebugging/CsvProfiler.h"`; `CSV_CUSTOM_STAT_GLOBAL(TTShowcaseInjectedMs, static_cast<float>(Ms), ECsvCustomStatOp::Set);` | **Added after the first capture probe.** One CSV profiler column, `TTShowcaseInjectedMs`, holding this frame's injected milliseconds (`CsvProfiler.h:161`; `Set` = the frame's value is the last one written). The probe (`capture_gameplay.py --probe`) sorts frames by step with it. The first probe guessed each frame's step by summing frame times against the step plan; the CSV starts with the map's loading frames, so the guess was seconds off (its game-thread medians did not rise with the injected cost). In a build without the CSV profiler the macro is empty (`CsvProfiler.h:186`). The bench's probe plugin has its own CSV category; this column is global because the director is not part of that plugin |
| `if (bHud) ShowStatusLine();` | The status line only when asked: stills and camera moves are clean |
| `ShowStatusLine`: sums `GetStateChanges()` over the agents, then `GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()), 0.f, FColor::White, Line)` | One line: agents, Patrol/Alert changes so far, the injected cost and what the spin really took. **Keyed by the actor's unique id**, so the line is replaced each frame, not stacked; `0.f` seconds = shown for this frame only. Movie Render Queue does not draw on-screen messages, so the line exists only in the real-time capture |

**Weaknesses.**
- **The spin is one block per frame.** The gate's injected runs call the same function once per frame on the game thread after the workload's tick too (from `UTTProbeSubsystem::Tick`, `TTProbeSubsystem.cpp:110`; the director calls it from `TG_PostPhysics`, a slightly different point of the same frame). A real regression would be spread over many functions.
- **The upright fix writes each Alert agent's rotation a second time per frame.** A few hundred nanoseconds for 28 agents; in the bench it does not exist, because the bench never spawns this actor.
- **No automated test covers the director.** The 16 automation tests are the probe's, the workload's and the sample's. Its evidence is the packaged capture's log and frames (09, media section). It is media-only code that no bench or gate run loads, but a regression in it would be found by eye, not by a test.
- The status line's numbers are this run's own and illustrative; every video says so.

---

## Part S · The Showcase media pipeline (`Tools\fetch_assets.py`, `Tools\annotate.py`, `Tools\fiverr_kit.py`, `Tools\showcase\*`; Stage B, 2026-12-21)

**Media only.** Nothing here produces or changes a result. The probe plugin, the workload, the bench map (`/Engine/Maps/Templates/Template_Default`), the bench configs and the bench package (`Build\`) are untouched, and every number in the media is copied from a bench result in 09. The pipeline exists so the screenshots and videos can be rebuilt from git: the art is downloaded and checked against pinned hashes, and the map, materials, cameras and presets are written by scripts. The generated content (`TestTrust\Content\Showcase\`), the art (`TestTrust\ArtSource\`) and the Showcase package (`Build_Showcase\`) are git-ignored. The pipeline was copied from UE5-SpawnPacer's and adapted; nothing in it refers to another project's folder.

`fetch_assets.py` → `ue_import_assets.py` → `ue_build_scene.py` → `ue_build_sequences.py` → `run_mrq.py` / `render_shots.py` → `package_showcase.bat` → `capture_gameplay.py` (`--probe`, then a take) → `make_videos.py` (`cards`, `retime`, `gameplay`, `cinematic`) → `make_stills.py` (`raw`, `debug`, `compare`, `cover`, `annotated`) → `fiverr_kit.py`

**Decisions recorded here** (the "why" of the scene):
- **Theme: "The Test Shed".** A timber-and-concrete workshop on an autumn morning: low sun through the south windows, workbenches with test gear, shelves of cans and boxes, a painted test floor in the middle. TestTrust is about whether tests and a performance gate can be trusted, so the picture is a test bench. A different place and light from UE5-UpdateBudget's blue-hour lake and UE5-SpawnPacer's sunset cove.
- **The gate's own workload, dressed.** The agents on the floor are `ATTWorkloadAgent`s with their `UTTWorkloadBrainComponent`, unchanged (Part F): they patrol, check the camera against their view cone and switch Patrol ↔ Alert every frame. The director (Part N) only swaps their cube for a rubber duck. 28 of them, not the bench's 1,000: that is what the floor holds without two ducks ever touching (S5).
- **What the real-time run shows is the gate's own regression.** The director injects the probe's busy-wait (`FTTInjectionSchedule::Spin`, the call the gate's injected runs make) in steps of 0, 1.0, 0, 0.5, 0, 0.25 ms. The bench numbers in the captions are the gate's detection rates for exactly those sizes (09 S5).
- **The bench path is not touched.** Lumen and mesh distance fields are turned on only for the Showcase (its post-process volume; `-ini:` per process; `-AdditionalCookerOptions` for its cook). The editor plugins the scripts need are switched on per process and are not in the `.uproject`. The bench package script now names its map (S7), so a future bench package can't pick up the Showcase art.

### S1. `Tools\fetch_assets.py`, `Tools\assets_manifest.json`, `Tools\assets_lock.json`, `CREDITS.md`

`fetch_assets.py` is the portfolio's shared tool, copied unchanged from UE5-UpdateBudget.

| Part | Why |
|---|---|
| `assets_manifest.json`: 60 entries: 1 HDRI (`autumn_meadow`), 51 glTF models at 2k, 6 texture sets at 2k, 2 audio files by URL | Written by hand; one entry per asset the scene uses |
| Only CC0 sources: Poly Haven by source; a `url` entry must state `CC0 1.0` or `Public Domain` | Each `url` entry's page was read before adding it: both audio files are CC0 on their OpenGameArt pages (Thimras's "Park ambiences" and The Cynic Project's "Calm Piano 1 (Vaporware)") |
| `assets_lock.json`: size and SHA-256 of every file, pinned on first download | A later fetch that gets different bytes stops with an error instead of silently changing the art |
| `CREDITS.md`, generated from the manifest | One row per asset with author, licence and link. CC0 needs no attribution; it is given anyway. Its shared sentence about Epic's mannequins says "where characters appear": none appear in TestTrust's scene |

### S2. `ue_python.bat`

Runs one editor Python file as a commandlet: `UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script="<file>" -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,SequencerScripting,MovieRenderPipeline -unattended -nosplash -nullrhi -nosound`. The commandlet parses `-Script=` itself (`PythonScriptCommandlet.cpp:15-38`); `-EnablePlugins=` turns plugins on for this process only (`PluginManager.cpp:1546`). **The `.uproject` is unchanged:** an enabled Movie Render Queue plugin makes every cook try to cook its editor-only widgets (found in UE5-UpdateBudget). **`unreal.log` output goes to `TestTrust\Saved\Logs\TestTrust.log`, not to the queue's job log:** a 10-second job with no script output in its log is normal, and the project log is where a Python error shows (07, Showcase table).

### S3. `ue_import_assets.py`

| Part | Why |
|---|---|
| `scan_paths_synchronous(["/Game", "/Interchange"], True)` first | A commandlet does not scan the asset registry up front; without it the engine's pipeline assets are "not found" |
| A copy of Epic's default glTF pipeline, `PL_ShowcaseGLTFCombined`: parts combined into one static mesh, `build_nanite = True`, no collision, `force_all_mesh_as_type = IFMT_STATIC_MESH` (`InterchangeGenericAssetsPipelineSharedSettings.h:71`) | One mesh per prop, because one mesh component shows one mesh. Forcing static meshes matters for the vice, the tool chest, the power box and the desk lamp, which are rigged: without it they import as skeletal meshes. A copy, so the engine's asset is never changed |
| `ImportAssetParameters.override_pipelines = [the copy, DefaultGLTFPipeline]`, `import_asset` | The documented way to run a custom pipeline stack from script |
| `TEXTURE_SETS` (concrete floor, concrete wall, brown planks, corrugated iron, fine-grained wood, dry mud): imported as plain textures | A Poly Haven texture set's glTF is only a preview sphere; the scene script builds its own materials from the colour, normal and roughness maps |
| Normal maps → `TC_NORMALMAP`; linear data maps → `srgb = False` | Interchange can't tell from a file name that a JPG holds normals or roughness; wrong settings shade the surface wrongly |
| `Saved/showcase_import_report.json` | Every mesh's bounds and material slots: the scene script places every prop from its bounds |

### S4. `ue_build_scene.py`: the map `/Game/Showcase/Maps/Showcase`

Deletes and rebuilds every material and the whole map on each run, so the scene is defined by this file. Units are centimetres; the hall's inside is X −1400..1400, Y −900..900, floor at Z 0, roof at Z 520.

| Part | Why |
|---|---|
| `texture_set(asset_id)`: the colour map is `_diff_2k` or `_col_2k`; roughness is `_rough_2k` (R) or the packed `_arm_2k` (G channel) | Poly Haven names maps differently per set; `fine_grained_wood` has `_col_` and no `_rough_` map. **Found by a failed build:** the first version assumed `_diff_` and stopped with an asset-not-found error (07) |
| `make_surface`: world-space UVs at a tile size per surface, an optional tint and roughness range, an optional paint band | Walls and floors are big boxes; world UVs keep the texture at one scale on every box |
| `make_sky`: unlit, two-sided, `is_sky`, the HDRI cube rotated by `SKY_YAW` | The sky the windows show; one rotation turns it so the HDRI's sun stands where the directional light is |
| `long_wall`, `end_walls`, `roof`: a concrete plinth to the sills, planks above, five windows per long wall (`WINDOWS_X`), beams every 280 cm (`BAY`), skylights over bays 3 and 6, an east door | A hall that is lit from the side and above: the light shafts in the volumetric fog are what reads as "morning" |
| `agent_layout()`: patrol centres on a jittered 9 × 4 grid (`GRID`, `AREA`, `JITTER`, seed 7), one start angle per agent | **No two ducks can ever meet.** All agents turn at the same angular speed on circles of the same radius R (the brain's own `PatrolRadius`, 300 cm). Two agents with a phase difference d are offset by the centres' vector D plus a vector of fixed length L = 2R·sin(d/2) that turns round, so their distance never drops below \| \|D\| − L \|. A start angle is accepted only if that bound is at least `MIN_GAP` (85 cm) against every agent placed so far. The build logs how many fit: 28 with seed 7 |
| `duck_transform()`: centred over the root by the mesh's bounds, its lowest point on the floor, scale 1.6, yaw −90° | The scan's beak points along its +Y; −90° turns it to +X, the walking direction (`DUCK_YAW`). **Found on a preview:** at yaw 0 the ducks walked sideways |
| `PROPS`: benches, shelves, tools, test gear, a dartboard, a clock; each item `(asset, centre, base height, yaw[, scale, pitch, roll])`, placed by `place_centred` | A scan's pivot is arbitrary, so every prop is placed by its bounds. Shelf items stand on board heights read off a preview render (steel shelves 13/63/114/165 cm, bookshelf 36/64/93/125/165 cm). **Fixed by looking:** the first shelves were empty, the dartboard showed its back (yaw 90 → 270) |
| `lights()`: four warm point lamps (three over the benches under hanging shades, one in the desk lamp on the test bench), eight rect lights under fluorescent fittings (`PANELS`, 300 lm each), a sky light (real-time capture of the sky dome), the sun (10 lux, 23.1° up, azimuth −118°), exponential height fog with volumetric fog (`VOL_EXTINCTION` 2.0) | The sun's direction matches the HDRI's sun. The volumetric extinction was raised from 1.2 to 2.0 so the window shafts read in a still |
| Unbound post-process volume (`POST`): Lumen GI and reflections, manual exposure, bloom, vignette | Lumen for this map only |
| Yard plane 60 × 60 m outside the hall | **Found on a preview:** a large yard plane ran to the horizon through the windows; at 60 m the HDRI's own ground shows beyond it |
| `ATTShowcaseDirector` at the hall's centre: `AgentMesh` = the duck, `AgentMeshTransform`, `Centers`, `Phases` | The director spawns the agents at play time (Part N); the map only stores where |
| `enable_nanite_on_imported_materials()` | Sets the Nanite usage flag on the imported material instances, so a Nanite mesh does not fall back. Six imported glass materials are translucent and still log a "not supported on Nanite" warning once at load; those parts are not drawn by Nanite (07, Showcase table) |

### S5. `ue_build_sequences.py` and `shots.json`

| Part | Why |
|---|---|
| `shots.json` → `stills` (two groups: `Full`, 12 fixed cameras, and `Retake`, 5 cameras rendered after it), `shots` (7 camera moves, S1–S7), `live` (the packaged run's camera path) | All cameras in one data file: changing a shot is an edit and a re-run, not editor work. **`Retake`** exists because the `Full` job was stopped by the queue's watchdog after 8 stills and still 03 had a duck in front of the lens (07, 09): it holds still 03 with its camera moved outside every patrol circle and stills 09–12 with `Full`'s cameras unchanged. Its `note` field says so; `make_stills.py raw` reads the groups in order, so `Retake`'s files replace `Full`'s |
| `build_stills`: one `SEQ_Stills_Full`, 2 frames per camera, one camera cut each | Movie Render Queue warms up before every camera cut, so each still gets a settled Lumen and TSR history. The **first** frame of each cut is kept: the second is outside the camera's keyed range and has the camera back at its default place (07) |
| `build_shot`: one `SEQ_<shot>` per move, keys of location + look-at point, rotation computed per key, yaw unwrapped, auto tangents | Two keys give a smooth ease-in/ease-out move; unwrapping stops a 350° → 10° pair from spinning the long way |
| S3 `duck_track`: the camera at y −830, z 70, tracking along the floor's edge | **Changed after a preview:** the first path ran through the ducks' circles, and a duck passing a metre from the lens filled the frame with blur |
| `make_config`: `CFG_Preview` (1920×1080, 1 sample), `CFG_ShotPreview` (1920×1080, 4), `CFG_FinalFast` (3840×2160, 2 temporal samples), `CFG_Final` (4), `CFG_Final8` (8), `CFG_Still` (3840×2160, 16), `CFG_StillPreview` (1920×1080, 16); PNG; cinematic game overrides; warm-up frames rendered | **The 4K shot presets warm up for 24 frames, the previews for 64, the stills for 96.** `render_warm_up_frames = True` renders every warm-up frame at full size: at 4K, 64 of them cost about 160 s per shot (measured on S5), a fifth of the film's 75-minute render budget. **All seven shots use `CFG_FinalFast` (2 samples):** a 4K frame took 6.9 s with 4 samples and 2.92 s with 2 (09, media section), so 4 samples for 1,335 frames would need about 2.6 hours. S5 and S1 at 2 samples were checked at a 100 % crop and are clean. **S3 is the exception and is kept anyway:** in its middle, ducks pass 1–2 m from the lens, and at 200 % the nearest duck's beak shows as two copies (the doubled motion-blur edge of 2 samples). 8 samples would add about half an hour, which the budget does not have; at normal size it reads as motion blur. Disclosed in 09 |
| `build_live_map`: duplicates the map to `Showcase_Live`, removes the copied cameras, makes the live camera and `SEQ_Live` (120 s along y −780, z 300, x 1250 → −1250 → 1250, looking at the floor's centre) and a `LevelSequenceActor` with auto-play and loop −1 | The packaged run needs a moving camera without Movie Render Queue. A separate map, so an auto-playing sequence never fights Movie Render Queue's sequence for the camera. **The path turns back at each end** (x 1250 at 0 and 120 s, −1250 at 60 s), so the camera slows down there; the recording's repeat check (S9) measures whether any frame stands still |

### S6. `run_mrq.py`, `render_shots.py`

| Part | Why |
|---|---|
| `run_mrq.py`: `UnrealEditor-Cmd.exe <uproject> <map> -game -LevelSequence=… -MoviePipelineConfig=…` (`MovieRenderPipelineCommandLine.cpp:148,153`), the distance-field `-ini`, the plugins per process, the director's switches (`--agents`, `--steps`) | Old frames of the sequence are deleted first, so a failed render can't be mistaken for a finished one; the script fails (exit 3) if no frame was written |
| `render_shots.py stills` / `shots`, `--config`, `--only` | One Movie Render Queue run per group or shot, one queue job for all of them: a failure stops at that run and keeps the earlier frames |

### S7. `package_showcase.bat`, `Tools\package.bat`

| Part | Why |
|---|---|
| `package_showcase.bat`: BuildCookRun with only the live map (`-map`, `-MapsToCook`), its own staging and archive folders under `Build_Showcase\`, distance fields for this cook only (`-AdditionalCookerOptions`) | Flags verified in `AutomationUtils/ProjectParams.cs` (lines in the script's header). The cook uses the default `Saved\Cooked\Windows`, which any later cook rewrites |
| `Tools\package.bat`: `-MapsToCook=/Engine/Maps/Templates/Template_Default` (one line, Stage B) | Without a named map the cooker cooks every map under `Content\`. With the git-ignored `Content\Showcase` on this machine a new bench package would also carry the Showcase art. Naming the bench map keeps the packages apart. **The existing `Build\` was not rebuilt**; its file list and hashes were checked before and after this stage (09, media section) |

### S8. `capture_gameplay.py`

| Part | Why |
|---|---|
| `game_command`: the packaged build on `Showcase_Live` in a borderless 1920×1080 window at 0,0 (`-ForceRes`, high-DPI on for this process); `-TTShowcaseSteps=0,1,0,0.5,0,0.25`, 10 s each from 6 s; `-TTShowcaseHud`; `-ExecCmds=stat unitgraph,stat raw,t.MaxFPS 60`; `-novsync`; `-FORCELOGFLUSH` | `stat unitgraph` turns on `stat unit` and its graph; `stat raw` makes the graph plot each frame's own time (`UnrealClient.cpp:455-464`). `-FORCELOGFLUSH` writes each log line at once (`OutputDeviceFile.cpp:575`), so the script sees a step when it happens |
| `--cvars` → `-dpcvars=` | **Render cost for the recording only.** Console variables at device-profile priority (`DeviceProfileManager.cpp:737-768`), which wins over the scalability groups; nothing is written to a config file. The take used `r.Shadow.Virtual.Enable=1,sg.GlobalIlluminationQuality=2,sg.ReflectionQuality=2,sg.ShadowQuality=2`: with the project's own settings the Showcase ran at about 23 fps (08) |
| `find_window`, the client-rectangle check | From a per-monitor-DPI-aware process: the script refuses to record a window that is not exactly 1920×1080 at 0,0 (exit 4) |
| `logged_steps`: a regular expression on the director's "Showcase: inject …" lines | Step size, index, world time and the log's own UTC time stamp. The video's labels are placed at these times, not at planned ones |
| Record: waits for the **second** start of step 0 (the first loop of steps is warm-up), then ffmpeg's `gfxcapture` (Windows Graphics Capture) of the window, every presented frame once with its time stamp (`-fps_mode passthrough`), NVENC constant quality 14; writes `gameplay_raw.json` with the capture start time and every step in capture seconds | The warm-up loop lets shaders, Lumen and the window settle before the take |
| `--probe`: the same run with the CSV profiler from the first frame (`-csvCaptureFrames=`) and `-ExitAfterCsvProfiling`; per injected step, the frame, game-thread, render-thread and GPU times and every frame over 25 ms | **A frame's step is the director's own CSV column `TTShowcaseInjectedMs`** (Part N), not a guess from summed frame times. The frames before one full loop of step changes are left out. Used to check the run holds 60 fps before recording (08) |

### S9. `make_videos.py`, `measure_repeats.py`

| Part | Why |
|---|---|
| `cards`: title card, the mutation card, the end card and the caption overlays, drawn with Inter (OFL, `Tools\fonts`) | The same type as the annotated stills. The end card's numbers are the bench's (09 S5–S8) |
| `mutation_card`: one square per mutant of UE5-UpdateBudget's scheduler, before and after the survivor tests, read from the two committed campaign manifests and the committed review file | Filled = caught, open red = survived, open grey = survived but reviewed as equivalent and left out of the score. The counts under each grid are counted from the same data, so the card can't disagree with the manifests. **Fixed on the first look:** the first version counted every reviewed id as equivalent; it now checks `verdict == "equivalent"` |
| `retime`: `gameplay_raw.mkv` → `gameplay_60.mkv` + `gameplay_60.json` | The raw capture holds every frame the game presented, stamped with the time it reached the desktop (165 Hz here). Sampling that on a fixed 60 Hz clock would repeat and drop frames; `retime` keeps the frames in order, one per 1/60 s. A frame that stayed up `HOLD_MS` (45 ms) or longer is held for its real length; one of `STALL_MS` (60 ms) or longer stops the script |
| `TRIM = 1.2` | The first 1.2 s of the raw capture are dropped: Windows Graphics Capture starts with a stall (291 ms in the take, which stopped the first `retime` run) |
| `step_intervals`: events sorted by time **only** (a stable sort) | **Bug found on the first take:** sorting by (time, injected ms) put the steps logged before the recording (all at 0.0) in order of size, so the video's first 8.7 s were labelled "+1.0 ms" while nothing was injected. Kept in log order now |
| `gameplay`: the step label (`STEP_LABELS`: the gate's bench rates for that size), a hairline box and tag at stat unit's "Game:" line (`STAT_BOX`, read off a captured frame), a note that the timings are illustrative; fade in and out; ambience only; H.264 High, CRF 17, 60 fps | The label must match what the game was doing, so it comes from the game's own log |
| `caption(..., left=LIVE_LEFT)` for the real-time overlays | The engine draws its graph bottom-left; these captions start right of it and their gradient fades out to the left, so the graph stays as the game drew it |
| `repeats`: repeated frames of the finished file (first and last second left out: the fades) | The smoothness rule: under 2 % repeated frames and no run of 3. The script fails if it doesn't hold |
| `cinematic`: title → S1 → S2 → S3 → mutation card → S4 → two real-time clips (+1.0 ms and +0.25 ms, from `gameplay_60.mkv`, scaled up from 1080p and captioned as such) → S5 → S6 → S7 → end card; 0.8 s cross-fades; ambience plus a quiet music bed; H.264 High, yuv420p, CRF 17, `+faststart` | `CUT` gives the seconds used of each part: 72.5 s of parts less 11 cross-fades of 0.8 s is 63.7 s, inside the brief's 60–68 s. The script prints the length before it encodes |
| `-map_metadata -1`, `-fflags +bitexact` | No encoder or source metadata in the files |
| `measure_repeats.py` (copied from UE5-UpdateBudget) | ffmpeg decodes to 480×270 greyscale with `-fps_mode passthrough`; a frame is a repeat when its mean absolute difference from the one before is under 0.1 |

### S10. `make_stills.py`, `annotations.json`, `Tools\annotate.py`

| Part | Why |
|---|---|
| `raw`: the first frame of each still's cut, named by the camera's number (`P07_outside_in` → `07_outside_in`) → `Portfolio\Screenshots\Raw\<nn>_<name>.png` (3840×2160) and `Media\Screenshots\Raw\<nn>_<name>_web.jpg` (1920 px) | Full-size files stay out of git (`Portfolio\` is git-ignored; the repository hook refuses files over 20 MB); the 1920 px copies are what the README shows |
| `debug VIDEO t name …` → stills 13 and 14 | Frames of the real-time recording (1920×1080) at 6.0 s (no injected cost) and 16.0 s (+1.0 ms): stat unit and the director's status line can't be in a Movie Render Queue frame. They are labelled as real-time frames and are not counted among the 4K stills |
| `compare VIDEO 6.0 16.0` → `Annotated\09_before_after` | Each side: the whole frame at a third of its size and, under it, the first five lines of stat unit (`STAT_CROP`) at twice their size. **Not the frame-time graph:** at its 33.9 ms scale a 1 ms rise of the game-thread line is a few pixels and can't be seen; the "Game:" value can. Both sides are real frames of one take; nothing is drawn over them. The kicker line is kept short ("REAL-TIME CAPTURE · ONE RUN · ILLUSTRATIVE TIMINGS"): the card is already 4:3, and the upload kit draws its author mark in the card's top-right corner, which a longer kicker ran into |
| `cover` | The 4:3 part of still 01, its lower half darkened towards the bottom edge (to 40 %), so the upload kit's title and numbers read over the floor. The raw still is not changed |
| `annotated`: `annotate.py` on `annotations.json` (six 4K stills), then `debug_annotated` | `annotate.py` (shared portfolio tool) draws minimal Inter captions on a copy. Every value in `annotations.json` is copied from 09; the script computes nothing |
| `annotate.py`: the corner mark is drawn over a soft dark halo (the mark drawn in black at 170/255 alpha on its own layer, Gaussian-blurred by 10 px at 4K, composited first) | On a bright wall (still 10, annotated 04) the grey mark alone was nearly invisible. A box behind it would cover the picture; a blurred halo only darkens the pixels right around the letters |
| `annotations.json`: titles fit on one line | A title that wraps climbs into the picture: 01's second line ran over the ducks and 08's over a shelf, so both were shortened after the first look. 01's metric labels were shortened too, so the right-aligned numbers no longer touch the body text |
| `debug_annotated`: the two real-time frames get the gameplay video's caption, starting right of the engine's graph; the author mark sits under the caption's note (y 1050) | The first placement (y 1000) would have run into the note line |
| Every image is re-saved by Pillow | No renderer or encoder metadata survives |

### S11. `fiverr_kit.json`, `Tools\fiverr_kit.py`

| Part | Why |
|---|---|
| `fiverr_kit.json` | The upload kit's four 1024×768 images: the cover (the darkened part of still 01 with the project name, one line and three bench numbers: 92.1 % → 100 % mutation score, 13.9 s median per mutant, 100 % caught at +1.0 ms), the mutation still, the before/after card, the outside-in still |
| `fiverr_kit.py images / video / doc / text / check` (shared portfolio tool) | Builds the images, encodes the cinematic to under 48 MB at 1080p, renders `Portfolio\Fiverr\Project_Explained.md` to PDF, checks the listing text's limits, and `check` verifies every limit of the kit (`KIT OK`) |

**Weaknesses of the pipeline.**
- **The real-time take lowers render cost** (S8). The packaged Showcase at the project's own settings ran at about 23 fps on this laptop, render-thread bound on classic shadow maps for twelve shadow-casting local lights. The take uses virtual shadow maps and the High (not Epic) groups for GI, reflections and shadows, per process. The cinematic's 4K frames use the project's own settings. So the gameplay video looks slightly different from the film.
- **2 temporal samples** for every 4K shot (S5) is a budget decision. Motion blur near the lens shows doubled edges at 200 % in the middle of S3 (09, media section).
- **The scripts have no automated tests.** Their evidence is their output: the logs, the json files and the frames that were looked at (09, media section).
