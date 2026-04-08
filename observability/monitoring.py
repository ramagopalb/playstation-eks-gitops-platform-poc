"""
Observability Stack — PlayStation Platform Engineering
Manages Prometheus metrics, Grafana dashboards, SLO monitoring, and alerting.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum


class AlertSeverity(Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class SLOStatus(Enum):
    HEALTHY = "healthy"
    AT_RISK = "at_risk"
    BREACHED = "breached"


@dataclass
class PrometheusRule:
    """Prometheus alerting rule definition."""
    name: str
    expr: str
    duration: str
    severity: AlertSeverity
    summary: str
    description: str = ""
    labels: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> bool:
        if not self.name:
            raise ValueError("Rule name must not be empty")
        if not self.expr:
            raise ValueError("Rule expression must not be empty")
        if not self.duration.endswith(("s", "m", "h")):
            raise ValueError(f"Invalid duration format: {self.duration}")
        return True

    def to_dict(self) -> Dict:
        return {
            "alert": self.name,
            "expr": self.expr,
            "for": self.duration,
            "labels": {"severity": self.severity.value, **self.labels},
            "annotations": {
                "summary": self.summary,
                "description": self.description,
            },
        }


@dataclass
class SLODefinition:
    """Service Level Objective definition."""
    service_name: str
    slo_name: str
    target_percentage: float
    window_days: int
    metric_query: str
    description: str = ""

    def validate(self) -> bool:
        if not (0.0 < self.target_percentage <= 100.0):
            raise ValueError(
                f"target_percentage must be between 0 and 100, got {self.target_percentage}"
            )
        if self.window_days <= 0:
            raise ValueError(f"window_days must be > 0, got {self.window_days}")
        if not self.service_name:
            raise ValueError("service_name must not be empty")
        return True

    def error_budget_minutes(self) -> float:
        """Calculate error budget in minutes for the SLO window."""
        total_minutes = self.window_days * 24 * 60
        allowed_downtime_pct = (100.0 - self.target_percentage) / 100.0
        return total_minutes * allowed_downtime_pct

    def evaluate_status(self, current_percentage: float) -> SLOStatus:
        """Evaluate current SLO status based on current metric value."""
        if current_percentage >= self.target_percentage:
            return SLOStatus.HEALTHY
        elif current_percentage >= self.target_percentage - 1.0:
            return SLOStatus.AT_RISK
        else:
            return SLOStatus.BREACHED


@dataclass
class GrafanaDashboard:
    """Grafana dashboard configuration."""
    title: str
    uid: str
    panels: List[Dict] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    refresh_interval: str = "30s"

    def add_panel(self, title: str, panel_type: str, query: str, panel_id: int) -> None:
        self.panels.append({
            "id": panel_id,
            "title": title,
            "type": panel_type,
            "targets": [{"expr": query, "legendFormat": title}],
        })

    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "uid": self.uid,
            "panels": self.panels,
            "tags": self.tags,
            "refresh": self.refresh_interval,
            "schemaVersion": 36,
        }

    def validate(self) -> bool:
        if not self.title:
            raise ValueError("Dashboard title must not be empty")
        if not self.uid:
            raise ValueError("Dashboard uid must not be empty")
        panel_ids = [p.get("id") for p in self.panels]
        if len(panel_ids) != len(set(panel_ids)):
            raise ValueError("Duplicate panel IDs found in dashboard")
        return True


class ObservabilityStack:
    """Manages the full observability stack for PlayStation platform."""

    def __init__(self, cluster_name: str):
        self.cluster_name = cluster_name
        self.rules: List[PrometheusRule] = []
        self.slos: List[SLODefinition] = []
        self.dashboards: List[GrafanaDashboard] = []

    def add_rule(self, rule: PrometheusRule) -> None:
        rule.validate()
        self.rules.append(rule)

    def add_slo(self, slo: SLODefinition) -> None:
        slo.validate()
        self.slos.append(slo)

    def add_dashboard(self, dashboard: GrafanaDashboard) -> None:
        dashboard.validate()
        self.dashboards.append(dashboard)

    def get_critical_rules(self) -> List[PrometheusRule]:
        return [r for r in self.rules if r.severity == AlertSeverity.CRITICAL]

    def get_slo_report(self, current_metrics: Dict[str, float]) -> List[Dict]:
        """Generate SLO status report given current metric values."""
        report = []
        for slo in self.slos:
            current = current_metrics.get(slo.slo_name, 100.0)
            status = slo.evaluate_status(current)
            report.append({
                "service": slo.service_name,
                "slo": slo.slo_name,
                "target": slo.target_percentage,
                "current": current,
                "status": status.value,
                "error_budget_minutes": slo.error_budget_minutes(),
            })
        return report


def create_platform_alert_rules() -> List[PrometheusRule]:
    """Create standard platform alerting rules for PlayStation EKS."""
    return [
        PrometheusRule(
            name="NodeCPUHigh",
            expr="100 - (avg by(instance) (rate(node_cpu_seconds_total{mode='idle'}[5m])) * 100) > 85",
            duration="5m",
            severity=AlertSeverity.WARNING,
            summary="Node CPU usage is above 85%",
        ),
        PrometheusRule(
            name="NodeMemoryHigh",
            expr="(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100 > 90",
            duration="5m",
            severity=AlertSeverity.CRITICAL,
            summary="Node memory usage is above 90%",
        ),
        PrometheusRule(
            name="PodCrashLooping",
            expr="rate(kube_pod_container_status_restarts_total[15m]) > 0",
            duration="5m",
            severity=AlertSeverity.CRITICAL,
            summary="Pod is crash looping",
        ),
        PrometheusRule(
            name="DeploymentReplicasMismatch",
            expr="kube_deployment_spec_replicas != kube_deployment_status_available_replicas",
            duration="5m",
            severity=AlertSeverity.WARNING,
            summary="Deployment has unavailable replicas",
        ),
    ]
