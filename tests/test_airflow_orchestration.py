"""Tests for Airflow Orchestration module."""
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from airflow_orchestration.dag_manager import (
    DAGTask, DAGConfig, DAGManager, ScheduleInterval, TaskStatus,
    create_data_ingestion_dag
)


class TestDAGTask:
    def test_valid_task(self):
        task = DAGTask(task_id="extract_data", operator_type="PythonOperator")
        assert task.validate() is True

    def test_empty_task_id_raises(self):
        task = DAGTask(task_id="", operator_type="PythonOperator")
        with pytest.raises(ValueError, match="task_id"):
            task.validate()

    def test_negative_retry_count_raises(self):
        task = DAGTask(task_id="my_task", operator_type="PythonOperator", retry_count=-1)
        with pytest.raises(ValueError, match="retry_count"):
            task.validate()

    def test_zero_timeout_raises(self):
        task = DAGTask(task_id="my_task", operator_type="PythonOperator", timeout_seconds=0)
        with pytest.raises(ValueError, match="timeout_seconds"):
            task.validate()

    def test_retry_delay_timedelta(self):
        from datetime import timedelta
        task = DAGTask(task_id="my_task", operator_type="PythonOperator", retry_delay_seconds=600)
        assert task.get_retry_delay() == timedelta(seconds=600)


class TestDAGConfig:
    def _make_dag(self, tasks=None, **overrides):
        if tasks is None:
            tasks = [DAGTask("task_a", "PythonOperator")]
        defaults = dict(
            dag_id="test_dag",
            description="Test DAG",
            schedule_interval=ScheduleInterval.DAILY,
            tasks=tasks,
        )
        defaults.update(overrides)
        return DAGConfig(**defaults)

    def test_valid_dag(self):
        dag = self._make_dag()
        assert dag.validate() is True

    def test_empty_dag_id_raises(self):
        dag = self._make_dag(dag_id="")
        with pytest.raises(ValueError, match="dag_id"):
            dag.validate()

    def test_duplicate_task_ids_raises(self):
        tasks = [
            DAGTask("task_a", "PythonOperator"),
            DAGTask("task_a", "PythonOperator"),
        ]
        dag = self._make_dag(tasks=tasks)
        with pytest.raises(ValueError, match="Duplicate"):
            dag.validate()

    def test_unknown_upstream_raises(self):
        tasks = [
            DAGTask("task_b", "PythonOperator", upstream_tasks=["nonexistent"]),
        ]
        dag = self._make_dag(tasks=tasks)
        with pytest.raises(ValueError, match="unknown upstream"):
            dag.validate()

    def test_get_root_tasks(self):
        tasks = [
            DAGTask("root_task", "PythonOperator"),
            DAGTask("child_task", "PythonOperator", upstream_tasks=["root_task"]),
        ]
        dag = self._make_dag(tasks=tasks)
        roots = dag.get_root_tasks()
        assert len(roots) == 1
        assert roots[0].task_id == "root_task"

    def test_get_leaf_tasks(self):
        tasks = [
            DAGTask("root_task", "PythonOperator"),
            DAGTask("leaf_task", "PythonOperator", upstream_tasks=["root_task"]),
        ]
        dag = self._make_dag(tasks=tasks)
        leaves = dag.get_leaf_tasks()
        assert len(leaves) == 1
        assert leaves[0].task_id == "leaf_task"


class TestDAGManager:
    def test_register_and_list(self):
        manager = DAGManager()
        dag = DAGConfig(
            dag_id="my_dag",
            description="Test",
            schedule_interval=ScheduleInterval.DAILY,
            tasks=[DAGTask("t1", "PythonOperator")],
        )
        manager.register_dag(dag)
        assert "my_dag" in manager.list_dags()

    def test_get_dag_by_id(self):
        manager = DAGManager()
        dag = DAGConfig(
            dag_id="my_dag2",
            description="Test",
            schedule_interval=ScheduleInterval.HOURLY,
            tasks=[DAGTask("t1", "PythonOperator")],
        )
        manager.register_dag(dag)
        result = manager.get_dag("my_dag2")
        assert result is not None

    def test_simulate_run_all_success(self):
        manager = DAGManager()
        tasks = [
            DAGTask("task_a", "PythonOperator"),
            DAGTask("task_b", "PythonOperator", upstream_tasks=["task_a"]),
        ]
        dag = DAGConfig("test_dag", "Test", ScheduleInterval.DAILY, tasks=tasks)
        manager.register_dag(dag)
        statuses = manager.simulate_run("test_dag")
        assert statuses["task_a"] == TaskStatus.SUCCESS
        assert statuses["task_b"] == TaskStatus.SUCCESS

    def test_data_ingestion_dag_structure(self):
        dag = create_data_ingestion_dag()
        assert dag.dag_id == "playstation_data_ingestion"
        assert len(dag.tasks) == 5
        assert "data-platform" in dag.tags
        dag.validate()
