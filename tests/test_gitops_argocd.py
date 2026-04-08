"""Tests for ArgoCD GitOps Manager module."""
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gitops_argocd.argocd_manager import (
    ArgoApplication, ArgoAppSource, AppOfAppsManager,
    GitOpsPromoter, SyncPolicy, HealthStatus
)


class TestArgoApplication:
    def _make_app(self, **overrides):
        source = ArgoAppSource(
            repo_url="https://github.com/ramagopalb/ps-gitops",
            path="apps/game-service",
        )
        defaults = dict(
            name="game-service",
            namespace="argocd",
            source=source,
            destination_server="https://kubernetes.default.svc",
            destination_namespace="game-platform",
        )
        defaults.update(overrides)
        return ArgoApplication(**defaults)

    def test_valid_application(self):
        app = self._make_app()
        assert app.validate() is True

    def test_empty_name_raises(self):
        app = self._make_app(name="")
        with pytest.raises(ValueError, match="name"):
            app.validate()

    def test_invalid_repo_url_raises(self):
        source = ArgoAppSource(repo_url="not-a-valid-url", path="apps/")
        app = self._make_app(source=source)
        with pytest.raises(ValueError, match="repo_url"):
            app.validate()

    def test_manifest_structure(self):
        app = self._make_app()
        manifest = app.to_manifest()
        assert manifest["apiVersion"] == "argoproj.io/v1alpha1"
        assert manifest["kind"] == "Application"
        assert manifest["metadata"]["name"] == "game-service"
        assert "spec" in manifest
        assert "destination" in manifest["spec"]

    def test_automated_sync_policy(self):
        app = self._make_app(sync_policy=SyncPolicy.AUTOMATED)
        manifest = app.to_manifest()
        assert "automated" in manifest["spec"]["syncPolicy"]

    def test_manual_sync_policy(self):
        app = self._make_app(sync_policy=SyncPolicy.MANUAL)
        manifest = app.to_manifest()
        assert manifest["spec"]["syncPolicy"] == {}


class TestAppOfAppsManager:
    def test_add_and_list_applications(self):
        manager = AppOfAppsManager("root-app", "https://github.com/ramagopalb/ps-gitops")
        source = ArgoAppSource(repo_url="https://github.com/ramagopalb/ps-gitops", path="apps/svc-a")
        app = ArgoApplication("svc-a", "argocd", source, "https://kubernetes.default.svc", "default")
        manager.add_application(app)
        assert "svc-a" in manager.list_applications()

    def test_get_existing_application(self):
        manager = AppOfAppsManager("root-app", "https://github.com/ramagopalb/ps-gitops")
        source = ArgoAppSource(repo_url="https://github.com/ramagopalb/ps-gitops", path="apps/svc-b")
        app = ArgoApplication("svc-b", "argocd", source, "https://kubernetes.default.svc", "default")
        manager.add_application(app)
        result = manager.get_application("svc-b")
        assert result is not None
        assert result.name == "svc-b"

    def test_get_nonexistent_application_returns_none(self):
        manager = AppOfAppsManager("root-app", "https://github.com/ramagopalb/ps-gitops")
        assert manager.get_application("nonexistent") is None

    def test_root_app_manifest(self):
        manager = AppOfAppsManager("ps-root", "https://github.com/ramagopalb/ps-gitops")
        manifest = manager.generate_root_app_manifest()
        assert manifest["metadata"]["name"] == "ps-root"
        assert manifest["spec"]["source"]["repoURL"] == "https://github.com/ramagopalb/ps-gitops"


class TestGitOpsPromoter:
    def test_valid_dev_to_staging(self):
        promoter = GitOpsPromoter()
        assert promoter.can_promote("dev", "staging") is True

    def test_valid_staging_to_production(self):
        promoter = GitOpsPromoter()
        assert promoter.can_promote("staging", "production") is True

    def test_invalid_dev_to_production(self):
        promoter = GitOpsPromoter()
        assert promoter.can_promote("dev", "production") is False

    def test_promote_records_history(self):
        promoter = GitOpsPromoter()
        result = promoter.promote("game-service", "v1.2.3", "dev", "staging")
        assert result["status"] == "success"
        assert len(promoter.get_promotion_history()) == 1

    def test_invalid_promotion_raises(self):
        promoter = GitOpsPromoter()
        with pytest.raises(ValueError, match="Cannot promote"):
            promoter.promote("game-service", "v1.0.0", "dev", "production")

    def test_history_filter_by_app(self):
        promoter = GitOpsPromoter()
        promoter.promote("app-a", "v1.0", "dev", "staging")
        promoter.promote("app-b", "v2.0", "dev", "staging")
        history = promoter.get_promotion_history("app-a")
        assert len(history) == 1
        assert history[0]["app_name"] == "app-a"
