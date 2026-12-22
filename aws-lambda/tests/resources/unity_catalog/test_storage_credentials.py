from typing import Any

from responses import matchers

from databricks_cdk.resources.unity_catalog.storage_credentials import (
    AzureServicePrincipal,
    GcpServiceAccountKey,
    StorageCredentialsResponse,
    create_or_update_storage_credential,
    delete_storage_credential,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, storage_credential_properties

STORAGE_CREDENTIALS_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/storage-credentials"
ROLE_ARN = "arn:aws:iam::123456789012:role/unity-catalog-access"
NOT_FOUND = {"error_code": "STORAGE_CREDENTIAL_DOES_NOT_EXIST", "message": "Storage credential does not exist"}


def storage_credential_on_databricks(role_arn: str = ROLE_ARN) -> dict[str, Any]:
    # Databricks adds fields the CDK properties don't set, like the id, the external id and the owner
    return {
        "id": "my-credential-id",
        "name": "my-credential",
        "aws_iam_role": {"role_arn": role_arn, "external_id": "my-external-id"},
        "read_only": False,
        "owner": "someone@example.com",
    }


def test_create_storage_credential(databricks_accounts_api):
    databricks_accounts_api.get(f"{STORAGE_CREDENTIALS_URL}/my-credential", status=404, json=NOT_FOUND)
    databricks_accounts_api.post(
        STORAGE_CREDENTIALS_URL,
        match=[
            matchers.json_params_matcher(
                {"name": "my-credential", "aws_iam_role": {"role_arn": ROLE_ARN}}, strict_match=False
            )
        ],
        json=storage_credential_on_databricks(),
    )
    # create waits until the credential is readable, here it is found on the first read
    databricks_accounts_api.get(f"{STORAGE_CREDENTIALS_URL}/my-credential", json=storage_credential_on_databricks())

    response = create_or_update_storage_credential(storage_credential_properties())

    assert response == StorageCredentialsResponse(
        storage_credential_name="my-credential",
        storage_credential_id="my-credential-id",
        physical_resource_id="my-credential",
    )


def test_unchanged_storage_credential_is_not_updated(databricks_accounts_api):
    # Databricks refuses updates to a credential that external locations use, so no PATCH is registered:
    # sending one would fail the test
    databricks_accounts_api.get(f"{STORAGE_CREDENTIALS_URL}/my-credential", json=storage_credential_on_databricks())

    response = create_or_update_storage_credential(storage_credential_properties())

    assert response.physical_resource_id == "my-credential"


def test_changed_storage_credential_is_updated(databricks_accounts_api):
    databricks_accounts_api.get(
        f"{STORAGE_CREDENTIALS_URL}/my-credential",
        json=storage_credential_on_databricks(role_arn="arn:aws:iam::123456789012:role/old-role"),
    )
    databricks_accounts_api.patch(
        f"{STORAGE_CREDENTIALS_URL}/my-credential",
        match=[matchers.json_params_matcher({"aws_iam_role": {"role_arn": ROLE_ARN}}, strict_match=False)],
        json=storage_credential_on_databricks(),
    )

    response = create_or_update_storage_credential(storage_credential_properties())

    assert response == StorageCredentialsResponse(
        storage_credential_name="my-credential",
        storage_credential_id="my-credential-id",
        physical_resource_id="my-credential",
    )


def test_delete_storage_credential(databricks_accounts_api):
    databricks_accounts_api.get(f"{STORAGE_CREDENTIALS_URL}/my-credential", json=storage_credential_on_databricks())
    databricks_accounts_api.delete(f"{STORAGE_CREDENTIALS_URL}/my-credential", json={})

    response = delete_storage_credential(storage_credential_properties(), physical_resource_id="my-credential")

    assert response == CnfResponse(physical_resource_id="my-credential")


def test_delete_storage_credential_already_removed(databricks_accounts_api):
    # no DELETE is registered, so sending one would fail the test
    databricks_accounts_api.get(f"{STORAGE_CREDENTIALS_URL}/my-credential", status=404, json=NOT_FOUND)

    response = delete_storage_credential(storage_credential_properties(), physical_resource_id="my-credential")

    assert response == CnfResponse(physical_resource_id="my-credential")


def test_azure_basic_auth_masks_password():
    asp = AzureServicePrincipal(directory_id="test", application_id="test", client_secret="test123")

    # masked in logs
    assert str(asp) == "directory_id='test' application_id='test' client_secret=SecretStr('**********')"

    # plain when rendered to the http request body
    assert asp.model_dump_json() == """{"directory_id":"test","application_id":"test","client_secret":"test123"}"""


def test_docker_basic_auth_masks_password():
    gsak = GcpServiceAccountKey(email="test@example.com", private_key_id="123", private_key="0xABCDEF")

    # masked in logs
    assert (
        str(gsak)
        == "email='test@example.com' private_key_id=SecretStr('**********') private_key=SecretStr('**********')"
    )

    # plain when rendered to the http request body
    assert gsak.model_dump_json() == """{"email":"test@example.com","private_key_id":"123","private_key":"0xABCDEF"}"""
