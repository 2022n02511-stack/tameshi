
from skilltest.orchestration.dashboard import AgentDashboard
from skilltest.orchestration.runner import run_agents


def run_agents_with_dashboard(
    configs,
    *,
    mode,
    parallel=3,
    runs_dir=None,
    provider_limits=None,
):
    dashboard = AgentDashboard()

    with dashboard:
        result = run_agents(
            configs,
            mode=mode,
            parallel=parallel,
            runs_dir=runs_dir,
            provider_limits=provider_limits,
            on_update=dashboard,
        )

    return result
