from databricks.sdk.service.ml import Experiment, ExperimentTag, GetExperimentResponse
from responses import matchers

from databricks_cdk.resources.mlflow.experiment import (
    ExperimentCreateResponse,
    create_or_update_experiment,
    delete_experiment,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, experiment_properties

EXPERIMENTS_URL = f"{WORKSPACE_URL}/api/2.0/mlflow/experiments"


def experiment_on_databricks(name: str, description: str) -> GetExperimentResponse:
    tag = ExperimentTag(key="mlflow.note.content", value=description)
    return GetExperimentResponse(experiment=Experiment(experiment_id="1234567890", name=name, tags=[tag]))


def test_create_experiment_with_description(databricks_workspace_api):
    databricks_workspace_api.post(
        f"{EXPERIMENTS_URL}/create",
        match=[
            matchers.json_params_matcher(
                {
                    "name": "/Shared/my-experiment",
                    # the description is stored as the mlflow.note.content tag
                    "tags": [{"key": "mlflow.note.content", "value": "my description"}],
                }
            )
        ],
        json={"experiment_id": "1234567890"},
    )

    response = create_or_update_experiment(experiment_properties(description="my description"))

    assert response == ExperimentCreateResponse(name="/Shared/my-experiment", physical_resource_id="1234567890")


def test_update_experiment_renames_it(databricks_workspace_api):
    databricks_workspace_api.get(
        f"{EXPERIMENTS_URL}/get",
        match=[matchers.query_param_matcher({"experiment_id": "1234567890"})],
        json=experiment_on_databricks(name="/Shared/old-experiment", description="my description").as_dict(),
    )
    databricks_workspace_api.post(
        f"{EXPERIMENTS_URL}/update",
        match=[matchers.json_params_matcher({"experiment_id": "1234567890", "new_name": "/Shared/my-experiment"})],
        json={},
    )

    response = create_or_update_experiment(experiment_properties(), physical_resource_id="1234567890")

    assert response == ExperimentCreateResponse(name="/Shared/my-experiment", physical_resource_id="1234567890")


def test_update_experiment_sets_the_new_description(databricks_workspace_api):
    databricks_workspace_api.get(
        f"{EXPERIMENTS_URL}/get",
        json=experiment_on_databricks(name="/Shared/my-experiment", description="old description").as_dict(),
    )
    databricks_workspace_api.post(
        f"{EXPERIMENTS_URL}/set-experiment-tag",
        match=[
            matchers.json_params_matcher(
                {"experiment_id": "1234567890", "key": "mlflow.note.content", "value": "new description"}
            )
        ],
        json={},
    )

    # the name did not change, so no update request is registered: sending one would fail the test
    response = create_or_update_experiment(
        experiment_properties(description="new description"), physical_resource_id="1234567890"
    )

    assert response == ExperimentCreateResponse(name="/Shared/my-experiment", physical_resource_id="1234567890")


def test_delete_experiment(databricks_workspace_api):
    databricks_workspace_api.post(
        f"{EXPERIMENTS_URL}/delete",
        match=[matchers.json_params_matcher({"experiment_id": "1234567890"})],
        json={},
    )

    response = delete_experiment(experiment_properties(), physical_resource_id="1234567890")

    assert response == CnfResponse(physical_resource_id="1234567890")
