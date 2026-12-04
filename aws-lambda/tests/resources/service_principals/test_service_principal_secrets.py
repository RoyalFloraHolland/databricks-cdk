import json

import boto3
import pytest
from databricks.sdk.errors import NotFound
from databricks.sdk.service.oauth2 import CreateServicePrincipalSecretResponse, SecretInfo

from databricks_cdk.resources.service_principals.service_principal_secrets import (
    ServicePrincipalSecretsCreationError,
    ServicePrincipalSecretsResponse,
    create_or_update_service_principal_secrets,
    delete_service_principal_secrets,
)
from databricks_cdk.utils import ACCOUNTS_BASE_URL, CnfResponse
from tests.factories import service_principal_on_databricks
from tests.helpers import ACCOUNT_ID, APPLICATION_ID, SERVICE_PRINCIPAL_ID, service_principal_secrets_properties

ACCOUNT_SERVICE_PRINCIPAL_URL = (
    f"{ACCOUNTS_BASE_URL}/api/2.0/accounts/{ACCOUNT_ID}/scim/v2/ServicePrincipals/{SERVICE_PRINCIPAL_ID}"
)
SECRETS_URL = (
    f"{ACCOUNTS_BASE_URL}/api/2.0/accounts/{ACCOUNT_ID}/servicePrincipals/{SERVICE_PRINCIPAL_ID}/credentials/secrets"
)

# secrets are stored in Secrets Manager under the display name and id of the service principal
SECRET_NAME = f"/databricks/service_principal/secrets/deploy-service-principal/{SERVICE_PRINCIPAL_ID}/my-secret-id"


def test_create_service_principal_secrets_stores_credentials_in_secrets_manager(databricks_accounts_api):
    databricks_accounts_api.get(ACCOUNT_SERVICE_PRINCIPAL_URL, json=service_principal_on_databricks().as_dict())
    databricks_accounts_api.post(
        SECRETS_URL,
        json=CreateServicePrincipalSecretResponse(id="my-secret-id", secret="fake-client-secret").as_dict(),
    )

    response = create_or_update_service_principal_secrets(service_principal_secrets_properties())

    secrets_manager = boto3.client("secretsmanager")
    stored = secrets_manager.get_secret_value(SecretId=SECRET_NAME)
    assert json.loads(stored["SecretString"]) == {"client_id": APPLICATION_ID, "client_secret": "fake-client-secret"}
    assert response == ServicePrincipalSecretsResponse(
        physical_resource_id="my-secret-id", secrets_manager_arn=stored["ARN"], secrets_manager_name=SECRET_NAME
    )


def test_create_service_principal_secrets_without_id_in_response(databricks_accounts_api):
    databricks_accounts_api.get(ACCOUNT_SERVICE_PRINCIPAL_URL, json=service_principal_on_databricks().as_dict())
    databricks_accounts_api.post(SECRETS_URL, json={"secret": "fake-client-secret"})

    with pytest.raises(ServicePrincipalSecretsCreationError):
        create_or_update_service_principal_secrets(service_principal_secrets_properties())


def test_update_service_principal_secrets_returns_the_existing_secret(databricks_accounts_api):
    existing_in_secrets_manager = boto3.client("secretsmanager").create_secret(Name=SECRET_NAME, SecretString="{}")
    databricks_accounts_api.get(ACCOUNT_SERVICE_PRINCIPAL_URL, json=service_principal_on_databricks().as_dict())
    databricks_accounts_api.get(
        SECRETS_URL,
        json={"secrets": [SecretInfo(id="other-secret-id").as_dict(), SecretInfo(id="my-secret-id").as_dict()]},
    )

    # no secret is created: no POST is registered, so sending one would fail the test
    response = create_or_update_service_principal_secrets(
        service_principal_secrets_properties(), physical_resource_id="my-secret-id"
    )

    assert response == ServicePrincipalSecretsResponse(
        physical_resource_id="my-secret-id",
        secrets_manager_arn=existing_in_secrets_manager["ARN"],
        secrets_manager_name=SECRET_NAME,
    )


def test_update_service_principal_secrets_not_found_on_databricks(databricks_accounts_api):
    databricks_accounts_api.get(ACCOUNT_SERVICE_PRINCIPAL_URL, json=service_principal_on_databricks().as_dict())
    databricks_accounts_api.get(SECRETS_URL, json={"secrets": [SecretInfo(id="other-secret-id").as_dict()]})

    with pytest.raises(NotFound):
        create_or_update_service_principal_secrets(
            service_principal_secrets_properties(), physical_resource_id="my-secret-id"
        )


def test_delete_service_principal_secrets_from_databricks_and_secrets_manager(databricks_accounts_api):
    secrets_manager = boto3.client("secretsmanager")
    secrets_manager.create_secret(Name=SECRET_NAME, SecretString="{}")
    databricks_accounts_api.delete(f"{SECRETS_URL}/my-secret-id", json={})
    databricks_accounts_api.get(ACCOUNT_SERVICE_PRINCIPAL_URL, json=service_principal_on_databricks().as_dict())

    response = delete_service_principal_secrets(service_principal_secrets_properties(), "my-secret-id")

    assert response == CnfResponse(physical_resource_id="my-secret-id")
    assert secrets_manager.list_secrets()["SecretList"] == []


def test_delete_service_principal_secrets_already_removed(databricks_accounts_api):
    # neither Databricks nor Secrets Manager have the secret anymore, the delete still succeeds
    databricks_accounts_api.delete(
        f"{SECRETS_URL}/my-secret-id",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Secret does not exist"},
    )
    databricks_accounts_api.get(ACCOUNT_SERVICE_PRINCIPAL_URL, json=service_principal_on_databricks().as_dict())

    response = delete_service_principal_secrets(service_principal_secrets_properties(), "my-secret-id")

    assert response == CnfResponse(physical_resource_id="my-secret-id")
