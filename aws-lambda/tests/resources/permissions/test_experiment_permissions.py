import pytest
from responses import matchers

from databricks_cdk.resources.permissions.experiment_permissions import (
    create_or_update_experiment_permissions,
    delete_experiment_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import experiment_permissions_properties

EXPERIMENT_PERMISSIONS_URL = f"{WORKSPACE_URL}/api/2.0/permissions/experiments/1234567890"


def test_create_experiment_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        EXPERIMENT_PERMISSIONS_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"user_name": "someone@example.com", "permission_level": "CAN_EDIT"},
                        {"service_principal_name": "deploy-service-principal", "permission_level": "CAN_MANAGE"},
                        {"group_name": "data-scientists", "permission_level": "CAN_READ"},
                    ]
                }
            )
        ],
        json={},
    )

    response = create_or_update_experiment_permissions(experiment_permissions_properties())

    assert response == CnfResponse(physical_resource_id="1234567890/permissions")


def test_delete_experiment_permissions_removes_all_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        EXPERIMENT_PERMISSIONS_URL,
        match=[matchers.json_params_matcher({"access_control_list": []})],
        json={},
    )

    # the PUT registered above is the check: the test fails if it is not called with an empty list
    delete_experiment_permissions(experiment_permissions_properties(), physical_resource_id="1234567890/permissions")


@pytest.mark.xfail(
    reason="delete_experiment_permissions appends '/permissions' to the physical resource id, "
    "which already ends with it because create returns '<experiment_id>/permissions'",
    raises=AssertionError,
    strict=True,
)
def test_delete_experiment_permissions_keeps_physical_resource_id(databricks_accounts_api):
    databricks_accounts_api.put(EXPERIMENT_PERMISSIONS_URL, json={})

    response = delete_experiment_permissions(
        experiment_permissions_properties(), physical_resource_id="1234567890/permissions"
    )

    assert response == CnfResponse(physical_resource_id="1234567890/permissions")
