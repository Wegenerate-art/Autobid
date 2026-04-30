from dataclasses import dataclass


try:
    from google.adk.agents import Agent
except Exception:  # pragma: no cover - optional runtime dependency
    Agent = None


@dataclass(frozen=True)
class AutoBidAgentSpec:
    name: str
    description: str


AGENT_SPECS = [
    AutoBidAgentSpec("tender_discovery_agent", "Uses scraper outputs as the tender discovery source."),
    AutoBidAgentSpec("qualification_agent", "Runs deterministic client/tender qualification gates."),
    AutoBidAgentSpec("business_match_agent", "Ranks every tender against every business profile."),
    AutoBidAgentSpec("bid_draft_agent", "Generates Claude-backed bid drafts for PURSUE matches only."),
    AutoBidAgentSpec("submission_review_agent", "Runs submission dry-runs and keeps real submission approval-gated."),
]


def adk_available() -> bool:
    return Agent is not None
