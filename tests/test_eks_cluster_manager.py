"""Tests for EKS Cluster Manager module."""
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eks_cluster_manager.cluster import (
    NodeGroupConfig, EKSClusterConfig, ClusterAutoscalerConfig,
    get_recommended_instance_types
)


class TestNodeGroupConfig:
    def test_valid_node_group(self):
        ng = NodeGroupConfig(
            name="general", instance_types=["m5.xlarge"],
            min_size=1, max_size=5, desired_size=2
        )
        assert ng.validate() is True

    def test_invalid_min_size(self):
        ng = NodeGroupConfig(
            name="general", instance_types=["m5.xlarge"],
            min_size=-1, max_size=5, desired_size=2
        )
        with pytest.raises(ValueError, match="min_size"):
            ng.validate()

    def test_max_less_than_min(self):
        ng = NodeGroupConfig(
            name="general", instance_types=["m5.xlarge"],
            min_size=5, max_size=2, desired_size=3
        )
        with pytest.raises(ValueError, match="max_size"):
            ng.validate()

    def test_desired_out_of_range(self):
        ng = NodeGroupConfig(
            name="general", instance_types=["m5.xlarge"],
            min_size=1, max_size=3, desired_size=5
        )
        with pytest.raises(ValueError, match="desired_size"):
            ng.validate()

    def test_empty_instance_types(self):
        ng = NodeGroupConfig(
            name="general", instance_types=[],
            min_size=1, max_size=5, desired_size=2
        )
        with pytest.raises(ValueError, match="instance_types"):
            ng.validate()


class TestEKSClusterConfig:
    def _make_config(self, **overrides):
        defaults = dict(
            cluster_name="ps-data-platform",
            kubernetes_version="1.28",
            region="eu-west-1",
            vpc_id="vpc-0abc123456def",
            subnet_ids=["subnet-aaa", "subnet-bbb"],
        )
        defaults.update(overrides)
        return EKSClusterConfig(**defaults)

    def test_valid_cluster(self):
        config = self._make_config()
        assert config.validate() is True

    def test_empty_cluster_name(self):
        config = self._make_config(cluster_name="")
        with pytest.raises(ValueError, match="cluster_name"):
            config.validate()

    def test_invalid_vpc_id(self):
        config = self._make_config(vpc_id="vpc123")
        with pytest.raises(ValueError, match="vpc-"):
            config.validate()

    def test_single_subnet(self):
        config = self._make_config(subnet_ids=["subnet-aaa"])
        with pytest.raises(ValueError, match="2 subnet_ids"):
            config.validate()

    def test_terraform_vars_output(self):
        config = self._make_config()
        tf_vars = config.to_terraform_vars()
        assert tf_vars["cluster_name"] == "ps-data-platform"
        assert "subnet_ids" in tf_vars
        assert "vpc_id" in tf_vars


class TestClusterAutoscaler:
    def test_valid_scale_within_bounds(self):
        autoscaler = ClusterAutoscalerConfig("ps-cluster", "eu-west-1", min_nodes=2, max_nodes=20)
        assert autoscaler.validate_scale_bounds(5) is True
        assert autoscaler.validate_scale_bounds(2) is True
        assert autoscaler.validate_scale_bounds(20) is True

    def test_scale_out_of_bounds(self):
        autoscaler = ClusterAutoscalerConfig("ps-cluster", "eu-west-1", min_nodes=2, max_nodes=10)
        assert autoscaler.validate_scale_bounds(1) is False
        assert autoscaler.validate_scale_bounds(11) is False

    def test_helm_values_structure(self):
        autoscaler = ClusterAutoscalerConfig("ps-cluster", "eu-west-1")
        values = autoscaler.get_helm_values()
        assert "autoDiscovery" in values
        assert values["autoDiscovery"]["clusterName"] == "ps-cluster"
        assert "extraArgs" in values


class TestInstanceRecommendations:
    def test_general_workload(self):
        instances = get_recommended_instance_types("general")
        assert len(instances) > 0
        assert all("m5" in i or "m4" in i for i in instances if "m" in i)

    def test_compute_workload(self):
        instances = get_recommended_instance_types("compute")
        assert len(instances) > 0

    def test_unknown_workload_returns_general(self):
        instances = get_recommended_instance_types("unknown_workload")
        assert len(instances) > 0
