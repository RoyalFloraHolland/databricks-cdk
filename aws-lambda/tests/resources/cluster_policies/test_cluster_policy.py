import json

import pytest
from requests.exceptions import HTTPError
from responses import matchers

from databricks_cdk.resources.cluster_policies.cluster_policy import (
    create_or_update_cluster_policy,
    delete_cluster_policy,
    get_cluster_policy_by_id,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import PolicyFactory, cluster_policy_properties

CLUSTER_POLICIES_URL = f"{WORKSPACE_URL}/api/2.0/policies/clusters"


def test_get_cluster_policy_by_id(databricks_accounts_api):
    existing = PolicyFactory.build(policy_id="existing-policy-id")
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        match=[matchers.json_params_matcher({"policy_id": "existing-policy-id"})],
        json=existing.as_dict(),
    )

    policy = get_cluster_policy_by_id("existing-policy-id", WORKSPACE_URL)

    assert policy == existing.as_dict()


def test_create_cluster_policy(databricks_accounts_api):
    create = databricks_accounts_api.post(
        f"{CLUSTER_POLICIES_URL}/create",
        match=[
            matchers.json_params_matcher({"name": "my-policy", "description": "some description"}, strict_match=False)
        ],
        json={"policy_id": "new-policy-id"},
    )
    # create waits until the policy is readable, here it is found on the first read
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        match=[matchers.json_params_matcher({"policy_id": "new-policy-id"})],
        json=PolicyFactory.build(policy_id="new-policy-id").as_dict(),
    )

    response = create_or_update_cluster_policy(cluster_policy_properties(), physical_resource_id=None)

    assert response == CnfResponse(physical_resource_id="new-policy-id")

    # Databricks expects the definition as a JSON string, without the unset policy element fields
    definition = json.loads(create.calls[0].request.body)["definition"]
    assert json.loads(definition) == {
        "autotermination_minutes": {"type": "range", "defaultValue": 60, "maxValue": 120},
        "spark_version": {"type": "fixed", "value": "auto:latest-lts", "hidden": True},
    }


def test_create_cluster_policy_waits_until_policy_is_readable(databricks_accounts_api, patched_sleep):
    databricks_accounts_api.post(f"{CLUSTER_POLICIES_URL}/create", json={"policy_id": "new-policy-id"})
    # the first read happens before Databricks makes the policy visible, the second one finds it
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Policy does not exist"},
    )
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get", json=PolicyFactory.build(policy_id="new-policy-id").as_dict()
    )

    response = create_or_update_cluster_policy(cluster_policy_properties(), physical_resource_id=None)

    assert response == CnfResponse(physical_resource_id="new-policy-id")
    patched_sleep.assert_called_once()


def test_update_cluster_policy(databricks_accounts_api):
    existing = PolicyFactory.build(policy_id="existing-policy-id", name="my-old-policy")
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        match=[matchers.json_params_matcher({"policy_id": "existing-policy-id"})],
        json=existing.as_dict(),
    )
    databricks_accounts_api.post(
        f"{CLUSTER_POLICIES_URL}/edit",
        match=[
            matchers.json_params_matcher(
                {"policy_id": "existing-policy-id", "name": "my-new-policy", "description": "some description"},
                strict_match=False,
            )
        ],
        json={},
    )

    response = create_or_update_cluster_policy(
        cluster_policy_properties(name="my-new-policy"), physical_resource_id="existing-policy-id"
    )

    assert response == CnfResponse(physical_resource_id="existing-policy-id")


@pytest.mark.xfail(
    reason="get_cluster_policy_by_id raises HTTPError when the policy does not exist, "
    "so create_or_update_cluster_policy never recreates a policy that was removed",
    raises=HTTPError,
    strict=True,
)
def test_update_cluster_policy_recreates_removed_policy(databricks_accounts_api):
    # while the bug exists the create and wait calls are never made, remove this line together with the xfail
    databricks_accounts_api.assert_all_requests_are_fired = False
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        match=[matchers.json_params_matcher({"policy_id": "removed-policy-id"})],
        status=400,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Policy does not exist"},
    )
    databricks_accounts_api.post(f"{CLUSTER_POLICIES_URL}/create", json={"policy_id": "new-policy-id"})
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        match=[matchers.json_params_matcher({"policy_id": "new-policy-id"})],
        json=PolicyFactory.build(policy_id="new-policy-id").as_dict(),
    )

    response = create_or_update_cluster_policy(cluster_policy_properties(), physical_resource_id="removed-policy-id")

    assert response == CnfResponse(physical_resource_id="new-policy-id")


def test_delete_cluster_policy(databricks_accounts_api):
    existing = PolicyFactory.build(policy_id="existing-policy-id")
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        match=[matchers.json_params_matcher({"policy_id": "existing-policy-id"})],
        json=existing.as_dict(),
    )
    databricks_accounts_api.post(
        f"{CLUSTER_POLICIES_URL}/delete",
        match=[matchers.json_params_matcher({"policy_id": "existing-policy-id"})],
        json={},
    )

    response = delete_cluster_policy(cluster_policy_properties(), physical_resource_id="existing-policy-id")

    assert response == CnfResponse(physical_resource_id="existing-policy-id")


@pytest.mark.xfail(
    reason="get_cluster_policy_by_id raises HTTPError when the policy does not exist, "
    "so the 'Already removed' branch in delete_cluster_policy is never reached",
    raises=HTTPError,
    strict=True,
)
def test_delete_cluster_policy_already_removed(databricks_accounts_api):
    databricks_accounts_api.get(
        f"{CLUSTER_POLICIES_URL}/get",
        status=400,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Policy does not exist"},
    )

    response = delete_cluster_policy(cluster_policy_properties(), physical_resource_id="removed-policy-id")

    assert response == CnfResponse(physical_resource_id="removed-policy-id")
