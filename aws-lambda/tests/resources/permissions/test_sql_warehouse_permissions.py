from responses import matchers

from databricks_cdk.resources.permissions.sql_warehouse_permissions import (
    create_or_update_warehouse_permissions,
    delete_warehouse_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import sql_warehouse_permissions_properties


def test_create_warehouse_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        f"{WORKSPACE_URL}/api/2.0/permissions/sql/endpoints/d1184e5b9f6c2a3e",
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"group_name": "data-analysts", "permission_level": "CAN_USE"},
                        {"service_principal_name": "deploy-service-principal", "permission_level": "CAN_MANAGE"},
                    ]
                }
            )
        ],
        json={},
    )

    response = create_or_update_warehouse_permissions(sql_warehouse_permissions_properties())

    assert response == CnfResponse(physical_resource_id="d1184e5b9f6c2a3e/permissions")


def test_delete_warehouse_permissions_leaves_permissions_untouched(databricks_api):
    # no request is registered, so any call to Databricks would fail the test
    response = delete_warehouse_permissions(physical_resource_id="d1184e5b9f6c2a3e/permissions")

    assert response == CnfResponse(physical_resource_id="d1184e5b9f6c2a3e/permissions")
