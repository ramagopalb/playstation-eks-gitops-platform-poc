"""Tests for Observability Stack module."""
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from observability.monitoring import (
    PrometheusRule, SLODefinition, GrafanaDashboard,
    ObservabilityStack, AlertSeverity, SLOStatus,
    create_platform_alert_rules
)


class TestPrometheusRule:
    def test_valid_rule(self):
        rule = PrometheusRule(
            name="HighCPU", expr="cpu > 90", duration="5m",
            severity=AlertSeverity.WARNING, summary="CPU is high"
        )
        assert rule.validate() is True

    def test_empty_name_raises(self):
        rule = PrometheusRule(
            name="", expr="cpu > 90", duration="5m",
            severity=AlertSeverity.WARNING, summary="CPU"
        )
        with pytest.raises(ValueError, match="name"):
            rule.validate()

    def test_empty_expr_raises(self):
        rule = PrometheusRule(
            name="HighCPU", expr="", duration="5m",
            severity=AlertSeverity.WARNING, summary="CPU"
        )
        with pytest.raises(ValueError, match="expression"):
            rule.validate()

    def test_invalid_duration_raises(self):
        rule = PrometheusRule(
            name="HighCPU", expr="cpu > 90", duration="5x",
            severity=AlertSeverity.WARNING, summary="CPU"
        )
        with pytest.raises(ValueError, match="duration"):
            rule.validate()

    def test_to_dict_structure(self):
        rule = PrometheusRule(
            name="PodRestart", expr="rate(kube_pod_restarts[5m]) > 0",
            duration="2m", severity=AlertSeverity.CRITICAL, summary="Pod restarting"
        )
        d = rule.to_dict()
        assert d["alert"] == "PodRestart"
        assert "labels" in d
        assert d["labels"]["severity"] == "critical"
        assert "annotations" in d


class TestSLODefinition:
    def test_valid_slo(self):
        slo = SLODefinition(
            service_name="game-api", slo_name="availability",
            target_percentage=99.9, window_days=30,
            metric_query="sum(rate(http_requests_total{code!~'5..'}[5m]))"
        )
        assert slo.validate() is True

    def test_invalid_target_over_100(self):
        slo = SLODefinition(
            service_name="game-api", slo_name="avail",
            target_percentage=101.0, window_days=30, metric_query="query"
        )
        with pytest.raises(ValueError, match="target_percentage"):
            slo.validate()

    def test_invalid_target_zero(self):
        slo = SLODefinition(
            service_name="game-api", slo_name="avail",
            target_percentage=0.0, window_days=30, metric_query="query"
        )
        with pytest.raises(ValueError, match="target_percentage"):
            slo.validate()

    def test_error_budget_calculation(self):
        slo = SLODefinition(
            service_name="game-api", slo_name="avail",
            target_percentage=99.9, window_days=30, metric_query="q"
        )
        budget = slo.error_budget_minutes()
        assert abs(budget - 43.2) < 0.1

    def test_slo_status_healthy(self):
        slo = SLODefinition("s", "a", 99.9, 30, "q")
        assert slo.evaluate_status(99.95) == SLOStatus.HEALTHY

    def test_slo_status_at_risk(self):
        slo = SLODefinition("s", "a", 99.9, 30, "q")
        assert slo.evaluate_status(99.5) == SLOStatus.AT_RISK

    def test_slo_status_breached(self):
        slo = SLODefinition("s", "a", 99.9, 30, "q")
        assert slo.evaluate_status(98.0) == SLOStatus.BREACHED


class TestGrafanaDashboard:
    def test_valid_dashboard(self):
        dash = GrafanaDashboard(title="Platform Overview", uid="platform-overview")
        assert dash.validate() is True

    def test_empty_title_raises(self):
        dash = GrafanaDashboard(title="", uid="uid1")
        with pytest.raises(ValueError, match="title"):
            dash.validate()

    def test_add_panel(self):
        dash = GrafanaDashboard(title="EKS Metrics", uid="eks-metrics")
        dash.add_panel("CPU Usage", "graph", "avg(cpu_usage)", 1)
        assert len(dash.panels) == 1
        assert dash.panels[0]["title"] == "CPU Usage"

    def test_duplicate_panel_ids_raises(self):
        dash = GrafanaDashboard(title="EKS", uid="eks")
        dash.add_panel("Panel A", "graph", "query_a", 1)
        dash.add_panel("Panel B", "graph", "query_b", 1)
        with pytest.raises(ValueError, match="Duplicate"):
            dash.validate()

    def test_to_dict_structure(self):
        dash = GrafanaDashboard(title="Platform", uid="plat-001", tags=["platform", "eks"])
        d = dash.to_dict()
        assert d["title"] == "Platform"
        assert d["uid"] == "plat-001"
        assert "platform" in d["tags"]


class TestObservabilityStack:
    def test_add_and_get_critical_rules(self):
        stack = ObservabilityStack("ps-eks")
        rules = create_platform_alert_rules()
        for r in rules:
            stack.add_rule(r)
        critical = stack.get_critical_rules()
        assert len(critical) >= 1
        assert all(r.severity == AlertSeverity.CRITICAL for r in critical)

    def test_slo_report(self):
        stack = ObservabilityStack("ps-eks")
        slo = SLODefinition("game-api", "availability", 99.9, 30, "q")
        stack.add_slo(slo)
        report = stack.get_slo_report({"availability": 99.95})
        assert len(report) == 1
        assert report[0]["status"] == "healthy"

    def test_platform_alert_rules_count(self):
        rules = create_platform_alert_rules()
        assert len(rules) >= 4
