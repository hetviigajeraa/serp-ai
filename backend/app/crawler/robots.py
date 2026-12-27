"""robots.txt handling."""
from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser


def robots_url_for(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, "/robots.txt", "", ""))


class RobotsPolicy:
    def __init__(self, content: str | None, status: int | None, user_agent: str):
        self.content = content or ""
        self.status = status
        self.user_agent = user_agent
        self.parser = RobotFileParser()
        if status is not None and 200 <= status < 300 and content is not None:
            self.parser.parse(content.splitlines())
            self.present = True
        else:
            # 4xx => allow all; 5xx/unreachable => treated as allow (but reported)
            self.parser.parse([])
            self.present = False

    def allowed(self, url: str) -> bool:
        if not self.present:
            return True
        # RobotFileParser picks the group matching our user agent and falls back to "*".
        return self.parser.can_fetch(self.user_agent, url)

    def blocks_everything(self) -> bool:
        if not self.present:
            return False
        for agent in ("*", "Googlebot"):
            if not self.parser.can_fetch(agent, "/") and not self.parser.can_fetch(agent, "/index.html"):
                return True
        return False

    @property
    def sitemaps(self) -> list[str]:
        return list(self.parser.site_maps() or [])

    def to_dict(self) -> dict:
        return {
            "present": self.present,
            "status": self.status,
            "content": self.content[:5000],
            "sitemaps": self.sitemaps,
            "blocks_everything": self.blocks_everything(),
        }
