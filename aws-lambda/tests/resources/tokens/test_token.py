import json
from typing import Any

import boto3
from databricks.sdk.service.settings import CreateTokenResponse, PublicTokenInfo
from responses import matchers

from databricks_cdk.resources.tokens.token import TokenCreateReponse, create_or_update_token, delete_token
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, token_properties

TOKEN_URL = f"{WORKSPACE_URL}/api/2.0/token"
SECRET_NAME = "/databricks/token/deploy-token"
# Databricks returns token times in epoch milliseconds
CREATION_TIME = 1733300000000
EXPIRY_TIME = 1741076000000


def created_token(comment: str = "deploy token") -> dict[str, Any]:
    token_info = PublicTokenInfo(
        token_id="new-token-id", creation_time=CREATION_TIME, expiry_time=EXPIRY_TIME, comment=comment
    )
    return CreateTokenResponse(token_info=token_info, token_value="dapi-fake-new-token-value").as_dict()


def test_create_token_stores_it_in_secrets_manager(databricks_accounts_api):
    # a workspace without tokens returns an empty object
    databricks_accounts_api.get(f"{TOKEN_URL}/list", json={})
    databricks_accounts_api.post(
        f"{TOKEN_URL}/create",
        match=[matchers.json_params_matcher({"comment": "deploy token", "lifetime_seconds": 7776000})],
        json=created_token(),
    )

    response = create_or_update_token(token_properties(), physical_resource_id=None)

    stored = boto3.client("secretsmanager").get_secret_value(SecretId=SECRET_NAME)
    assert json.loads(stored["SecretString"]) == {
        "token_id": "new-token-id",
        "token_value": "dapi-fake-new-token-value",
    }
    assert response == TokenCreateReponse(
        physical_resource_id="new-token-id",
        token_secrets_arn=stored["ARN"],
        creation_time=CREATION_TIME,
        expiry_time=EXPIRY_TIME,
        comment="deploy token",
    )


def test_create_token_overwrites_secret_left_from_a_previous_token(databricks_accounts_api):
    secrets_manager = boto3.client("secretsmanager")
    existing_secret = secrets_manager.create_secret(Name=SECRET_NAME, SecretString="{}")
    databricks_accounts_api.get(f"{TOKEN_URL}/list", json={})
    databricks_accounts_api.post(f"{TOKEN_URL}/create", json=created_token())

    response = create_or_update_token(token_properties(), physical_resource_id=None)

    stored = secrets_manager.get_secret_value(SecretId=SECRET_NAME)
    assert json.loads(stored["SecretString"])["token_value"] == "dapi-fake-new-token-value"
    # the existing secret is updated, not created again
    assert response == TokenCreateReponse(
        physical_resource_id="new-token-id",
        token_secrets_arn=existing_secret["ARN"],
        creation_time=CREATION_TIME,
        expiry_time=EXPIRY_TIME,
        comment="deploy token",
    )


def test_update_token_with_a_new_comment_replaces_it(databricks_accounts_api):
    secrets_manager = boto3.client("secretsmanager")
    secrets_manager.create_secret(Name=SECRET_NAME, SecretString="{}")
    # the existing token never expires (expiry_time -1), so only the new comment triggers the replacement
    existing = PublicTokenInfo(
        token_id="existing-token-id", creation_time=CREATION_TIME, expiry_time=-1, comment="old comment"
    )
    databricks_accounts_api.get(f"{TOKEN_URL}/list", json={"token_infos": [existing.as_dict()]})
    databricks_accounts_api.post(
        f"{TOKEN_URL}/create",
        match=[matchers.json_params_matcher({"comment": "new comment", "lifetime_seconds": 7776000})],
        json=created_token(comment="new comment"),
    )
    databricks_accounts_api.post(
        f"{TOKEN_URL}/delete",
        match=[matchers.json_params_matcher({"token_id": "existing-token-id"})],
        json={},
    )

    response = create_or_update_token(token_properties(comment="new comment"), physical_resource_id="existing-token-id")

    stored = secrets_manager.get_secret_value(SecretId=SECRET_NAME)
    assert json.loads(stored["SecretString"])["token_id"] == "new-token-id"
    assert response.physical_resource_id == "new-token-id"


def test_delete_token_from_databricks_and_secrets_manager(databricks_accounts_api):
    secrets_manager = boto3.client("secretsmanager")
    secrets_manager.create_secret(Name=SECRET_NAME, SecretString="{}")
    existing = PublicTokenInfo(
        token_id="existing-token-id", creation_time=CREATION_TIME, expiry_time=EXPIRY_TIME, comment="deploy token"
    )
    databricks_accounts_api.get(f"{TOKEN_URL}/list", json={"token_infos": [existing.as_dict()]})
    databricks_accounts_api.post(
        f"{TOKEN_URL}/delete",
        match=[matchers.json_params_matcher({"token_id": "existing-token-id"})],
        json={},
    )

    response = delete_token(token_properties(), physical_resource_id="existing-token-id")

    assert response == CnfResponse(physical_resource_id="existing-token-id")
    assert secrets_manager.list_secrets()["SecretList"] == []


def test_delete_token_already_removed(databricks_accounts_api):
    # the token is not listed anymore, so no delete request is registered: sending one would fail the test
    databricks_accounts_api.get(f"{TOKEN_URL}/list", json={})

    response = delete_token(token_properties(), physical_resource_id="existing-token-id")

    assert response == CnfResponse(physical_resource_id="existing-token-id")
