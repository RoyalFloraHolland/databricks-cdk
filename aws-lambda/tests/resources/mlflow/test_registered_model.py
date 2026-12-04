from databricks.sdk.service.ml import GetModelResponse, ModelDatabricks
from responses import matchers

from databricks_cdk.resources.mlflow.registered_model import (
    RegisteredModelCreateResponse,
    create_or_update_registered_model,
    delete_registered_model,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, mlflow_registered_model_properties

REGISTERED_MODELS_URL = f"{WORKSPACE_URL}/api/2.0/mlflow/registered-models"


def test_create_registered_model(databricks_workspace_api):
    databricks_workspace_api.post(
        f"{REGISTERED_MODELS_URL}/create",
        match=[
            matchers.json_params_matcher(
                {
                    "name": "my-model",
                    "description": "my description",
                    "tags": [{"key": "team", "value": "data-science"}],
                }
            )
        ],
        json={"registered_model": {"name": "my-model"}},
    )

    response = create_or_update_registered_model(mlflow_registered_model_properties(), physical_resource_id=None)

    # the physical resource id is the name of the registered model
    assert response == RegisteredModelCreateResponse(physical_resource_id="my-model")


def test_update_registered_model_description(databricks_workspace_api):
    existing = ModelDatabricks(name="my-model", description="old description")
    databricks_workspace_api.get(
        f"{WORKSPACE_URL}/api/2.0/mlflow/databricks/registered-models/get",
        match=[matchers.query_param_matcher({"name": "my-model"})],
        json=GetModelResponse(registered_model_databricks=existing).as_dict(),
    )
    databricks_workspace_api.patch(
        f"{REGISTERED_MODELS_URL}/update",
        match=[matchers.json_params_matcher({"name": "my-model", "description": "new description"})],
        json={},
    )

    response = create_or_update_registered_model(
        mlflow_registered_model_properties(description="new description"), physical_resource_id="my-model"
    )

    assert response == RegisteredModelCreateResponse(physical_resource_id="my-model")


def test_delete_registered_model(databricks_workspace_api):
    databricks_workspace_api.delete(
        f"{REGISTERED_MODELS_URL}/delete", match=[matchers.query_param_matcher({"name": "my-model"})], json={}
    )

    response = delete_registered_model(mlflow_registered_model_properties(), physical_resource_id="my-model")

    assert response == CnfResponse(physical_resource_id="my-model")
