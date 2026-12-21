// P03 TestTrust (showcase) - runs the perf gate's own workload agents in the Showcase map, dressed as props, and injects a
// known game-thread cost on a schedule. Media only: no benchmark, test or gate run uses it.

#pragma once

#include "GameFramework/Actor.h"
#include "TTShowcaseDirector.generated.h"

class ATTWorkloadAgent;
class UStaticMesh;

/**
 * Spawns one ATTWorkloadAgent per entry of Centers. Each agent is the benchmark's class, unchanged: its brain component
 * runs the same sense -> decide -> act update every frame (patrol circle, view-cone check against the player's camera,
 * Patrol <-> Alert, the calibrated compute step). This actor only gives each agent a prop to show and decides where its
 * patrol circle is. The scene-build script lays the circles out so that no two agents ever meet (Tools/showcase). After the
 * brains have run, it keeps each prop upright (an Alert agent's pitch towards the camera is dropped, its yaw kept).
 *
 * The injected cost uses the probe plugin's own FTTInjectionSchedule::Spin, the call the gate's injected runs use: a
 * busy-wait of a known number of milliseconds on the game thread. Steps are a list of sizes, each held for StepSeconds of
 * world time from FirstStepSeconds on, looping. Every step change is logged with its time (the capture script reads the
 * log). The numbers on screen are this run's own and are illustrative: the gate's results come from the bench batches.
 *
 * Command line (optional, for the render and capture scripts):
 *   -TTShowcaseSteps=0,0.25,0.5,1      InjectSteps (ms per frame; commas, no spaces)
 *   -TTShowcaseStepSeconds=SEC         StepSeconds
 *   -TTShowcaseFirstStep=SEC           FirstStepSeconds
 *   -TTShowcaseAgents=N                use only the first N centres (0 = an empty floor)
 *   -TTShowcaseHud                     the on-screen status line
 */
UCLASS()
class ATTShowcaseDirector : public AActor
{
	GENERATED_BODY()

public:
	ATTShowcaseDirector();

	//~ Begin AActor
	virtual void Tick(float DeltaSeconds) override;
	//~ End AActor

protected:
	//~ Begin AActor
	virtual void BeginPlay() override;
	//~ End AActor

private:
	void ReadCommandLine();
	void SpawnAgents();

	/** The step that holds at this world time (INDEX_NONE before the first step or with no steps). */
	int32 StepAt(double WorldSeconds) const;

	void ShowStatusLine() const;

	// --- The agents ------------------------------------------------------------------------------------------------------

	/** The prop each agent shows. The agent's own cube is hidden; this mesh is attached to it. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TObjectPtr<UStaticMesh> AgentMesh;

	/** Where the prop sits relative to the agent's root: its pivot, its scale and which way it faces the walking direction. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	FTransform AgentMeshTransform;

	/** Patrol-circle centres in world space, one agent each. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TArray<FVector> Centers;

	/** Start angle on the patrol circle for each centre, in radians (a missing entry is 0). */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TArray<float> Phases;

	// --- The injected cost -----------------------------------------------------------------------------------------------

	/** Injected game-thread cost per frame, in ms, one entry per step; empty = nothing is injected. */
	UPROPERTY(EditAnywhere, Category = "Showcase")
	TArray<float> InjectSteps;

	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "1"))
	float StepSeconds = 12.f;

	UPROPERTY(EditAnywhere, Category = "Showcase", meta = (ClampMin = "0"))
	float FirstStepSeconds = 0.f;

	// --- Run state -------------------------------------------------------------------------------------------------------

	UPROPERTY(Transient)
	TArray<TObjectPtr<ATTWorkloadAgent>> Agents;

	int32 MaxAgents = -1;		// -TTShowcaseAgents; -1 = every centre
	bool bHud = false;
	int32 Step = INDEX_NONE;
	double LastSpentMs = 0.0;	// what Spin really took this frame
};
