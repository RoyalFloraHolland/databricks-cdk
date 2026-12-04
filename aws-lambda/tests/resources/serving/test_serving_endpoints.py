from typing import Any

import pytest
from pydantic import ValidationError
from responses import matchers

from databricks_cdk.resources.serving.serving_endpoints import (
    EndpointTag,
    PatchTagsRequest,
    ServingEndpointError,
    ServingEndpointResponse,
    WorkloadSize,
    WorkloadType,
    create_or_update_serving_endpoint,
    delete_serving_endpoint,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, serving_endpoint_properties

SERVING_ENDPOINTS_URL = f"{WORKSPACE_URL}/api/2.0/serving-endpoints"
ENDPOINT_URL = f"{SERVING_ENDPOINTS_URL}/my-endpoint"
ALIAS_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/models/main.default.my_model/aliases/champion"
NOT_FOUND = {"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Serving endpoint does not exist"}


def endpoint_config(
    version: str, workload_size: str = "Small", entity_name: str = "main.default.my_model"
) -> dict[str, Any]:
    """The config Databricks stores and the CDK sends: one served entity getting all the traffic"""
    name = entity_name.split(".")[-1]
    return {
        "served_entities": [
            {
                "name": name,
                "entity_name": entity_name,
                "entity_version": version,
                "workload_size": workload_size,
                "workload_type": "CPU",
                "scale_to_zero_enabled": False,
            }
        ],
        "traffic_config": {"routes": [{"served_model_name": name, "traffic_percentage": 100}]},
    }


def endpoint_on_databricks(
    version: str = "3",
    workload_size: str = "Small",
    config_update: str = "NOT_UPDATING",
    tags: list[dict[str, str]] | None = None,
    entity_name: str = "main.default.my_model",
) -> dict[str, Any]:
    return {
        "name": "my-endpoint",
        "state": {"ready": "READY", "config_update": config_update},
        "config": endpoint_config(version, workload_size, entity_name),
        "tags": tags or [],
    }


def test_requires_exactly_one_of_version_or_alias():
    with pytest.raises(ValidationError):
        serving_endpoint_properties(alias=None)
    with pytest.raises(ValidationError):
        serving_endpoint_properties(entity_version="1")


def test_workload_fields_are_validated():
    entity = serving_endpoint_properties(workload_size="Medium", workload_type="GPU_SMALL").served_entity
    assert entity.workload_size is WorkloadSize.MEDIUM
    assert entity.workload_type is WorkloadType.GPU_SMALL

    with pytest.raises(ValidationError):
        serving_endpoint_properties(workload_size="Huge")
    with pytest.raises(ValidationError):
        serving_endpoint_properties(workload_type="TPU")


def test_patch_tags_between():
    request = PatchTagsRequest.between(
        current=[EndpointTag(key="team", value="data-science"), EndpointTag(key="old", value="x")],
        desired=[EndpointTag(key="team", value="data-science"), EndpointTag(key="env", value="live")],
    )

    assert request == PatchTagsRequest(add_tags=[EndpointTag(key="env", value="live")], delete_tags=["old"])


def test_create_resolves_the_alias(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, status=404, json=NOT_FOUND)
    databricks_workspace_api.get(ALIAS_URL, json={"model_name": "main.default.my_model", "version": "7"})
    databricks_workspace_api.post(
        SERVING_ENDPOINTS_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "name": "my-endpoint",
                    "config": endpoint_config("7"),
                    "tags": [{"key": "team", "value": "data-science"}],
                }
            )
        ],
        json={},
    )

    response = create_or_update_serving_endpoint(
        serving_endpoint_properties(tags=[EndpointTag(key="team", value="data-science")]), physical_resource_id=None
    )

    assert response == ServingEndpointResponse(
        name="my-endpoint", entity_version="7", physical_resource_id="my-endpoint"
    )


def test_create_accepts_a_numeric_alias_version(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, status=404, json=NOT_FOUND)
    # Unity Catalog returns the version behind an alias as a number
    databricks_workspace_api.get(ALIAS_URL, json={"model_name": "main.default.my_model", "version": 1})
    databricks_workspace_api.post(SERVING_ENDPOINTS_URL, json={})

    response = create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id=None)

    assert response.entity_version == "1"


def test_create_with_pinned_version_skips_the_alias(databricks_workspace_api):
    # no alias lookup is registered, so sending one would fail the test
    databricks_workspace_api.get(ENDPOINT_URL, status=404, json=NOT_FOUND)
    databricks_workspace_api.post(
        SERVING_ENDPOINTS_URL,
        match=[matchers.json_params_matcher({"name": "my-endpoint", "config": endpoint_config("2")})],
        json={},
    )

    response = create_or_update_serving_endpoint(
        serving_endpoint_properties(alias=None, entity_version="2"), physical_resource_id=None
    )

    assert response.entity_version == "2"


def test_create_existing_endpoint_fails_without_adopt(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks())

    with pytest.raises(ServingEndpointError, match="adopt_existing"):
        create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id=None)


def test_create_adopts_existing_endpoint_and_keeps_its_version(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(version="3"))
    databricks_workspace_api.put(
        f"{ENDPOINT_URL}/config",
        match=[matchers.json_params_matcher(endpoint_config("3", workload_size="Medium"))],
        json={},
    )

    response = create_or_update_serving_endpoint(
        serving_endpoint_properties(adopt_existing=True, workload_size="Medium"), physical_resource_id=None
    )

    assert response.entity_version == "3"


def test_update_without_changes_does_not_restart_the_endpoint(databricks_workspace_api):
    # the alias points to a newer version, but the pipeline deployed 3: CDK keeps 3 and sends nothing,
    # so neither the alias lookup nor a config update is registered
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(version="3"))

    response = create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")

    assert response.entity_version == "3"


def test_update_workload_keeps_the_served_version(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(version="3"))
    databricks_workspace_api.put(
        f"{ENDPOINT_URL}/config",
        match=[matchers.json_params_matcher(endpoint_config("3", workload_size="Medium"))],
        json={},
    )

    response = create_or_update_serving_endpoint(
        serving_endpoint_properties(workload_size="Medium"), physical_resource_id="my-endpoint"
    )

    assert response.entity_version == "3"


def test_update_pinned_version(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(version="3"))
    databricks_workspace_api.put(
        f"{ENDPOINT_URL}/config", match=[matchers.json_params_matcher(endpoint_config("4"))], json={}
    )

    response = create_or_update_serving_endpoint(
        serving_endpoint_properties(alias=None, entity_version="4"), physical_resource_id="my-endpoint"
    )

    assert response.entity_version == "4"


def test_update_to_another_model_resolves_the_alias(databricks_workspace_api):
    databricks_workspace_api.get(
        ENDPOINT_URL, json=endpoint_on_databricks(version="3", entity_name="main.default.old_model")
    )
    databricks_workspace_api.get(ALIAS_URL, json={"model_name": "main.default.my_model", "version": "7"})
    databricks_workspace_api.put(
        f"{ENDPOINT_URL}/config", match=[matchers.json_params_matcher(endpoint_config("7"))], json={}
    )

    response = create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")

    assert response.entity_version == "7"


def test_update_while_the_endpoint_is_updating_fails(databricks_workspace_api):
    # no config update is registered, so sending one would fail the test
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(config_update="IN_PROGRESS"))

    with pytest.raises(ServingEndpointError, match="already being updated"):
        create_or_update_serving_endpoint(
            serving_endpoint_properties(workload_size="Medium"), physical_resource_id="my-endpoint"
        )


def test_update_conflict_gives_a_clear_error(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks())
    databricks_workspace_api.put(
        f"{ENDPOINT_URL}/config",
        status=409,
        json={"error_code": "RESOURCE_CONFLICT", "message": "Endpoint is currently being updated"},
    )

    with pytest.raises(ServingEndpointError, match="already being updated"):
        create_or_update_serving_endpoint(
            serving_endpoint_properties(workload_size="Medium"), physical_resource_id="my-endpoint"
        )


def test_update_matching_pending_config_is_a_no_op(databricks_workspace_api):
    # During the first rollout config is still empty and the target is in pending_config. A deploy (or a
    # CloudFormation rollback) asking for that same target must not fail.
    existing = endpoint_on_databricks(version="1", config_update="IN_PROGRESS")
    existing["pending_config"] = existing.pop("config")
    existing["config"] = {}
    databricks_workspace_api.get(ENDPOINT_URL, json=existing)

    response = create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")

    assert response.entity_version == "1"


def test_update_differing_from_pending_config_fails(databricks_workspace_api):
    existing = endpoint_on_databricks(version="1", config_update="IN_PROGRESS")
    existing["pending_config"] = existing.pop("config")
    existing["config"] = {}
    databricks_workspace_api.get(ENDPOINT_URL, json=existing)

    with pytest.raises(ServingEndpointError, match="already being updated"):
        create_or_update_serving_endpoint(
            serving_endpoint_properties(workload_size="Medium"), physical_resource_id="my-endpoint"
        )


def test_unknown_config_update_state_is_not_treated_as_in_progress(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(config_update="SOME_NEW_STATE"))
    databricks_workspace_api.put(
        f"{ENDPOINT_URL}/config",
        match=[matchers.json_params_matcher(endpoint_config("3", workload_size="Medium"))],
        json={},
    )

    create_or_update_serving_endpoint(
        serving_endpoint_properties(workload_size="Medium"), physical_resource_id="my-endpoint"
    )


def test_update_serving_endpoint_not_found(databricks_workspace_api):
    databricks_workspace_api.get(ENDPOINT_URL, status=404, json=NOT_FOUND)

    with pytest.raises(ServingEndpointError, match="not found"):
        create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")


def test_update_adds_changed_tags_and_removes_missing_ones(databricks_workspace_api):
    current_tags = [
        {"key": "team", "value": "data-science"},
        {"key": "env", "value": "staging"},
        {"key": "old", "value": "x"},
    ]
    databricks_workspace_api.get(ENDPOINT_URL, json=endpoint_on_databricks(tags=current_tags))
    databricks_workspace_api.patch(
        f"{ENDPOINT_URL}/tags",
        match=[matchers.json_params_matcher({"add_tags": [{"key": "env", "value": "live"}], "delete_tags": ["old"]})],
        json={},
    )

    create_or_update_serving_endpoint(
        serving_endpoint_properties(
            tags=[EndpointTag(key="team", value="data-science"), EndpointTag(key="env", value="live")]
        ),
        physical_resource_id="my-endpoint",
    )


def test_update_with_unchanged_tags_sends_nothing(databricks_workspace_api):
    # no tags request is registered, so sending one would fail the test
    databricks_workspace_api.get(
        ENDPOINT_URL, json=endpoint_on_databricks(tags=[{"key": "team", "value": "data-science"}])
    )

    create_or_update_serving_endpoint(
        serving_endpoint_properties(tags=[EndpointTag(key="team", value="data-science")]),
        physical_resource_id="my-endpoint",
    )


def test_update_without_tags_leaves_tags_alone(databricks_workspace_api):
    # tags are None, so no tags request is registered: sending one would fail the test
    databricks_workspace_api.get(
        ENDPOINT_URL, json=endpoint_on_databricks(tags=[{"key": "team", "value": "data-science"}])
    )

    create_or_update_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")


def test_delete_serving_endpoint(databricks_workspace_api):
    databricks_workspace_api.delete(ENDPOINT_URL, json={})

    response = delete_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")

    assert response == CnfResponse(physical_resource_id="my-endpoint")


def test_delete_serving_endpoint_already_removed(databricks_workspace_api):
    databricks_workspace_api.delete(ENDPOINT_URL, status=404, json=NOT_FOUND)

    response = delete_serving_endpoint(serving_endpoint_properties(), physical_resource_id="my-endpoint")

    assert response == CnfResponse(physical_resource_id="my-endpoint")


def test_delete_skips_placeholder_id_after_failed_create(databricks_api):
    # after a failed create, CloudFormation rolls back with a placeholder id, so Databricks is never called
    response = delete_serving_endpoint(
        serving_endpoint_properties(), physical_resource_id="2026/12/04/[$LATEST]0123456789abcdef"
    )

    assert response == CnfResponse(physical_resource_id="2026/12/04/[$LATEST]0123456789abcdef")
