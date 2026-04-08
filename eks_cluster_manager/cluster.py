"""
EKS Cluster Manager — PlayStation Data Platform Services
Handles EKS cluster configuration, node group management, and autoscaler settings.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class NodeGroupConfig:
    """Configuration for an EKS managed node group."""
    name: str
    instance_types: List[str]
    min_size: int
    max_size: int
    desired_size: int
    labels: Dict[str, str] = field(default_factory=dict)
    taints: List[Dict] = field(default_factory=list)

    def validate(self) -> bool:
        """Validate node group configuration constraints."""
        if self.min_size < 0:
            raise ValueError(f"min_size must be >= 0, got {self.min_size}")
        if self.max_size < self.min_size:
            raise ValueError(f"max_size ({self.max_size}) must be >= min_size ({self.min_size})")
        if not (self.min_size <= self.desired_size <= self.max_size):
            raise ValueError(
                f"desired_size ({self.desired_size}) must be between "
                f"min_size ({self.min_size}) and max_size ({self.max_size})"
            )
        if not self.instance_types:
            raise ValueError("instance_types must not be empty")
        return True


@dataclass
class EKSClusterConfig:
    """EKS cluster configuration for PlayStation Data Platform."""
    cluster_name: str
    kubernetes_version: str
    region: str
    vpc_id: str
    subnet_ids: List[str]
    node_groups: List[NodeGroupConfig] = field(default_factory=list)
    tags: Dict[str, str] = field(default_factory=dict)
    enable_cluster_autoscaler: bool = True
    enable_aws_load_balancer_controller: bool = True
    enable_metrics_server: bool = True

    def validate(self) -> bool:
        """Validate cluster configuration."""
        if not self.cluster_name:
            raise ValueError("cluster_name must not be empty")
        if not self.cluster_name.replace("-", "").replace("_", "").isalnum():
            raise ValueError(f"cluster_name '{self.cluster_name}' contains invalid characters")
        if not self.kubernetes_version:
            raise ValueError("kubernetes_version must be specified")
        if not self.vpc_id.startswith("vpc-"):
            raise ValueError(f"vpc_id must start with 'vpc-', got '{self.vpc_id}'")
        if len(self.subnet_ids) < 2:
            raise ValueError("At least 2 subnet_ids required for high availability")
        for ng in self.node_groups:
            ng.validate()
        return True

    def to_terraform_vars(self) -> Dict:
        """Generate Terraform variable map for EKS module."""
        return {
            "cluster_name": self.cluster_name,
            "cluster_version": self.kubernetes_version,
            "vpc_id": self.vpc_id,
            "subnet_ids": self.subnet_ids,
            "region": self.region,
            "tags": self.tags,
            "managed_node_groups": {
                ng.name: {
                    "instance_types": ng.instance_types,
                    "min_size": ng.min_size,
                    "max_size": ng.max_size,
                    "desired_size": ng.desired_size,
                    "labels": ng.labels,
                }
                for ng in self.node_groups
            },
        }


class ClusterAutoscalerConfig:
    """Cluster Autoscaler configuration for EKS."""

    def __init__(self, cluster_name: str, region: str, min_nodes: int = 1, max_nodes: int = 20):
        self.cluster_name = cluster_name
        self.region = region
        self.min_nodes = min_nodes
        self.max_nodes = max_nodes

    def get_helm_values(self) -> Dict:
        """Generate Helm values for cluster-autoscaler chart."""
        return {
            "autoDiscovery": {
                "clusterName": self.cluster_name,
            },
            "awsRegion": self.region,
            "rbac": {"serviceAccount": {"annotations": {
                "eks.amazonaws.com/role-arn": f"arn:aws:iam::123456789012:role/{self.cluster_name}-autoscaler"
            }}},
            "extraArgs": {
                "balance-similar-node-groups": True,
                "skip-nodes-with-system-pods": False,
                "scale-down-delay-after-add": "5m",
                "scale-down-unneeded-time": "10m",
            },
        }

    def validate_scale_bounds(self, requested_scale: int) -> bool:
        """Check if a scale request is within configured bounds."""
        return self.min_nodes <= requested_scale <= self.max_nodes


def get_recommended_instance_types(workload_type: str) -> List[str]:
    """Return recommended EC2 instance types for different workload profiles."""
    recommendations = {
        "general": ["m5.xlarge", "m5.2xlarge", "m5a.xlarge"],
        "compute": ["c5.2xlarge", "c5.4xlarge", "c5n.2xlarge"],
        "memory": ["r5.xlarge", "r5.2xlarge", "r5a.xlarge"],
        "gpu": ["g4dn.xlarge", "g4dn.2xlarge"],
        "spot": ["m5.xlarge", "m5a.xlarge", "m4.xlarge", "c5.xlarge"],
    }
    return recommendations.get(workload_type, recommendations["general"])
