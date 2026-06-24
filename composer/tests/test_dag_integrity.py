"""DAG integrity tests.

Validates that DAGs import without error, contain no cycles, and that the
expected task wiring exists. Skips automatically if Airflow is unavailable.
"""
import pathlib
import sys

import pytest

pytest.importorskip("airflow")

from airflow.models import DagBag  # noqa: E402

DAGS_DIR = pathlib.Path(__file__).resolve().parents[1] / "dags"


@pytest.fixture(scope="module")
def dagbag():
    sys.path.insert(0, str(DAGS_DIR))
    return DagBag(dag_folder=str(DAGS_DIR), include_examples=False)


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}, f"DAG import errors: {dagbag.import_errors}"


def test_dag_loaded(dagbag):
    dag = dagbag.get_dag("ride_analytics_batch")
    assert dag is not None
    assert dag.schedule_interval == "0 2 * * *"


def test_task_count(dagbag):
    dag = dagbag.get_dag("ride_analytics_batch")
    # start + 3 silver + 4 gold + 3 dq + 1 refresh + end
    assert len(dag.tasks) >= 12


def test_no_cycle(dagbag):
    from airflow.utils.dag_cycle_tester import check_cycle

    dag = dagbag.get_dag("ride_analytics_batch")
    check_cycle(dag)  # raises if a cycle exists
