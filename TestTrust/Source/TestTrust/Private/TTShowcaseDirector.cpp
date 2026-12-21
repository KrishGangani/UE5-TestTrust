// P03 TestTrust (showcase) - ATTShowcaseDirector.

#include "TTShowcaseDirector.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProfilingDebugging/CsvProfiler.h"
#include "TTProbeWindow.h"
#include "TTWorkloadAgent.h"
#include "TTWorkloadBrainComponent.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(TTShowcaseDirector)

DEFINE_LOG_CATEGORY_STATIC(LogTTShowcase, Log, All);

ATTShowcaseDirector::ATTShowcaseDirector()
{
	// Ticks for the injected cost (a busy-wait when a step asks for one), the upright props and the status line. After
	// physics, so it runs after every agent's brain (TG_PrePhysics) in the same frame.
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ATTShowcaseDirector::BeginPlay()
{
	Super::BeginPlay();
	ReadCommandLine();
	SpawnAgents();

	FString Steps;
	for (const float Ms : InjectSteps)
	{
		Steps += FString::Printf(TEXT("%s%.2f"), Steps.IsEmpty() ? TEXT("") : TEXT(", "), Ms);
	}
	UE_LOG(LogTTShowcase, Display, TEXT("Showcase: %d agents; injected steps [%s] ms, %.1f s each from %.1f s."),
		Agents.Num(), *Steps, StepSeconds, FirstStepSeconds);
}

void ATTShowcaseDirector::ReadCommandLine()
{
	const TCHAR* CommandLine = FCommandLine::Get();
	FString StepsText;
	// No stop at commas: the list is one argument (Parse.cpp:299 then ends the value at white space only).
	if (FParse::Value(CommandLine, TEXT("TTShowcaseSteps="), StepsText, false))
	{
		TArray<FString> Parts;
		StepsText.ParseIntoArray(Parts, TEXT(","));
		InjectSteps.Reset();
		for (const FString& Part : Parts)
		{
			// The probe clamps its own option to 0..100 ms (TTProbeSubsystem.cpp); the same range here.
			InjectSteps.Add(FMath::Clamp(FCString::Atof(*Part), 0.f, 100.f));
		}
	}
	FParse::Value(CommandLine, TEXT("TTShowcaseStepSeconds="), StepSeconds);
	FParse::Value(CommandLine, TEXT("TTShowcaseFirstStep="), FirstStepSeconds);
	FParse::Value(CommandLine, TEXT("TTShowcaseAgents="), MaxAgents);
	bHud = FParse::Param(CommandLine, TEXT("TTShowcaseHud"));
	StepSeconds = FMath::Max(StepSeconds, 1.f);
	FirstStepSeconds = FMath::Max(FirstStepSeconds, 0.f);
}

void ATTShowcaseDirector::SpawnAgents()
{
	UWorld* World = GetWorld();
	const int32 Count = MaxAgents < 0 ? Centers.Num() : FMath::Min(MaxAgents, Centers.Num());
	Agents.Reserve(Count);
	for (int32 Index = 0; Index < Count; ++Index)
	{
		// As the workload subsystem spawns them (TTWorkloadSubsystem.cpp): deferred, so the patrol is set before BeginPlay.
		ATTWorkloadAgent* Agent = World->SpawnActorDeferred<ATTWorkloadAgent>(ATTWorkloadAgent::StaticClass(), FTransform(Centers[Index]),
			nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!Agent)
		{
			continue;
		}
		UTTWorkloadBrainComponent* Brain = Agent->GetBrain();
		Brain->InitPatrol(Centers[Index], Phases.IsValidIndex(Index) ? Phases[Index] : 0.f);
		Agent->FinishSpawning(FTransform(Brain->GetPatrolPosition(0.0)));
		Agents.Add(Agent);

		// The dressing: the agent's cube (its root) shows nothing, and the prop is a child of it, so it follows every move
		// and turn the brain makes. The root keeps its 0.5 scale; the child's transform is relative to an unscaled parent.
		UStaticMeshComponent* Root = Cast<UStaticMeshComponent>(Agent->GetRootComponent());
		if (Root && AgentMesh)
		{
			Root->SetStaticMesh(nullptr);
			Root->SetRelativeScale3D(FVector::OneVector);
			UStaticMeshComponent* Prop = NewObject<UStaticMeshComponent>(Agent, TEXT("ShowcaseProp"));
			Prop->SetStaticMesh(AgentMesh);
			Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Prop->SetupAttachment(Root);
			Prop->SetRelativeTransform(AgentMeshTransform);
			Prop->RegisterComponent();
		}
	}
}

int32 ATTShowcaseDirector::StepAt(double WorldSeconds) const
{
	if (InjectSteps.IsEmpty() || WorldSeconds < FirstStepSeconds)
	{
		return INDEX_NONE;
	}
	return FMath::FloorToInt32((WorldSeconds - FirstStepSeconds) / StepSeconds) % InjectSteps.Num();
}

void ATTShowcaseDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const double Now = GetWorld()->GetTimeSeconds();
	const int32 NewStep = StepAt(Now);
	if (NewStep != Step)
	{
		Step = NewStep;
		UE_LOG(LogTTShowcase, Display, TEXT("Showcase: inject %.2f ms (step %d) at %.2f s"),
			Step == INDEX_NONE ? 0.f : InjectSteps[Step], Step, Now);
	}

	// Presentation only: an Alert agent faces the camera, pitch included (TTWorkloadBrainComponent.cpp), which would tip a
	// prop into the floor. Its yaw is kept, so the turn towards the camera still shows; the brain sets the full rotation
	// again next frame and never reads it back.
	for (ATTWorkloadAgent* Agent : Agents)
	{
		const FRotator Rotation = IsValid(Agent) ? Agent->GetActorRotation() : FRotator::ZeroRotator;
		if (Rotation.Pitch != 0.0 || Rotation.Roll != 0.0)
		{
			Agent->SetActorRotation(FRotator(0.0, Rotation.Yaw, 0.0));
		}
	}

	// The gate's injected regression: the probe's own busy-wait, on the game thread, every frame of the step.
	const double Ms = Step == INDEX_NONE ? 0.0 : InjectSteps[Step];
	LastSpentMs = Ms > 0.0 ? FTTInjectionSchedule::Spin(Ms) : 0.0;
	// One CSV column per frame ("TTShowcaseInjectedMs"), so a profiled run can sort its frames by step without guessing
	// from wall-clock times. Compiled out in builds without the CSV profiler (CsvProfiler.h:161, 186).
	CSV_CUSTOM_STAT_GLOBAL(TTShowcaseInjectedMs, static_cast<float>(Ms), ECsvCustomStatOp::Set);

	if (bHud)
	{
		ShowStatusLine();
	}
}

void ATTShowcaseDirector::ShowStatusLine() const
{
	if (!GEngine)
	{
		return;
	}
	int32 StateChanges = 0;
	for (const ATTWorkloadAgent* Agent : Agents)
	{
		StateChanges += IsValid(Agent) ? Agent->GetBrain()->GetStateChanges() : 0;
	}
	const double Ms = Step == INDEX_NONE ? 0.0 : InjectSteps[Step];
	const FString Line = FString::Printf(
		TEXT("TestTrust workload: %d agents, sense > decide > act every frame (%d Patrol/Alert changes so far)  |  injected game-thread cost: %.2f ms per frame (spin took %.2f ms)"),
		Agents.Num(), StateChanges, Ms, LastSpentMs);
	// Keyed by this actor: one line, replaced every frame.
	GEngine->AddOnScreenDebugMessage(static_cast<uint64>(GetUniqueID()), 0.f, FColor::White, Line);
}
