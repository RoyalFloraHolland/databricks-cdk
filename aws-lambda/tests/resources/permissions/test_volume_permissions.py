from typing import Any

from databricks.sdk.service.catalog import GetPermissionsResponse, Privilege, PrivilegeAssignment
from responses import matchers

from databricks_cdk.resources.permissions.volume_permissions import (
    create_or_update_volume_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import volume_permissions_properties

VOLUME_PERMISSIONS_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/permissions/VOLUME/main.default.my_volume"


def existing_grants(*privilege_assignments: PrivilegeAssignment) -> dict[str, Any]:
    return GetPermissionsResponse(privilege_assignments=list(privilege_assignments)).as_dict()


def test_create_volume_permissions_grants_new_principal(databricks_workspace_api):
    databricks_workspace_api.get(VOLUME_PERMISSIONS_URL, json=existing_grants())
    databricks_workspace_api.patch(
        VOLUME_PERMISSIONS_URL,
        match=[
            matchers.json_params_matcher(
                {"changes": [{"principal": "data-engineers", "add": ["READ_VOLUME", "WRITE_VOLUME"]}]}
            )
        ],
        json={},
    )

    response = create_or_update_volume_permissions(
        volume_permissions_properties(
            PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME, Privilege.WRITE_VOLUME])
        )
    )

    assert response == CnfResponse(physical_resource_id="main.default.my_volume/permissions")


def test_update_volume_permissions_revokes_principal_not_in_properties(databricks_workspace_api):
    databricks_workspace_api.get(
        VOLUME_PERMISSIONS_URL,
        json=existing_grants(
            PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME]),
            PrivilegeAssignment(principal="someone@example.com", privileges=[Privilege.WRITE_VOLUME]),
        ),
    )
    databricks_workspace_api.patch(
        VOLUME_PERMISSIONS_URL,
        match=[
            matchers.json_params_matcher(
                {"changes": [{"principal": "someone@example.com", "remove": ["WRITE_VOLUME"]}]}
            )
        ],
        json={},
    )

    # the PATCH registered above is the check: someone@example.com is only known from the grants read before it
    create_or_update_volume_permissions(
        volume_permissions_properties(
            PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME])
        )
    )
