from typing import Any

import pytest
from responses import matchers

from databricks_cdk.resources.unity_catalog.registered_models import (
    RegisteredModelCreationError,
    RegisteredModelDeletionError,
    RegisteredModelTag,
    UnityCatalogRegisteredModelProperties,
    UnityCatalogRegisteredModelResponse,
    create_or_update_unity_catalog_registered_model,
    delete_unity_catalog_registered_model,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, unity_catalog_registered_model_properties

MODELS_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/models"
MODEL_URL = f"{MODELS_URL}/main.default.my_model"
# tags are not in the Unity Catalog API, they go through the MLflow Unity Catalog endpoints
MLFLOW_MODELS_URL = f"{WORKSPACE_URL}/api/2.0/mlflow/unity-catalog/registered-models"
ALREADY_EXISTS = {"error_code": "RESOURCE_ALREADY_EXISTS", "message": "Registered model already exists"}
NOT_FOUND = {"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Registered model does not exist"}


def registered_model_on_databricks() -> dict[str, Any]:
    return {"full_name": "main.default.my_model", "name": "my_model", "catalog_name": "main", "schema_name": "default"}


def test_create_registered_model(databricks_workspace_api):
    databricks_workspace_api.post(
        MODELS_URL,
        match=[
            matchers.json_params_matcher(
                {"catalog_name": "main", "schema_name": "default", "name": "my_model", "comment": "my comment"}
            )
        ],
        json=registered_model_on_databricks(),
    )

    response = create_or_update_unity_catalog_registered_model(unity_catalog_registered_model_properties())

    assert response == UnityCatalogRegisteredModelResponse(
        full_name="main.default.my_model", physical_resource_id="main.default.my_model"
    )


def test_create_registered_model_with_tags(databricks_workspace_api):
    databricks_workspace_api.post(MODELS_URL, json=registered_model_on_databricks())
    databricks_workspace_api.get(
        f"{MLFLOW_MODELS_URL}/get",
        match=[matchers.query_param_matcher({"name": "main.default.my_model"})],
        json={"registered_model": {}},
    )
    databricks_workspace_api.post(
        f"{MLFLOW_MODELS_URL}/set-tag",
        match=[matchers.json_params_matcher({"name": "main.default.my_model", "key": "team", "value": "data-science"})],
        json={},
    )

    create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(tags=[RegisteredModelTag(key="team", value="data-science")])
    )


def test_create_registered_model_without_full_name_in_response(databricks_workspace_api):
    databricks_workspace_api.post(MODELS_URL, json={"name": "my_model"})

    with pytest.raises(RegisteredModelCreationError):
        create_or_update_unity_catalog_registered_model(unity_catalog_registered_model_properties())


def test_create_existing_registered_model_fails_by_default(databricks_workspace_api):
    databricks_workspace_api.post(MODELS_URL, status=409, json=ALREADY_EXISTS)

    with pytest.raises(RegisteredModelCreationError):
        create_or_update_unity_catalog_registered_model(unity_catalog_registered_model_properties())


def test_create_existing_registered_model_adopts_it_when_allowed(databricks_workspace_api):
    databricks_workspace_api.post(MODELS_URL, status=409, json=ALREADY_EXISTS)
    databricks_workspace_api.get(MODEL_URL, json=registered_model_on_databricks())
    databricks_workspace_api.patch(
        MODEL_URL,
        match=[matchers.json_params_matcher({"comment": "my comment"})],
        json=registered_model_on_databricks(),
    )

    response = create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(adopt_existing=True)
    )

    assert response.physical_resource_id == "main.default.my_model"


def test_renamed_registered_model_is_created_again(databricks_workspace_api):
    # renaming in place is not supported, a new name creates a new model
    databricks_workspace_api.post(
        MODELS_URL,
        match=[matchers.json_params_matcher({"name": "my_model"}, strict_match=False)],
        json=registered_model_on_databricks(),
    )

    response = create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(), physical_resource_id="main.default.old_model"
    )

    assert response.physical_resource_id == "main.default.my_model"


def test_update_registered_model(databricks_workspace_api):
    databricks_workspace_api.get(MODEL_URL, json=registered_model_on_databricks())
    databricks_workspace_api.patch(
        MODEL_URL,
        match=[matchers.json_params_matcher({"comment": "new comment"})],
        json=registered_model_on_databricks(),
    )

    # tags are None, so they are left alone: no MLflow tag request is registered
    response = create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(comment="new comment"),
        physical_resource_id="main.default.my_model",
    )

    assert response == UnityCatalogRegisteredModelResponse(
        full_name="main.default.my_model", physical_resource_id="main.default.my_model"
    )


def test_update_registered_model_clears_removed_comment(databricks_workspace_api):
    databricks_workspace_api.get(MODEL_URL, json=registered_model_on_databricks())
    # the SDK leaves out a None comment, so an empty one is sent to clear it
    databricks_workspace_api.patch(
        MODEL_URL, match=[matchers.json_params_matcher({"comment": ""})], json=registered_model_on_databricks()
    )

    create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(comment=None), physical_resource_id="main.default.my_model"
    )


def test_update_registered_model_not_found(databricks_workspace_api):
    databricks_workspace_api.get(MODEL_URL, status=404, json=NOT_FOUND)

    with pytest.raises(RegisteredModelCreationError):
        create_or_update_unity_catalog_registered_model(
            unity_catalog_registered_model_properties(), physical_resource_id="main.default.my_model"
        )


def test_update_registered_model_syncs_tags(databricks_workspace_api):
    databricks_workspace_api.get(MODEL_URL, json=registered_model_on_databricks())
    databricks_workspace_api.patch(MODEL_URL, json=registered_model_on_databricks())
    databricks_workspace_api.get(
        f"{MLFLOW_MODELS_URL}/get",
        json={
            "registered_model": {
                "tags": [
                    {"key": "team", "value": "old-team"},
                    {"key": "unchanged", "value": "same"},
                    {"key": "removed"},
                ]
            }
        },
    )
    databricks_workspace_api.delete(
        f"{MLFLOW_MODELS_URL}/delete-tag",
        match=[matchers.json_params_matcher({"name": "main.default.my_model", "key": "removed"})],
        json={},
    )
    databricks_workspace_api.post(
        f"{MLFLOW_MODELS_URL}/set-tag",
        match=[matchers.json_params_matcher({"name": "main.default.my_model", "key": "team", "value": "data-science"})],
        json={},
    )

    # the unchanged tag is not set again: only the changed one is registered
    create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(
            tags=[
                RegisteredModelTag(key="team", value="data-science"),
                RegisteredModelTag(key="unchanged", value="same"),
            ]
        ),
        physical_resource_id="main.default.my_model",
    )


def test_update_registered_model_with_empty_tags_removes_all(databricks_workspace_api):
    databricks_workspace_api.get(MODEL_URL, json=registered_model_on_databricks())
    databricks_workspace_api.patch(MODEL_URL, json=registered_model_on_databricks())
    databricks_workspace_api.get(
        f"{MLFLOW_MODELS_URL}/get", json={"registered_model": {"tags": [{"key": "team", "value": "data-science"}]}}
    )
    databricks_workspace_api.delete(
        f"{MLFLOW_MODELS_URL}/delete-tag",
        match=[matchers.json_params_matcher({"name": "main.default.my_model", "key": "team"})],
        json={},
    )

    create_or_update_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(tags=[]), physical_resource_id="main.default.my_model"
    )


def test_adopt_existing_is_parsed_from_cloudformation_string():
    # CloudFormation sends every custom resource property as a string
    properties = UnityCatalogRegisteredModelProperties(
        workspace_url=WORKSPACE_URL,
        registered_model={"catalog_name": "main", "schema_name": "default", "name": "my_model"},
        adopt_existing="true",
    )

    assert properties.adopt_existing is True


def test_delete_registered_model(databricks_workspace_api):
    databricks_workspace_api.get(
        f"{MODEL_URL}/versions", match=[matchers.query_param_matcher({"max_results": "1"})], json={"model_versions": []}
    )
    databricks_workspace_api.delete(MODEL_URL, json={})

    response = delete_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(), physical_resource_id="main.default.my_model"
    )

    assert response == CnfResponse(physical_resource_id="main.default.my_model")


def test_delete_registered_model_with_versions_fails(databricks_workspace_api):
    # Unity Catalog only deletes empty models: no DELETE is registered, so sending one would fail the test
    databricks_workspace_api.get(f"{MODEL_URL}/versions", json={"model_versions": [{"version": 1}]})

    with pytest.raises(RegisteredModelDeletionError):
        delete_unity_catalog_registered_model(
            unity_catalog_registered_model_properties(), physical_resource_id="main.default.my_model"
        )


def test_delete_registered_model_already_removed(databricks_workspace_api):
    databricks_workspace_api.get(f"{MODEL_URL}/versions", status=404, json=NOT_FOUND)

    response = delete_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(), physical_resource_id="main.default.my_model"
    )

    assert response == CnfResponse(physical_resource_id="main.default.my_model")


def test_delete_skips_placeholder_id_after_failed_create(databricks_api):
    # after a failed create, CloudFormation rolls back with a placeholder id, so Databricks is never called
    response = delete_unity_catalog_registered_model(
        unity_catalog_registered_model_properties(), physical_resource_id="2026/12/04/[$LATEST]abcdef"
    )

    assert response == CnfResponse(physical_resource_id="2026/12/04/[$LATEST]abcdef")
