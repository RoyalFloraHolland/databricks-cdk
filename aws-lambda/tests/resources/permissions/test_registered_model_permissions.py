import pytest
from responses import matchers

from databricks_cdk.resources.permissions.registered_model_permissions import (
    create_or_update_registered_model_permissions,
    delete_registered_model_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import registered_model_permissions_properties

REGISTERED_MODEL_PERMISSIONS_URL = (
    f"{WORKSPACE_URL}/api/2.0/permissions/registered-models/0f3c9a2b7d1e4f5a8b6c3d2e1f0a9b8c"
)


def test_create_registered_model_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        REGISTERED_MODEL_PERMISSIONS_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"user_name": "someone@example.com", "permission_level": "CAN_EDIT"},
                        {"service_principal_name": "deploy-service-principal", "permission_level": "CAN_MANAGE"},
                        {"group_name": "data-scientists", "permission_level": "CAN_MANAGE_STAGING_VERSIONS"},
                    ]
                }
            )
        ],
        json={},
    )

    response = create_or_update_registered_model_permissions(registered_model_permissions_properties())

    assert response == CnfResponse(physical_resource_id="0f3c9a2b7d1e4f5a8b6c3d2e1f0a9b8c/permissions")


def test_delete_registered_model_permissions_removes_all_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        REGISTERED_MODEL_PERMISSIONS_URL,
        match=[matchers.json_params_matcher({"access_control_list": []})],
        json={},
    )

    # the PUT registered above is the check: the test fails if it is not called with an empty list
    delete_registered_model_permissions(
        registered_model_permissions_properties(), physical_resource_id="0f3c9a2b7d1e4f5a8b6c3d2e1f0a9b8c/permissions"
    )


@pytest.mark.xfail(
    reason="delete_registered_model_permissions appends '/permissions' to the physical resource id, "
    "which already ends with it because create returns '<registered_model_id>/permissions'",
    raises=AssertionError,
    strict=True,
)
def test_delete_registered_model_permissions_keeps_physical_resource_id(databricks_accounts_api):
    databricks_accounts_api.put(REGISTERED_MODEL_PERMISSIONS_URL, json={})

    response = delete_registered_model_permissions(
        registered_model_permissions_properties(), physical_resource_id="0f3c9a2b7d1e4f5a8b6c3d2e1f0a9b8c/permissions"
    )

    assert response == CnfResponse(physical_resource_id="0f3c9a2b7d1e4f5a8b6c3d2e1f0a9b8c/permissions")
