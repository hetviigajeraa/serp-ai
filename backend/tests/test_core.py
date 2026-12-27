import asyncio

import pytest

from app.core.security import UnsafeURLError, is_ip_blocked, normalize_link, normalize_url, url_key, validate_public_url
from app.diagnosis.scoring import DEFAULT_WEIGHTS, health_score, priority_score, validate_weights


def run(coro):
    return asyncio.run(coro)


class TestURLSafety:
    def test_normalize_adds_scheme_and_path(self):
        assert normalize_url("Example.COM") == "https://example.com/"

    def test_normalize_strips_fragment_default_port_and_tracking(self):
        assert normalize_url("http://example.com:80/a?utm_source=x&b=1#top") == "http://example.com/a?b=1"

    def test_rejects_bad_schemes_and_credentials(self):
        for bad in ("ftp://example.com", "javascript:alert(1)", "file:///etc/passwd", "https://user:pw@example.com"):
            with pytest.raises(UnsafeURLError):
                normalize_url(bad)

    def test_normalize_link_skips_non_http(self):
        assert normalize_link("https://a.com/x/", "mailto:a@b.c") is None
        assert normalize_link("https://a.com/x/", "#top") is None
        assert normalize_link("https://a.com/x/", "../y") == "https://a.com/y"

    @pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "0.0.0.0",
                                    "100.64.0.1", "::ffff:127.0.0.1", "fc00::1"])
    def test_private_ips_blocked(self, ip):
        assert is_ip_blocked(ip)

    def test_public_ip_allowed(self):
        assert not is_ip_blocked("93.184.216.34")

    def test_validate_blocks_localhost_and_private_dns(self):
        with pytest.raises(UnsafeURLError):
            validate_public_url("http://localhost:8000/")
        with pytest.raises(UnsafeURLError):
            validate_public_url("http://127.0.0.1/")
        with pytest.raises(UnsafeURLError):
            validate_public_url("https://evil.test/", resolver=lambda h, p: ["10.1.2.3"])
        with pytest.raises(UnsafeURLError):  # any private address in the answer set is rejected
            validate_public_url("https://evil.test/", resolver=lambda h, p: ["93.184.216.34", "192.168.0.1"])

    def test_validate_accepts_public_dns(self):
        assert validate_public_url("example.com", resolver=lambda h, p: ["93.184.216.34"]) == "https://example.com/"

    def test_url_key_groups_variants(self):
        assert url_key("https://www.example.com/About/") == url_key("http://example.com/about")
        assert url_key("https://example.com/?b=2&a=1") == url_key("https://example.com/?a=1&b=2")


class TestPriorityFormula:
    def test_formula_matches_paper(self):
        pb = priority_score(75, 80, 50, 90)
        expected = 0.40 * 75 + 0.30 * 80 + 0.20 * 50 + 0.10 * 90
        assert pb.score == pytest.approx(expected)
        assert sum(pb.contributions.values()) == pytest.approx(expected, abs=0.05)
        assert "Priority" in pb.reason and "largest driver" in pb.reason

    def test_inputs_clamped(self):
        assert priority_score(150, -5, 100, 100).score == pytest.approx(0.4 * 100 + 0 + 20 + 10)

    def test_custom_weights_and_validation(self):
        w = {"severity": 0.25, "impact": 0.25, "frequency": 0.25, "confidence": 0.25}
        assert priority_score(100, 0, 0, 0, w).score == 25
        with pytest.raises(ValueError):
            validate_weights({"severity": 0.5, "impact": 0.5, "frequency": 0.5, "confidence": 0})
        with pytest.raises(ValueError):
            validate_weights({"severity": 1.0})
        assert abs(sum(DEFAULT_WEIGHTS.values()) - 1) < 1e-9

    def test_health_score_bounds(self):
        assert health_score([]) == 100
        many = [{"code": f"X{i}", "severity": "CRITICAL", "frequency_pct": 100} for i in range(20)]
        assert health_score(many) == 0
