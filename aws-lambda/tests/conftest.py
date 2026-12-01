import os
from collections.abc import Generator
from unittest.mock import MagicMock, patch

import boto3
import pytest
import responses
from databricks.sdk import AccountClient, CredentialsAPI, ExperimentsAPI, ModelRegistryAPI, VolumesAPI, WorkspaceClient
from databricks.sdk.service.catalog import ModelVersionsAPI, RegisteredModelsAPI
from databricks.sdk.service.iam import AccountServicePrincipalsAPI, ServicePrincipalsAPI
from databricks.sdk.service.oauth2 import ServicePrincipalSecretsAPI
from moto import mock_aws

from databricks_cdk.utils import (
    ACCOUNT_PARAM,
    ACCOUNTS_BASE_URL,
    CLIENT_ID_PARAM,
    CLIENT_SECRET_PARAM,
    get_authentication_config,
)

WORKSPACE_URL = "https://dbc-test.cloud.databricks.com"
ACCOUNT_ID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture(scope="function", autouse=True)
def aws_credentials():
    """Generate fake AWS environment variables so boto3 is never called with 'real' values"""
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "eu-west-1"


@pytest.fixture(scope="function", autouse=True)
def patched_sleep():
    """Make readiness waits instant, sleeping advances a fake clock instead of real time"""
    clock = {"now": 0.0}

    def fake_sleep(seconds: float):
        clock["now"] += seconds

    with (
        patch("databricks_cdk.utils.monotonic", side_effect=lambda: clock["now"]),
        patch("databricks_cdk.utils.sleep", side_effect=fake_sleep) as patched,
    ):
        yield patched


@pytest.fixture(scope="function")
def workspace_client():
    workspace_client = MagicMock(spec=WorkspaceClient)

    # mock all of the underlying service api's
    workspace_client.model_registry = MagicMock(spec=ModelRegistryAPI)
    workspace_client.experiments = MagicMock(spec=ExperimentsAPI)
    workspace_client.volumes = MagicMock(spec=VolumesAPI)
    workspace_client.registered_models = MagicMock(spec=RegisteredModelsAPI)
    workspace_client.model_versions = MagicMock(spec=ModelVersionsAPI)
    workspace_client.service_principals = MagicMock(spec=ServicePrincipalsAPI)

    return workspace_client


@pytest.fixture(scope="function")
def account_client():
    account_client = MagicMock(spec=AccountClient)

    # mock all of the underlying service api's
    account_client.credentials = MagicMock(spec=CredentialsAPI)
    account_client.service_principal_secrets = MagicMock(spec=ServicePrincipalSecretsAPI)
    account_client.service_principals = MagicMock(spec=AccountServicePrincipalsAPI)

    return account_client


@pytest.fixture
def ssm_params() -> Generator[None, None, None]:
    with mock_aws():
        ssm = boto3.client("ssm")
        ssm.put_parameter(Name=ACCOUNT_PARAM, Value=ACCOUNT_ID, Type="String")
        ssm.put_parameter(Name=CLIENT_ID_PARAM, Value="some-client-id", Type="SecureString")
        ssm.put_parameter(Name=CLIENT_SECRET_PARAM, Value="some-client-secret", Type="SecureString")
        yield


@pytest.fixture
def databricks_api(ssm_params) -> Generator[responses.RequestsMock, None, None]:
    get_authentication_config.cache_clear()
    with responses.RequestsMock(assert_all_requests_are_fired=True) as mock:
        yield mock
    get_authentication_config.cache_clear()


@pytest.fixture
def databricks_accounts_api(databricks_api: responses.RequestsMock) -> responses.RequestsMock:
    oidc = f"{ACCOUNTS_BASE_URL}/oidc/accounts/{ACCOUNT_ID}"

    databricks_api.get(
        f"{ACCOUNTS_BASE_URL}/.well-known/databricks-config",
        json={"oidc_endpoint": f"{ACCOUNTS_BASE_URL}/oidc/accounts/{{account_id}}"},
    )

    databricks_api.get(
        f"{oidc}/.well-known/oauth-authorization-server",
        json={"authorization_endpoint": f"{oidc}/v1/authorize", "token_endpoint": f"{oidc}/v1/token"},
    )

    databricks_api.post(
        f"{oidc}/v1/token",
        json={"access_token": "fake-account-token", "token_type": "Bearer", "expires_in": 3600},
    )

    return databricks_api


@pytest.fixture
def databricks_workspace_api(databricks_api: responses.RequestsMock) -> responses.RequestsMock:
    oidc = f"{WORKSPACE_URL}/oidc"

    databricks_api.get(
        f"{WORKSPACE_URL}/.well-known/databricks-config",
        json={"oidc_endpoint": oidc, "workspace_id": "123"},
    )

    databricks_api.get(
        f"{oidc}/.well-known/oauth-authorization-server",
        json={"authorization_endpoint": f"{oidc}/v1/authorize", "token_endpoint": f"{oidc}/v1/token"},
    )

    databricks_api.post(
        f"{oidc}/v1/token",
        json={"access_token": "fake-workspace-token", "token_type": "Bearer", "expires_in": 3600},
    )

    return databricks_api
