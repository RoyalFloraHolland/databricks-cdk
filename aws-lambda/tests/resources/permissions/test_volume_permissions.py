import json
from typing import Any

import pytest
import responses
from databricks.sdk.service.catalog import GetPermissionsResponse, Privilege, PrivilegeAssignment
from responses import matchers

from databricks_cdk.resources.permissions.volume_permissions import (
    create_or_update_volume_permissions,
    delete_volume_permissions,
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


@pytest.mark.xfail(
    reason="_get_volume_grants never passes next_page_token as page_token, "
    "so it requests the first page again and loops forever when grants span more than one page",
    raises=AssertionError,
    strict=True,
)
def test_update_volume_permissions_reads_every_page_of_grants(databricks_workspace_api):
    # while the bug exists the update call is never made, remove this line together with the xfail
    databricks_workspace_api.assert_all_requests_are_fired = False
    first_page_requests = 0

    def grants_page(request):
        nonlocal first_page_requests
        if "page_token=page-2" in request.url:
            body = existing_grants(PrivilegeAssignment(principal="data-analysts", privileges=[Privilege.READ_VOLUME]))
            return 200, {}, json.dumps(body)
        first_page_requests += 1
        assert first_page_requests == 1, "the first page was requested again instead of the next one"
        body = existing_grants(PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME]))
        return 200, {}, json.dumps({**body, "next_page_token": "page-2"})

    databricks_workspace_api.add_callback(responses.GET, VOLUME_PERMISSIONS_URL, callback=grants_page)
    # both principals are already granted, so nothing needs to change
    databricks_workspace_api.patch(
        VOLUME_PERMISSIONS_URL, match=[matchers.json_params_matcher({"changes": []})], json={}
    )

    create_or_update_volume_permissions(
        volume_permissions_properties(
            PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME]),
            PrivilegeAssignment(principal="data-analysts", privileges=[Privilege.READ_VOLUME]),
        )
    )


@pytest.mark.xfail(
    reason="delete_volume_permissions calls _get_volume_grants without the workspace client",
    raises=TypeError,
    strict=True,
)
def test_delete_volume_permissions_revokes_all_privileges(databricks_workspace_api):
    # while the bug exists Databricks is never called, remove this line together with the xfail
    databricks_workspace_api.assert_all_requests_are_fired = False
    databricks_workspace_api.get(
        VOLUME_PERMISSIONS_URL,
        json=existing_grants(PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME])),
    )
    databricks_workspace_api.patch(
        VOLUME_PERMISSIONS_URL,
        match=[matchers.json_params_matcher({"changes": [{"principal": "data-engineers", "remove": ["READ_VOLUME"]}]})],
        json={},
    )

    response = delete_volume_permissions(
        volume_permissions_properties(), physical_resource_id="main.default.my_volume/permissions"
    )

    assert response == CnfResponse(physical_resource_id="main.default.my_volume/permissions")
