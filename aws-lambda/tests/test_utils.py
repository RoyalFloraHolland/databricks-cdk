from unittest.mock import MagicMock

import pytest
from databricks.sdk.core import Config
from requests.exceptions import HTTPError
from responses import matchers

from databricks_cdk.utils import (
    ResourceNotReadyError,
    _do_request,
    delete_request,
    get_account_client,
    get_account_id,
    get_client_id,
    get_client_secret,
    get_request,
    get_workspace_client,
    matches_current,
    patch_request,
    post_request,
    put_request,
    wait_until_found,
    wait_until_ready,
)
from tests.helpers import ACCOUNT_ID, WORKSPACE_URL

JOBS_URL = f"{WORKSPACE_URL}/api/2.1/jobs/get"
RATE_LIMITED = {"error_code": "REQUEST_LIMIT_EXCEEDED", "message": "Too many requests"}


@pytest.fixture
def no_retry_wait(monkeypatch):
    """The request helpers retry rate limited requests with exponential backoff, don't wait for it in tests"""
    monkeypatch.setattr(_do_request.retry, "sleep", lambda seconds: None)


@pytest.mark.parametrize(
    ("helper", "method"),
    [
        (get_request, "GET"),
        (post_request, "POST"),
        (put_request, "PUT"),
        (patch_request, "PATCH"),
        (delete_request, "DELETE"),
    ],
)
def test_request_helpers_send_authenticated_json(databricks_accounts_api, helper, method):
    request = databricks_accounts_api.add(
        method,
        JOBS_URL,
        match=[
            matchers.json_params_matcher({"job_id": 123}),
            matchers.query_param_matcher({"expand": "true"}),
        ],
        json={"job_id": 123},
    )

    result = helper(JOBS_URL, body={"job_id": 123}, params={"expand": "true"})

    assert result == {"job_id": 123}
    # the helpers authenticate with an account level OAuth token
    assert request.calls[0].request.headers["Authorization"] == "Bearer fake-account-token"


def test_rate_limited_requests_are_retried(databricks_accounts_api, no_retry_wait):
    # responses answers in the order the requests are registered: twice rate limited, then the job
    databricks_accounts_api.get(JOBS_URL, status=429, json=RATE_LIMITED)
    databricks_accounts_api.get(JOBS_URL, status=429, json=RATE_LIMITED)
    databricks_accounts_api.get(JOBS_URL, json={"job_id": 123})

    assert get_request(JOBS_URL) == {"job_id": 123}


def test_rate_limited_requests_give_up_after_five_attempts(databricks_accounts_api, no_retry_wait):
    # a single registration answers every attempt
    rate_limited = databricks_accounts_api.get(JOBS_URL, status=429, json=RATE_LIMITED)

    with pytest.raises(HTTPError):
        get_request(JOBS_URL)

    assert rate_limited.call_count == 5


def test_other_http_errors_are_not_retried(databricks_accounts_api):
    not_found = databricks_accounts_api.get(
        JOBS_URL, status=404, json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Job does not exist"}
    )

    with pytest.raises(HTTPError):
        get_request(JOBS_URL)

    assert not_found.call_count == 1


def test_credentials_are_read_from_ssm(ssm_params):
    assert get_client_id() == "some-client-id"
    assert get_client_secret() == "some-client-secret"
    assert get_account_id() == ACCOUNT_ID


def test_get_workspace_client_authenticates_with_the_ssm_credentials(databricks_workspace_api):
    workspace_client = get_workspace_client(WORKSPACE_URL)

    assert workspace_client.config.host == WORKSPACE_URL
    assert workspace_client.config.authenticate() == {"Authorization": "Bearer fake-workspace-token"}


def test_get_workspace_client_uses_the_given_config(databricks_api):
    # a personal access token needs no OAuth calls, only the host discovery
    databricks_api.get(
        f"{WORKSPACE_URL}/.well-known/databricks-config",
        json={"oidc_endpoint": f"{WORKSPACE_URL}/oidc", "workspace_id": "123"},
    )
    config = Config(host=WORKSPACE_URL, token="dapi-fake-personal-access-token")

    workspace_client = get_workspace_client("https://ignored.cloud.databricks.com", config=config)

    assert workspace_client.config.authenticate() == {"Authorization": "Bearer dapi-fake-personal-access-token"}


def test_get_account_client_authenticates_with_the_ssm_credentials(databricks_accounts_api):
    account_client = get_account_client()

    assert account_client.config.account_id == ACCOUNT_ID
    assert account_client.config.authenticate() == {"Authorization": "Bearer fake-account-token"}


def test_wait_until_ready_returns_when_ready(patched_sleep):
    check_fn = MagicMock(side_effect=[ResourceNotReadyError("pending"), ResourceNotReadyError("pending"), "ready"])

    assert wait_until_ready(check_fn, "test resource") == "ready"

    assert check_fn.call_count == 3
    # exponential backoff between the checks
    assert [c.args[0] for c in patched_sleep.call_args_list] == [2, 3]


def test_wait_until_ready_no_sleep_when_ready_immediately(patched_sleep):
    assert wait_until_ready(lambda: "ready", "test resource") == "ready"

    patched_sleep.assert_not_called()


def test_wait_until_ready_backoff_capped(patched_sleep):
    check_fn = MagicMock(side_effect=[ResourceNotReadyError("pending")] * 10 + ["ready"])

    wait_until_ready(check_fn, "test resource", timeout_seconds=1000, max_delay=10)

    assert max(c.args[0] for c in patched_sleep.call_args_list) == 10


def test_wait_until_ready_timeout(patched_sleep):
    check_fn = MagicMock(side_effect=ResourceNotReadyError("pending"))

    with pytest.raises(TimeoutError, match="test resource was not ready within 60s: pending"):
        wait_until_ready(check_fn, "test resource", timeout_seconds=60)

    # never sleeps past the deadline
    assert sum(c.args[0] for c in patched_sleep.call_args_list) == 60


def test_wait_until_ready_other_errors_are_raised(patched_sleep):
    check_fn = MagicMock(side_effect=ValueError("broken"))

    with pytest.raises(ValueError, match="broken"):
        wait_until_ready(check_fn, "test resource")

    assert check_fn.call_count == 1
    patched_sleep.assert_not_called()


def test_wait_until_found_timeout():
    get_fn = MagicMock(return_value=None)

    with pytest.raises(TimeoutError, match="test resource was not ready within 30s: not found"):
        wait_until_found(get_fn, "test resource", timeout_seconds=30)


def test_matches_current_ignores_fields_databricks_adds():
    desired = {"name": "credential", "comment": None, "aws_iam_role": {"role_arn": "arn"}}
    current = {"name": "credential", "id": "x", "aws_iam_role": {"role_arn": "arn", "external_id": "ext"}}

    assert matches_current(desired, current)


def test_matches_current_spots_a_changed_value():
    assert not matches_current({"aws_iam_role": {"role_arn": "new"}}, {"aws_iam_role": {"role_arn": "old"}})
    assert not matches_current({"comment": "set"}, {})
    assert not matches_current({"read_only": False}, {"read_only": True})
