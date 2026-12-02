from responses import matchers

from databricks_cdk.resources.permissions.job_permissions import (
    create_or_update_job_permissions,
    delete_job_permissions,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import job_permissions_properties

JOB_PERMISSIONS_URL = f"{WORKSPACE_URL}/api/2.0/permissions/jobs/123456789"


def test_create_job_permissions(databricks_accounts_api):
    databricks_accounts_api.put(
        JOB_PERMISSIONS_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"user_name": "someone@example.com", "permission_level": "CAN_MANAGE_RUN"},
                        # the owner is always added
                        {"service_principal_name": "deploy-service-principal", "permission_level": "IS_OWNER"},
                    ]
                }
            )
        ],
        json={},
    )

    response = create_or_update_job_permissions(job_permissions_properties())

    assert response == CnfResponse(physical_resource_id="123456789/permissions")


def test_delete_job_permissions_keeps_only_the_owner(databricks_accounts_api):
    databricks_accounts_api.put(
        JOB_PERMISSIONS_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "access_control_list": [
                        {"service_principal_name": "deploy-service-principal", "permission_level": "IS_OWNER"}
                    ]
                }
            )
        ],
        json={},
    )

    response = delete_job_permissions(job_permissions_properties(), physical_resource_id="123456789/permissions")

    assert response == CnfResponse(physical_resource_id="123456789/permissions")
