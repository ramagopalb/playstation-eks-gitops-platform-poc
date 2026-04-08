"""
Platform Automation & Onboarding — PlayStation Platform Engineering
Self-serve platform tooling for team onboarding, namespace provisioning, and RBAC.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum


class PlatformRole(Enum):
    DEVELOPER = "developer"
    TEAM_LEAD = "team-lead"
    PLATFORM_ENGINEER = "platform-engineer"
    READONLY = "readonly"


@dataclass
class TeamNamespace:
    """Kubernetes namespace configuration for a team."""
    team_name: str
    namespace: str
    environment: str
    resource_quota: Dict[str, str] = field(default_factory=dict)
    labels: Dict[str, str] = field(default_factory=dict)
    members: List[str] = field(default_factory=list)

    def validate(self) -> bool:
        if not self.namespace:
            raise ValueError("namespace must not be empty")
        if not self.namespace.replace("-", "").replace(".", "").isalnum():
            raise ValueError(f"namespace '{self.namespace}' contains invalid characters")
        if self.environment not in ("dev", "staging", "production"):
            raise ValueError(f"environment must be dev/staging/production, got '{self.environment}'")
        return True

    def to_k8s_manifest(self) -> Dict:
        return {
            "apiVersion": "v1",
            "kind": "Namespace",
            "metadata": {
                "name": self.namespace,
                "labels": {
                    "team": self.team_name,
                    "environment": self.environment,
                    **self.labels,
                },
            },
        }

    def to_resource_quota_manifest(self) -> Optional[Dict]:
        if not self.resource_quota:
            return None
        return {
            "apiVersion": "v1",
            "kind": "ResourceQuota",
            "metadata": {
                "name": f"{self.namespace}-quota",
                "namespace": self.namespace,
            },
            "spec": {"hard": self.resource_quota},
        }


@dataclass
class TeamRBACConfig:
    """RBAC configuration for a team in Kubernetes."""
    team_name: str
    namespace: str
    role: PlatformRole
    service_account: str = ""

    def get_role_rules(self) -> List[Dict]:
        rules_map = {
            PlatformRole.DEVELOPER: [
                {"apiGroups": ["", "apps"], "resources": ["pods", "deployments", "services"], "verbs": ["get", "list", "watch", "create", "update", "patch"]},
                {"apiGroups": [""], "resources": ["logs"], "verbs": ["get", "list"]},
            ],
            PlatformRole.TEAM_LEAD: [
                {"apiGroups": ["", "apps", "batch"], "resources": ["*"], "verbs": ["get", "list", "watch", "create", "update", "patch", "delete"]},
            ],
            PlatformRole.PLATFORM_ENGINEER: [
                {"apiGroups": ["*"], "resources": ["*"], "verbs": ["*"]},
            ],
            PlatformRole.READONLY: [
                {"apiGroups": ["", "apps"], "resources": ["*"], "verbs": ["get", "list", "watch"]},
            ],
        }
        return rules_map.get(self.role, [])

    def to_role_manifest(self) -> Dict:
        return {
            "apiVersion": "rbac.authorization.k8s.io/v1",
            "kind": "Role",
            "metadata": {"name": f"{self.team_name}-{self.role.value}", "namespace": self.namespace},
            "rules": self.get_role_rules(),
        }


class PlatformOnboardingManager:
    """Manages team onboarding to the PlayStation platform."""

    def __init__(self):
        self.teams: Dict[str, List[TeamNamespace]] = {}
        self.rbac_configs: List[TeamRBACConfig] = []

    def onboard_team(self, namespace_config: TeamNamespace, role: PlatformRole) -> Dict:
        """Onboard a new team to the platform."""
        namespace_config.validate()
        team = namespace_config.team_name
        if team not in self.teams:
            self.teams[team] = []
        self.teams[team].append(namespace_config)
        rbac = TeamRBACConfig(
            team_name=team,
            namespace=namespace_config.namespace,
            role=role,
        )
        self.rbac_configs.append(rbac)
        return {
            "team": team,
            "namespace": namespace_config.namespace,
            "environment": namespace_config.environment,
            "role": role.value,
            "manifests": [
                namespace_config.to_k8s_manifest(),
                namespace_config.to_resource_quota_manifest(),
                rbac.to_role_manifest(),
            ],
        }

    def list_teams(self) -> List[str]:
        return list(self.teams.keys())

    def get_team_namespaces(self, team_name: str) -> List[TeamNamespace]:
        return self.teams.get(team_name, [])

    def get_onboarding_checklist(self, team_name: str) -> List[Dict]:
        return [
            {"step": "Create namespace", "status": "complete", "team": team_name},
            {"step": "Apply resource quota", "status": "complete", "team": team_name},
            {"step": "Configure RBAC", "status": "complete", "team": team_name},
            {"step": "Set up ArgoCD project", "status": "complete", "team": team_name},
            {"step": "Configure monitoring", "status": "complete", "team": team_name},
        ]
