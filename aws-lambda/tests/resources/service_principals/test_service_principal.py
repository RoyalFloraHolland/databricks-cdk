import pytest
from responses import matchers

from databricks_cdk.resources.service_principals.service_principal import (
    ServicePrincipalCreationError,
    ServicePrincipalNotFoundError,
    ServicePrincipalResponse,
    create_or_update_service_principal,
    delete_service_principal,
)
from databricks_cdk.utils import ACCOUNTS_BASE_URL, CnfResponse
from tests.factories import ServicePrincipalFactory, service_principal_on_databricks
from tests.helpers import (
    ACCOUNT_ID,
    APPLICATION_ID,
    SERVICE_PRINCIPAL_ID,
    WORKSPACE_URL,
    service_principal_properties,
)

SERVICE_PRINCIPALS_URL = f"{WORKSPACE_URL}/api/2.0/preview/scim/v2/ServicePrincipals"
ACCOUNT_SERVICE_PRINCIPALS_URL = f"{ACCOUNTS_BASE_URL}/api/2.0/accounts/{ACCOUNT_ID}/scim/v2/ServicePrincipals"


def test_create_service_principal(databricks_workspace_api):
    created = service_principal_on_databricks()
    databricks_workspace_api.post(
        SERVICE_PRINCIPALS_URL,
        match=[matchers.json_params_matcher({"active": True, "displayName": "deploy-service-principal"})],
        json=created.as_dict(),
    )
    # create waits until the service principal is readable, here it is found on the first read
    databricks_workspace_api.get(f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}", json=created.as_dict())

    response = create_or_update_service_principal(service_principal_properties())

    assert response == ServicePrincipalResponse(
        name="deploy-service-principal", physical_resource_id=SERVICE_PRINCIPAL_ID, application_id=APPLICATION_ID
    )


def test_create_service_principal_waits_until_service_principal_is_readable(databricks_workspace_api, patched_sleep):
    created = service_principal_on_databricks()
    databricks_workspace_api.post(SERVICE_PRINCIPALS_URL, json=created.as_dict())
    # the first read happens before Databricks makes the service principal visible, the second one finds it
    databricks_workspace_api.get(
        f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Service principal does not exist"},
    )
    databricks_workspace_api.get(f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}", json=created.as_dict())

    create_or_update_service_principal(service_principal_properties())

    patched_sleep.assert_called_once()


def test_create_service_principal_without_id_in_response(databricks_workspace_api):
    databricks_workspace_api.post(SERVICE_PRINCIPALS_URL, json=ServicePrincipalFactory.build(id=None).as_dict())

    with pytest.raises(ServicePrincipalCreationError):
        create_or_update_service_principal(service_principal_properties())


def test_update_service_principal(databricks_workspace_api):
    existing = service_principal_on_databricks(display_name="old-service-principal")
    databricks_workspace_api.get(f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}", json=existing.as_dict())
    databricks_workspace_api.put(
        f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}",
        match=[
            matchers.json_params_matcher(
                {"active": True, "applicationId": APPLICATION_ID, "displayName": "new-service-principal"}
            )
        ],
        json={},
    )

    response = create_or_update_service_principal(
        service_principal_properties(
            display_name="new-service-principal", id=SERVICE_PRINCIPAL_ID, application_id=APPLICATION_ID
        )
    )

    assert response == ServicePrincipalResponse(
        name="new-service-principal", physical_resource_id=SERVICE_PRINCIPAL_ID, application_id=APPLICATION_ID
    )


def test_update_service_principal_not_found(databricks_workspace_api):
    databricks_workspace_api.get(
        f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Service principal does not exist"},
    )

    with pytest.raises(ServicePrincipalNotFoundError):
        create_or_update_service_principal(service_principal_properties(id=SERVICE_PRINCIPAL_ID))


def test_delete_service_principal_from_workspace_and_account(databricks_workspace_api, databricks_accounts_api):
    databricks_workspace_api.delete(f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}", json={})
    databricks_accounts_api.delete(f"{ACCOUNT_SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}", json={})

    response = delete_service_principal(service_principal_properties(), physical_resource_id=SERVICE_PRINCIPAL_ID)

    assert response == CnfResponse(physical_resource_id=SERVICE_PRINCIPAL_ID)


def test_delete_service_principal_already_removed_from_workspace(databricks_workspace_api, databricks_accounts_api):
    # the workspace delete fails with not found, which ends the delete: the account client is created
    # (so it fetches its OAuth endpoints) but never gets a token or calls the account
    databricks_accounts_api.assert_all_requests_are_fired = False
    databricks_workspace_api.delete(
        f"{SERVICE_PRINCIPALS_URL}/{SERVICE_PRINCIPAL_ID}",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Service principal does not exist"},
    )

    response = delete_service_principal(service_principal_properties(), physical_resource_id=SERVICE_PRINCIPAL_ID)

    assert response == CnfResponse(physical_resource_id=SERVICE_PRINCIPAL_ID)
