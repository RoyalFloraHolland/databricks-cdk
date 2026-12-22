import json
import logging

from pydantic import BaseModel, SecretStr, field_serializer

from databricks_cdk.utils import (
    CnfResponse,
    delete_request,
    get_request,
    matches_current,
    patch_request,
    post_request,
    wait_until_found,
)

logger = logging.getLogger(__name__)


class StorageCredential(BaseModel):
    name: str
    comment: str | None = None


class AwsIamRole(BaseModel):
    role_arn: str


class StorageCredentialAws(StorageCredential):
    aws_iam_role: AwsIamRole


class AzureServicePrincipal(BaseModel):
    directory_id: str
    application_id: str
    client_secret: SecretStr

    @field_serializer("client_secret", when_used="always")
    def dump_secret(self, v):
        return v.get_secret_value()


class StorageCredentialAzure(StorageCredential):
    azure_service_principal: AzureServicePrincipal


class GcpServiceAccountKey(BaseModel):
    email: str
    private_key_id: SecretStr
    private_key: SecretStr

    @field_serializer("private_key_id", "private_key", when_used="always")
    def dump_secret(self, v):
        return v.get_secret_value()


class StorageCredentialGcp(StorageCredential):
    gcp_service_account_key: GcpServiceAccountKey


class StorageCredentialsProperties(BaseModel):
    workspace_url: str
    storage_credential: StorageCredentialAws | StorageCredentialAzure | StorageCredentialGcp


class StorageCredentialsResponse(CnfResponse):
    storage_credential_id: str
    storage_credential_name: str


def get_storage_credential_url(workspace_url: str) -> str:
    """Getting url for job requests"""
    return f"{workspace_url}/api/2.1/unity-catalog/storage-credentials"


def get_storage_credential_by_name(name: str, base_url: str) -> dict | None:
    try:
        return get_request(f"{base_url}/{name}")
    except Exception as e:
        logger.info(f"Storage credential not found, returning None. Exception: {e}")
        return None


def create_or_update_storage_credential(
    properties: StorageCredentialsProperties,
) -> StorageCredentialsResponse:
    """Create storage_credentials at databricks"""
    base_url = get_storage_credential_url(properties.workspace_url)
    current = get_storage_credential_by_name(properties.storage_credential.name, base_url=base_url)
    body = json.loads(properties.storage_credential.model_dump_json())
    if current is None:
        response = post_request(base_url, body=body)
        wait_until_found(
            lambda: get_storage_credential_by_name(properties.storage_credential.name, base_url=base_url),
            f"Storage credential {properties.storage_credential.name}",
        )
    elif matches_current(body, current):
        # Databricks refuses updates to a credential that external locations use (unless forced),
        # so don't send one when nothing changed, e.g. when CDK takes over an existing credential.
        logger.info(f"Storage credential {properties.storage_credential.name} is up to date, not updating it")
        response = current
    else:
        response = patch_request(f"{base_url}/{properties.storage_credential.name}", body=body)
    return StorageCredentialsResponse(
        storage_credential_name=properties.storage_credential.name,
        storage_credential_id=response.get("id"),
        physical_resource_id=properties.storage_credential.name,
    )


def delete_storage_credential(properties: StorageCredentialsProperties, physical_resource_id: str) -> CnfResponse:
    """Deletes schema at databricks"""
    base_url = get_storage_credential_url(properties.workspace_url)
    current = get_storage_credential_by_name(properties.storage_credential.name, base_url=base_url)
    if current is not None:
        delete_request(f"{base_url}/{properties.storage_credential.name}")
    else:
        logger.warning("Already removed")
    return CnfResponse(physical_resource_id=physical_resource_id)
