"""Tests for Platform Automation and Onboarding module."""
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from platform_automation.onboarding import (
    TeamNamespace, TeamRBACConfig, PlatformOnboardingManager, PlatformRole
)


class TestTeamNamespace:
    def test_valid_namespace(self):
        ns = TeamNamespace(
            team_name="game-platform", namespace="game-platform-dev",
            environment="dev", members=["ram@ps.com"]
        )
        assert ns.validate() is True

    def test_empty_namespace_raises(self):
        ns = TeamNamespace(team_name="team-a", namespace="", environment="dev")
        with pytest.raises(ValueError, match="namespace"):
            ns.validate()

    def test_invalid_environment_raises(self):
        ns = TeamNamespace(team_name="team-a", namespace="team-a-ns", environment="unknown")
        with pytest.raises(ValueError, match="environment"):
            ns.validate()

    def test_namespace_manifest_structure(self):
        ns = TeamNamespace(team_name="data-team", namespace="data-team-prod", environment="production")
        manifest = ns.to_k8s_manifest()
        assert manifest["kind"] == "Namespace"
        assert manifest["metadata"]["name"] == "data-team-prod"
        assert manifest["metadata"]["labels"]["team"] == "data-team"

    def test_resource_quota_manifest(self):
        ns = TeamNamespace(
            team_name="data-team", namespace="data-team-dev", environment="dev",
            resource_quota={"cpu": "4", "memory": "8Gi", "pods": "20"}
        )
        quota = ns.to_resource_quota_manifest()
        assert quota is not None
        assert quota["kind"] == "ResourceQuota"
        assert quota["spec"]["hard"]["cpu"] == "4"

    def test_no_resource_quota_returns_none(self):
        ns = TeamNamespace(team_name="team", namespace="team-ns", environment="dev")
        assert ns.to_resource_quota_manifest() is None


class TestTeamRBACConfig:
    def test_developer_role_rules(self):
        rbac = TeamRBACConfig("data-team", "data-team-dev", PlatformRole.DEVELOPER)
        rules = rbac.get_role_rules()
        assert len(rules) > 0
        verbs = rules[0]["verbs"]
        assert "get" in verbs
        assert "delete" not in verbs

    def test_platform_engineer_full_access(self):
        rbac = TeamRBACConfig("platform-team", "kube-system", PlatformRole.PLATFORM_ENGINEER)
        rules = rbac.get_role_rules()
        assert rules[0]["verbs"] == ["*"]

    def test_readonly_no_write_verbs(self):
        rbac = TeamRBACConfig("viewer-team", "default", PlatformRole.READONLY)
        rules = rbac.get_role_rules()
        all_verbs = rules[0]["verbs"]
        assert "create" not in all_verbs
        assert "delete" not in all_verbs
        assert "get" in all_verbs

    def test_role_manifest_structure(self):
        rbac = TeamRBACConfig("my-team", "my-namespace", PlatformRole.DEVELOPER)
        manifest = rbac.to_role_manifest()
        assert manifest["kind"] == "Role"
        assert "my-namespace" in manifest["metadata"]["namespace"]


class TestPlatformOnboardingManager:
    def test_onboard_team_registers_correctly(self):
        manager = PlatformOnboardingManager()
        ns = TeamNamespace(team_name="game-team", namespace="game-team-dev", environment="dev")
        result = manager.onboard_team(ns, PlatformRole.DEVELOPER)
        assert result["team"] == "game-team"
        assert "game-team" in manager.list_teams()

    def test_onboard_team_returns_manifests(self):
        manager = PlatformOnboardingManager()
        ns = TeamNamespace(
            team_name="analytics", namespace="analytics-staging", environment="staging",
            resource_quota={"cpu": "8", "memory": "16Gi"}
        )
        result = manager.onboard_team(ns, PlatformRole.TEAM_LEAD)
        assert len(result["manifests"]) >= 3

    def test_get_team_namespaces(self):
        manager = PlatformOnboardingManager()
        ns1 = TeamNamespace("platform", "platform-dev", "dev")
        ns2 = TeamNamespace("platform", "platform-staging", "staging")
        manager.onboard_team(ns1, PlatformRole.DEVELOPER)
        manager.onboard_team(ns2, PlatformRole.DEVELOPER)
        namespaces = manager.get_team_namespaces("platform")
        assert len(namespaces) == 2

    def test_onboarding_checklist(self):
        manager = PlatformOnboardingManager()
        checklist = manager.get_onboarding_checklist("test-team")
        assert len(checklist) == 5
        assert all(item["status"] == "complete" for item in checklist)
