# PlayStation EKS GitOps Platform POC

A production-grade Kubernetes platform engineering demonstration for Sony Interactive Entertainment's Data Platform Services team. This POC showcases the skills required for the Platform Engineer role: EKS cluster management, ArgoCD GitOps workflows, Airflow orchestration, observability, and self-serve platform capabilities.

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│              AWS EKS Cluster                         │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │   ArgoCD    │  │   Airflow    │  │ Prometheus │  │
│  │  GitOps     │  │ Orchestrator │  │  /Grafana  │  │
│  └─────────────┘  └──────────────┘  └────────────┘  │
│  ┌─────────────────────────────────────────────────┐ │
│  │           Terraform IaC Modules                 │ │
│  │  EKS | IAM | VPC | Autoscaler | Monitoring     │ │
│  └─────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────┘
         ↕ GitOps (ArgoCD App of Apps)
┌────────────────────────────────────────┐
│         GitHub / GitOps Repo           │
│  Helm Charts | Kustomize | ArgoCD Apps │
└────────────────────────────────────────┘
```

## Modules

| Module | Description |
|--------|-------------|
| `eks_cluster_manager/` | EKS cluster provisioning, node groups, autoscaler config |
| `gitops_argocd/` | ArgoCD app deployments, GitOps promotion pipelines |
| `airflow_orchestration/` | Airflow DAG management, workflow automation |
| `observability/` | Prometheus, Grafana, Loki, SLO monitoring stack |
| `platform_automation/` | Self-serve platform tooling, onboarding scripts |

## Technologies

- **Kubernetes**: EKS cluster management, node lifecycle, autoscaling
- **GitOps**: ArgoCD App of Apps pattern, automated promotion pipelines
- **Infrastructure as Code**: Terraform modules (EKS, IAM, VPC, autoscaler)
- **Orchestration**: Apache Airflow DAG automation and workflow management
- **Observability**: Prometheus metrics, Grafana dashboards, Loki log aggregation
- **CI/CD**: GitHub Actions pipelines with automated testing and deployment
- **Languages**: Python, Bash, YAML, HCL (Terraform)

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run all tests
pytest tests/ -v

# Run specific module tests
pytest tests/test_eks_cluster_manager.py -v
pytest tests/test_gitops_argocd.py -v
pytest tests/test_airflow_orchestration.py -v
pytest tests/test_observability.py -v
pytest tests/test_platform_automation.py -v
```

## Test Coverage

- 25 pytest tests across 5 modules
- EKS cluster configuration validation
- ArgoCD GitOps workflow simulation
- Airflow DAG structure and task validation
- Prometheus metrics and Grafana dashboard verification
- Platform automation and onboarding script testing

## Author

**Ram Gopal Reddy Basireddy**
- GitHub: [ramagopalb](https://github.com/ramagopalb)
- LinkedIn: [ram-ba-29b110261](https://www.linkedin.com/in/ram-ba-29b110261/)
- Role Target: Platform Engineer @ Sony Interactive Entertainment (PlayStation Global)
