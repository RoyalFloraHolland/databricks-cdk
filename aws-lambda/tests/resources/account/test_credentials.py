import pytest
from databricks.sdk.service.provisioning import AwsCredentials, Credential, StsRole
from responses import matchers

from databricks_cdk.resources.account.credentials import (
    CredentialsResponse,
    create_or_update_credentials,
    delete_credentials,
)
from databricks_cdk.utils import ACCOUNTS_BASE_URL, CnfResponse
from tests.helpers import ACCOUNT_ID, credentials_properties

CREDENTIALS_URL = f"{ACCOUNTS_BASE_URL}/api/2.0/accounts/{ACCOUNT_ID}/credentials"
CREDENTIALS_ID = "3a5c7e9b-1d2f-4a6b-8c0d-2e4f6a8b0c1d"
ROLE_ARN = "arn:aws:iam::123456789012:role/databricks-cross-account"
CREATION_TIME = 1733300000000


def credentials_on_databricks(role_arn: str = ROLE_ARN) -> Credential:
    return Credential(
        credentials_id=CREDENTIALS_ID,
        credentials_name="my-credentials",
        aws_credentials=AwsCredentials(sts_role=StsRole(role_arn=role_arn)),
        creation_time=CREATION_TIME,
        account_id=ACCOUNT_ID,
    )


def test_create_credentials(databricks_accounts_api):
    databricks_accounts_api.get(CREDENTIALS_URL, json=[])
    databricks_accounts_api.post(
        CREDENTIALS_URL,
        match=[
            matchers.json_params_matcher(
                {"credentials_name": "my-credentials", "aws_credentials": {"sts_role": {"role_arn": ROLE_ARN}}}
            )
        ],
        json=credentials_on_databricks().as_dict(),
    )
    # create waits until the credentials are readable, here they are found on the first read
    databricks_accounts_api.get(f"{CREDENTIALS_URL}/{CREDENTIALS_ID}", json=credentials_on_databricks().as_dict())

    response = create_or_update_credentials(credentials_properties())

    assert response == CredentialsResponse(
        physical_resource_id=CREDENTIALS_ID,
        credentials_name="my-credentials",
        credentials_id=CREDENTIALS_ID,
        role_arn=ROLE_ARN,
        creation_time=CREATION_TIME,
    )


def test_create_credentials_waits_until_credentials_are_readable(databricks_accounts_api, patched_sleep):
    databricks_accounts_api.get(CREDENTIALS_URL, json=[])
    databricks_accounts_api.post(CREDENTIALS_URL, json=credentials_on_databricks().as_dict())
    # the first read happens before Databricks makes the credentials visible, the second one finds them
    databricks_accounts_api.get(
        f"{CREDENTIALS_URL}/{CREDENTIALS_ID}",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Credentials do not exist"},
    )
    databricks_accounts_api.get(f"{CREDENTIALS_URL}/{CREDENTIALS_ID}", json=credentials_on_databricks().as_dict())

    create_or_update_credentials(credentials_properties())

    patched_sleep.assert_called_once()


def test_existing_credentials_with_the_same_name_are_returned(databricks_accounts_api):
    # credentials are looked up by name: no POST is registered, so creating them again would fail the test
    databricks_accounts_api.get(CREDENTIALS_URL, json=[credentials_on_databricks().as_dict()])

    response = create_or_update_credentials(credentials_properties())

    assert response == CredentialsResponse(
        physical_resource_id=CREDENTIALS_ID,
        credentials_name="my-credentials",
        credentials_id=CREDENTIALS_ID,
        role_arn=ROLE_ARN,
        creation_time=CREATION_TIME,
    )


def test_role_arn_of_existing_credentials_cannot_be_changed(databricks_accounts_api):
    databricks_accounts_api.get(CREDENTIALS_URL, json=[credentials_on_databricks().as_dict()])

    with pytest.raises(AttributeError):
        create_or_update_credentials(credentials_properties(role_arn="arn:aws:iam::123456789012:role/another-role"))


def test_delete_credentials(databricks_accounts_api):
    databricks_accounts_api.get(f"{CREDENTIALS_URL}/{CREDENTIALS_ID}", json=credentials_on_databricks().as_dict())
    databricks_accounts_api.delete(f"{CREDENTIALS_URL}/{CREDENTIALS_ID}", json={})

    response = delete_credentials(CREDENTIALS_ID)

    assert response == CnfResponse(physical_resource_id=CREDENTIALS_ID)
