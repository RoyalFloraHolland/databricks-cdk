import json

import pytest
from pydantic import ValidationError
from requests.exceptions import HTTPError
from responses import matchers

from databricks_cdk.resources.jobs.job import (
    AwsAttributes,
    ConditionTask,
    DockerBasicAuth,
    FileArrivalTriggerConfiguration,
    JobCluster,
    JobProperties,
    JobResponse,
    JobSettings,
    JobTaskSettings,
    NewCluster,
    QueueSettings,
    RunJobTask,
    TableUpdateTriggerConfiguration,
    TaskDependency,
    TriggerSettings,
    create_or_update_job,
    delete_job,
    job_settings_body,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL


def get_job_settings(trigger=None) -> JobSettings:
    return JobSettings(
        name="job",
        tasks=[JobTaskSettings(task_key="task", job_cluster_key="cluster")],
        job_clusters=[
            JobCluster(
                job_cluster_key="cluster",
                new_cluster=NewCluster(spark_version="17.3.x-scala2.13", aws_attributes=AwsAttributes()),
            )
        ],
        trigger=trigger,
    )


def test_job_settings_body_without_trigger():
    body = job_settings_body(get_job_settings())

    assert "trigger" not in body
    assert body["schedule"] is None
    assert body["name"] == "job"


def test_job_settings_body_leaves_out_unset_orchestration_fields():
    body = job_settings_body(get_job_settings())

    for field in ("description", "queue", "parameters", "tags"):
        assert field not in body
    task = body["tasks"][0]
    for field in ("run_if", "run_job_task", "condition_task"):
        assert field not in task
    assert task["depends_on"] == []
    assert task["spark_python_task"] is None
    assert task["job_cluster_key"] == "cluster"


def test_job_settings_body_run_job_chain():
    job = JobSettings(
        name="chain",
        tasks=[
            JobTaskSettings(task_key="check", run_job_task=RunJobTask(job_id=1)),
            JobTaskSettings(
                task_key="gate",
                depends_on=[TaskDependency(task_key="check")],
                condition_task=ConditionTask(left="{{tasks.check.values.ok}}", op="EQUAL_TO", right="true"),
            ),
            JobTaskSettings(
                task_key="work",
                depends_on=[TaskDependency(task_key="gate", outcome="true")],
                run_if="ALL_SUCCESS",
                run_job_task=RunJobTask(job_id=2, python_params=["data", "--date", "2026-10-26"]),
            ),
        ],
        queue=QueueSettings(enabled=True),
        tags={"Application": "troll"},
    )

    body = job_settings_body(job)

    assert body["job_clusters"] == []
    assert body["queue"] == {"enabled": True}
    assert body["tags"] == {"Application": "troll"}
    check, gate, work = body["tasks"]
    assert check["run_job_task"] == {"job_id": 1}
    assert "condition_task" not in check
    assert gate["depends_on"] == [{"task_key": "check"}]
    assert gate["condition_task"] == {"left": "{{tasks.check.values.ok}}", "op": "EQUAL_TO", "right": "true"}
    assert "run_job_task" not in gate
    assert work["depends_on"] == [{"task_key": "gate", "outcome": "true"}]
    assert work["run_if"] == "ALL_SUCCESS"
    assert work["run_job_task"] == {"job_id": 2, "python_params": ["data", "--date", "2026-10-26"]}


def test_job_settings_parses_run_job_chain_from_cloudformation_properties():
    properties = JobProperties(
        workspace_url="https://test.cloud.databricks.com",
        job=JobSettings.model_validate(
            {
                "name": "chain",
                "tasks": [
                    {"task_key": "first", "run_job_task": {"job_id": "123"}},
                    {"task_key": "second", "depends_on": [{"task_key": "first"}], "run_job_task": {"job_id": "456"}},
                ],
                "queue": {"enabled": "true"},
            }
        ),
    )

    first, second = properties.job.tasks
    assert first.run_job_task.job_id == 123
    assert second.depends_on == [TaskDependency(task_key="first")]
    assert properties.job.job_clusters == []
    assert properties.job.queue.enabled is True


def test_job_settings_body_file_arrival_trigger():
    trigger = TriggerSettings(
        pause_status="UNPAUSED",
        file_arrival=FileArrivalTriggerConfiguration(url="/Volumes/catalog/schema/volume/"),
    )

    body = job_settings_body(get_job_settings(trigger))

    assert body["trigger"] == {
        "pause_status": "UNPAUSED",
        "file_arrival": {"url": "/Volumes/catalog/schema/volume/"},
    }


def test_job_settings_body_table_update_trigger():
    trigger = TriggerSettings(
        table_update=TableUpdateTriggerConfiguration(table_names=["catalog.schema.table"], condition="ANY_UPDATED"),
    )

    body = job_settings_body(get_job_settings(trigger))

    assert body["trigger"] == {"table_update": {"table_names": ["catalog.schema.table"], "condition": "ANY_UPDATED"}}


def test_job_settings_parses_trigger_from_cloudformation_properties():
    properties = JobProperties(
        workspace_url="https://test.cloud.databricks.com",
        job={
            "name": "job",
            "tasks": [{"task_key": "task"}],
            "job_clusters": [],
            "trigger": {"file_arrival": {"url": "s3://bucket/prefix/", "wait_after_last_change_seconds": "60"}},
        },
    )

    assert properties.job.trigger.file_arrival.url == "s3://bucket/prefix/"
    assert properties.job.trigger.file_arrival.wait_after_last_change_seconds == 60


def test_trigger_settings_rejects_both_trigger_types():
    with pytest.raises(ValidationError, match="got: file_arrival, table_update"):
        TriggerSettings(
            file_arrival=FileArrivalTriggerConfiguration(url="/Volumes/catalog/schema/volume/"),
            table_update=TableUpdateTriggerConfiguration(table_names=["catalog.schema.table"]),
        )


def test_trigger_settings_rejects_no_trigger_type():
    with pytest.raises(ValidationError, match="got: none"):
        TriggerSettings(pause_status="UNPAUSED")


def test_job_properties_rejects_invalid_trigger_from_cloudformation_properties():
    with pytest.raises(ValidationError, match="exactly one of file_arrival or table_update"):
        JobProperties(
            workspace_url="https://test.cloud.databricks.com",
            job={
                "name": "job",
                "tasks": [{"task_key": "task"}],
                "job_clusters": [],
                "trigger": {
                    "file_arrival": {"url": "s3://bucket/prefix/"},
                    "table_update": {"table_names": ["catalog.schema.table"]},
                },
            },
        )


JOBS_URL = f"{WORKSPACE_URL}/api/2.1/jobs"
JOB_DOES_NOT_EXIST = {"error_code": "INVALID_PARAMETER_VALUE", "message": "Job 123456789 does not exist."}


def job_properties(trigger: TriggerSettings | None = None) -> JobProperties:
    return JobProperties(workspace_url=WORKSPACE_URL, job=get_job_settings(trigger))


def test_create_job(databricks_accounts_api):
    databricks_accounts_api.post(
        f"{JOBS_URL}/create",
        match=[matchers.json_params_matcher({"name": "job"}, strict_match=False)],
        json={"job_id": 123456789},
    )
    # create waits until the job is readable, here it is found on the first read
    databricks_accounts_api.get(
        f"{JOBS_URL}/get",
        match=[matchers.json_params_matcher({"job_id": 123456789})],
        json={"job_id": 123456789},
    )

    response = create_or_update_job(job_properties(), physical_resource_id=None)

    # Databricks returns the job id as a number, the response turns it into a string
    assert response == JobResponse(job_id="123456789", physical_resource_id="123456789")


def test_update_job_resets_its_settings(databricks_accounts_api):
    databricks_accounts_api.get(
        f"{JOBS_URL}/get",
        match=[matchers.json_params_matcher({"job_id": "123456789"})],
        json={"job_id": 123456789},
    )
    reset = databricks_accounts_api.post(
        f"{JOBS_URL}/reset",
        match=[matchers.json_params_matcher({"job_id": 123456789}, strict_match=False)],
        json={},
    )
    trigger = TriggerSettings(file_arrival=FileArrivalTriggerConfiguration(url="/Volumes/main/default/landing/"))

    response = create_or_update_job(job_properties(trigger), physical_resource_id="123456789")

    new_settings = json.loads(reset.calls[0].request.body)["new_settings"]
    assert new_settings["trigger"] == {"file_arrival": {"url": "/Volumes/main/default/landing/"}}
    assert response == JobResponse(job_id="123456789", physical_resource_id="123456789")


def test_update_job_that_no_longer_exists_creates_it(databricks_accounts_api):
    # the Jobs API answers 400 with "does not exist" for a missing job
    databricks_accounts_api.get(f"{JOBS_URL}/get", status=400, json=JOB_DOES_NOT_EXIST)
    databricks_accounts_api.post(f"{JOBS_URL}/create", json={"job_id": 987654321})
    databricks_accounts_api.get(f"{JOBS_URL}/get", json={"job_id": 987654321})

    response = create_or_update_job(job_properties(), physical_resource_id="123456789")

    assert response.physical_resource_id == "987654321"


def test_other_bad_requests_are_raised(databricks_accounts_api):
    # e.g. CloudFormation rolling back with a placeholder id that is not a job id
    databricks_accounts_api.get(
        f"{JOBS_URL}/get", status=400, json={"error_code": "INVALID_PARAMETER_VALUE", "message": "Invalid job_id"}
    )

    with pytest.raises(HTTPError):
        create_or_update_job(job_properties(), physical_resource_id="2024/01/01/[$LATEST]0123456789abcdef")


def test_delete_job(databricks_accounts_api):
    databricks_accounts_api.get(f"{JOBS_URL}/get", json={"job_id": 123456789})
    databricks_accounts_api.post(
        f"{JOBS_URL}/delete", match=[matchers.json_params_matcher({"job_id": 123456789})], json={}
    )

    response = delete_job(job_properties(), physical_resource_id="123456789")

    assert response == CnfResponse(physical_resource_id="123456789")


def test_delete_job_already_removed(databricks_accounts_api):
    # no delete is registered, so sending one would fail the test
    databricks_accounts_api.get(f"{JOBS_URL}/get", status=400, json=JOB_DOES_NOT_EXIST)

    response = delete_job(job_properties(), physical_resource_id="123456789")

    assert response == CnfResponse(physical_resource_id="123456789")


def test_docker_basic_auth_masks_password():
    dba = DockerBasicAuth(username="test", password="test123")

    # masked in logs
    assert str(dba) == "username='test' password=SecretStr('**********')"

    # plain when rendered to the http request body
    assert dba.model_dump_json() == """{"username":"test","password":"test123"}"""
