from responses import matchers

from databricks_cdk.resources.permissions.cluster_permissions import (
    create_or_update_cluster_permissions,
    delete_cluster_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import cluster_permissions_properties


def test_create_cluster_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        f"{WORKSPACE_URL}/api/2.0/permissions/clusters/0123-456789-abcdefgh",
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"group_name": "data-engineers", "permission_level": "CAN_RESTART"},
                        {"service_principal_name": "deploy-service-principal", "permission_level": "CAN_MANAGE"},
                    ]
                }
            )
        ],
        json={},
    )

    response = create_or_update_cluster_permissions(cluster_permissions_properties())

    assert response == CnfResponse(physical_resource_id="0123-456789-abcdefgh/permissions")


def test_delete_cluster_permissions_leaves_permissions_untouched(databricks_api):
    response = delete_cluster_permissions(physical_resource_id="0123-456789-abcdefgh/permissions")
    assert response == CnfResponse(physical_resource_id="0123-456789-abcdefgh/permissions")
