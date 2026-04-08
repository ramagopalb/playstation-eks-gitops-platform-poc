"""
ArgoCD GitOps Manager — PlayStation Platform Engineering
Manages ArgoCD applications, App of Apps pattern, and promotion pipelines.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from enum import Enum
import yaml


class SyncPolicy(Enum):
    MANUAL = "manual"
    AUTOMATED = "automated"
    AUTOMATED_PRUNE = "automated_prune"


class HealthStatus(Enum):
    HEALTHY = "Healthy"
    PROGRESSING = "Progressing"
    DEGRADED = "Degraded"
    SUSPENDED = "Suspended"
    MISSING = "Missing"
    UNKNOWN = "Unknown"


@dataclass
class ArgoAppSource:
    """Source configuration for an ArgoCD application."""
    repo_url: str
    path: str
    target_revision: str = "HEAD"
    helm_values_files: List[str] = field(default_factory=list)
    kustomize_images: List[str] = field(default_factory=list)

    def is_helm(self) -> bool:
        return bool(self.helm_values_files)

    def is_kustomize(self) -> bool:
        return bool(self.kustomize_images)


@dataclass
class ArgoApplication:
    """ArgoCD Application manifest representation."""
    name: str
    namespace: str
    source: ArgoAppSource
    destination_server: str
    destination_namespace: str
    sync_policy: SyncPolicy = SyncPolicy.AUTOMATED
    project: str = "default"
    labels: Dict[str, str] = field(default_factory=dict)

    def to_manifest(self) -> Dict:
        """Generate ArgoCD Application manifest."""
        manifest = {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Application",
            "metadata": {
                "name": self.name,
                "namespace": self.namespace,
                "labels": self.labels,
            },
            "spec": {
                "project": self.project,
                "source": {
                    "repoURL": self.source.repo_url,
                    "path": self.source.path,
                    "targetRevision": self.source.target_revision,
                },
                "destination": {
                    "server": self.destination_server,
                    "namespace": self.destination_namespace,
                },
                "syncPolicy": self._build_sync_policy(),
            },
        }
        if self.source.is_helm() and self.source.helm_values_files:
            manifest["spec"]["source"]["helm"] = {
                "valueFiles": self.source.helm_values_files
            }
        return manifest

    def _build_sync_policy(self) -> Dict:
        if self.sync_policy == SyncPolicy.MANUAL:
            return {}
        policy = {
            "automated": {
                "selfHeal": True,
                "prune": self.sync_policy == SyncPolicy.AUTOMATED_PRUNE,
            },
            "syncOptions": ["CreateNamespace=true"],
        }
        return policy

    def validate(self) -> bool:
        if not self.name:
            raise ValueError("Application name must not be empty")
        if not self.source.repo_url.startswith(("https://", "git@")):
            raise ValueError(f"Invalid repo_url: {self.source.repo_url}")
        if not self.source.path:
            raise ValueError("Source path must not be empty")
        return True


class AppOfAppsManager:
    """Manages the ArgoCD App of Apps pattern for PlayStation platform."""

    def __init__(self, root_app_name: str, repo_url: str):
        self.root_app_name = root_app_name
        self.repo_url = repo_url
        self.applications: List[ArgoApplication] = []

    def add_application(self, app: ArgoApplication):
        self.applications.append(app)

    def get_application(self, name: str) -> Optional[ArgoApplication]:
        for app in self.applications:
            if app.name == name:
                return app
        return None

    def list_applications(self) -> List[str]:
        return [app.name for app in self.applications]

    def generate_root_app_manifest(self, apps_path: str = "apps/") -> Dict:
        """Generate the root ArgoCD application that manages all child apps."""
        return {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Application",
            "metadata": {
                "name": self.root_app_name,
                "namespace": "argocd",
            },
            "spec": {
                "project": "default",
                "source": {
                    "repoURL": self.repo_url,
                    "path": apps_path,
                    "targetRevision": "HEAD",
                },
                "destination": {
                    "server": "https://kubernetes.default.svc",
                    "namespace": "argocd",
                },
                "syncPolicy": {
                    "automated": {"selfHeal": True, "prune": True},
                    "syncOptions": ["CreateNamespace=true"],
                },
            },
        }


class GitOpsPromoter:
    """Handles GitOps promotion across environments."""

    ENVIRONMENTS = ["dev", "staging", "production"]

    def __init__(self):
        self.promotion_history: List[Dict] = []

    def can_promote(self, from_env: str, to_env: str) -> bool:
        """Validate that promotion path is allowed."""
        valid_promotions = {
            "dev": "staging",
            "staging": "production",
        }
        return valid_promotions.get(from_env) == to_env

    def promote(self, app_name: str, image_tag: str, from_env: str, to_env: str) -> Dict:
        """Simulate a GitOps promotion between environments."""
        if not self.can_promote(from_env, to_env):
            raise ValueError(f"Cannot promote from '{from_env}' to '{to_env}'")
        record = {
            "app_name": app_name,
            "image_tag": image_tag,
            "from_env": from_env,
            "to_env": to_env,
            "status": "pending",
        }
        self.promotion_history.append(record)
        record["status"] = "success"
        return record

    def get_promotion_history(self, app_name: Optional[str] = None) -> List[Dict]:
        if app_name:
            return [r for r in self.promotion_history if r["app_name"] == app_name]
        return self.promotion_history
