
from skilltest.orchestration.agent_manifest import (
    AgentManifest,
    AgentSpec,
    load_agent_manifest,
)


# Backward compatibility with the existing analysis architecture.
AnalysisAgentSpec = AgentSpec
AnalysisManifest = AgentManifest


def load_analysis_manifest(manifest_path):
    """Load a manifest supported by the read-only analysis runner."""
    manifest = load_agent_manifest(manifest_path)

    for agent in manifest.agents:
        if agent.permissions != "read_only":
            raise ValueError(
                f"Agent '{agent.id}' currently supports only "
                "'read_only' permissions in analysis."
            )

        if agent.workspace_mode != "isolated":
            raise ValueError(
                f"Agent '{agent.id}' currently supports only "
                "'isolated' workspaces in analysis."
            )

        if agent.depends_on:
            raise ValueError(
                f"Agent '{agent.id}' depends_on dependencies are not supported "
                "by the analysis runner yet."
            )

    return manifest
