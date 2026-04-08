"""
Airflow DAG Manager — PlayStation Data Platform Services
Manages Airflow workflow orchestration for data pipelines and platform automation.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Callable
from datetime import timedelta
from enum import Enum


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    UPSTREAM_FAILED = "upstream_failed"


class ScheduleInterval(Enum):
    HOURLY = "@hourly"
    DAILY = "@daily"
    WEEKLY = "@weekly"
    MONTHLY = "@monthly"
    NONE = None


@dataclass
class DAGTask:
    """Represents a task within an Airflow DAG."""
    task_id: str
    operator_type: str
    upstream_tasks: List[str] = field(default_factory=list)
    retry_count: int = 3
    retry_delay_seconds: int = 300
    timeout_seconds: int = 3600
    parameters: Dict = field(default_factory=dict)

    def validate(self) -> bool:
        if not self.task_id:
            raise ValueError("task_id must not be empty")
        if not self.task_id.replace("_", "").replace("-", "").isalnum():
            raise ValueError(f"task_id '{self.task_id}' contains invalid characters")
        if self.retry_count < 0:
            raise ValueError(f"retry_count must be >= 0, got {self.retry_count}")
        if self.timeout_seconds <= 0:
            raise ValueError(f"timeout_seconds must be > 0, got {self.timeout_seconds}")
        return True

    def get_retry_delay(self) -> timedelta:
        return timedelta(seconds=self.retry_delay_seconds)


@dataclass
class DAGConfig:
    """Configuration for an Airflow DAG."""
    dag_id: str
    description: str
    schedule_interval: ScheduleInterval
    tasks: List[DAGTask] = field(default_factory=list)
    catchup: bool = False
    max_active_runs: int = 1
    tags: List[str] = field(default_factory=list)
    owner: str = "platform-team"

    def validate(self) -> bool:
        if not self.dag_id:
            raise ValueError("dag_id must not be empty")
        if self.max_active_runs < 1:
            raise ValueError(f"max_active_runs must be >= 1, got {self.max_active_runs}")
        task_ids = [t.task_id for t in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("Duplicate task_ids found in DAG")
        for task in self.tasks:
            task.validate()
            for upstream in task.upstream_tasks:
                if upstream not in task_ids:
                    raise ValueError(
                        f"Task '{task.task_id}' references unknown upstream task '{upstream}'"
                    )
        return True

    def get_task(self, task_id: str) -> Optional[DAGTask]:
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        return None

    def get_root_tasks(self) -> List[DAGTask]:
        """Return tasks with no upstream dependencies."""
        return [t for t in self.tasks if not t.upstream_tasks]

    def get_leaf_tasks(self) -> List[DAGTask]:
        """Return tasks that no other task depends on."""
        all_upstreams = set()
        for t in self.tasks:
            all_upstreams.update(t.upstream_tasks)
        return [t for t in self.tasks if t.task_id not in all_upstreams]


class DAGManager:
    """Manages Airflow DAGs for PlayStation platform workflows."""

    def __init__(self):
        self.dags: Dict[str, DAGConfig] = {}

    def register_dag(self, dag: DAGConfig) -> None:
        dag.validate()
        self.dags[dag.dag_id] = dag

    def get_dag(self, dag_id: str) -> Optional[DAGConfig]:
        return self.dags.get(dag_id)

    def list_dags(self) -> List[str]:
        return list(self.dags.keys())

    def get_dags_by_tag(self, tag: str) -> List[DAGConfig]:
        return [d for d in self.dags.values() if tag in d.tags]

    def simulate_run(self, dag_id: str) -> Dict[str, TaskStatus]:
        """Simulate a DAG run and return task statuses."""
        dag = self.get_dag(dag_id)
        if not dag:
            raise ValueError(f"DAG '{dag_id}' not found")
        statuses: Dict[str, TaskStatus] = {}
        for task in dag.tasks:
            upstream_ok = all(
                statuses.get(up) == TaskStatus.SUCCESS
                for up in task.upstream_tasks
            )
            if not task.upstream_tasks or upstream_ok:
                statuses[task.task_id] = TaskStatus.SUCCESS
            else:
                statuses[task.task_id] = TaskStatus.UPSTREAM_FAILED
        return statuses


def create_data_ingestion_dag() -> DAGConfig:
    """Create a sample data ingestion DAG for PlayStation platform."""
    tasks = [
        DAGTask(
            task_id="extract_game_events",
            operator_type="PythonOperator",
            upstream_tasks=[],
        ),
        DAGTask(
            task_id="validate_schema",
            operator_type="PythonOperator",
            upstream_tasks=["extract_game_events"],
        ),
        DAGTask(
            task_id="transform_events",
            operator_type="PythonOperator",
            upstream_tasks=["validate_schema"],
        ),
        DAGTask(
            task_id="load_to_warehouse",
            operator_type="PythonOperator",
            upstream_tasks=["transform_events"],
        ),
        DAGTask(
            task_id="notify_success",
            operator_type="SlackOperator",
            upstream_tasks=["load_to_warehouse"],
        ),
    ]
    return DAGConfig(
        dag_id="playstation_data_ingestion",
        description="Ingest game event data into data warehouse",
        schedule_interval=ScheduleInterval.HOURLY,
        tasks=tasks,
        tags=["data-platform", "ingestion", "playstation"],
    )
