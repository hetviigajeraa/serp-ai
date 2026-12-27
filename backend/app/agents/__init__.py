from app.agents.content import ContentAnalysisAgent
from app.agents.diagnosis import DiagnosisAgent
from app.agents.keyword import KeywordIntelligenceAgent
from app.agents.onpage import OnPageSEOAgent
from app.agents.performance import WebsitePerformanceAgent
from app.agents.structural import StructuralSEOAgent
from app.agents.technical import TechnicalSEOAgent

SPECIALIST_AGENTS = [TechnicalSEOAgent, OnPageSEOAgent, ContentAnalysisAgent, KeywordIntelligenceAgent,
                     WebsitePerformanceAgent, StructuralSEOAgent]
ALL_AGENTS = SPECIALIST_AGENTS + [DiagnosisAgent]
AGENT_BY_CODE = {a.code: a for a in ALL_AGENTS}


def agent_catalog() -> list[dict]:
    return [a.describe() for a in ALL_AGENTS]
