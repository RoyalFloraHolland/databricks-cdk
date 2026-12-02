from responses import matchers

from databricks_cdk.resources.permissions.cluster_policy_permissions import (
    create_or_update_cluster_policy_permissions,
    delete_cluster_policy_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import cluster_policy_permissions_properties


def test_create_cluster_policy_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        f"{WORKSPACE_URL}/api/2.0/permissions/cluster-policies/D0F3B2A4C6E81234",
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"user_name": "someone@example.com", "permission_level": "CAN_USE"},
                        {"group_name": "data-engineers", "permission_level": "CAN_USE"},
                    ]
                }
            )
        ],
        json={},
    )

    response = create_or_update_cluster_policy_permissions(cluster_policy_permissions_properties())

    assert response == CnfResponse(physical_resource_id="D0F3B2A4C6E81234")


def test_delete_cluster_policy_permissions_leaves_permissions_untouched(databricks_api):
    response = delete_cluster_policy_permissions(physical_resource_id="D0F3B2A4C6E81234")
    assert response == CnfResponse(physical_resource_id="D0F3B2A4C6E81234")
