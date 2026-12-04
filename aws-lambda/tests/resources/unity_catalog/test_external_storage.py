from typing import Any

from responses import matchers

from databricks_cdk.resources.unity_catalog.external_storage import (
    ExternalLocationResponse,
    create_or_update_external_location,
    delete_external_location,
)
from databricks_cdk.utils import CnfResponse
from tests.helpers import WORKSPACE_URL, external_location_properties

EXTERNAL_LOCATIONS_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/external-locations"
NOT_FOUND = {"error_code": "EXTERNAL_LOCATION_DOES_NOT_EXIST", "message": "External location does not exist"}


def external_location_on_databricks(url: str = "s3://my-bucket/my-prefix") -> dict[str, Any]:
    # Databricks adds fields the CDK properties don't set, like the credential id and the owner
    return {
        "name": "my-location",
        "url": url,
        "credential_name": "my-credential",
        "credential_id": "my-credential-id",
        "read_only": False,
        "owner": "someone@example.com",
    }


def test_create_external_location(databricks_accounts_api):
    databricks_accounts_api.get(f"{EXTERNAL_LOCATIONS_URL}/my-location", status=404, json=NOT_FOUND)
    databricks_accounts_api.post(
        EXTERNAL_LOCATIONS_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "name": "my-location",
                    "comment": None,
                    "url": "s3://my-bucket/my-prefix",
                    "credential_name": "my-credential",
                    "read_only": False,
                }
            )
        ],
        json=external_location_on_databricks(),
    )
    # create waits until the location is readable, here it is found on the first read
    databricks_accounts_api.get(f"{EXTERNAL_LOCATIONS_URL}/my-location", json=external_location_on_databricks())

    response = create_or_update_external_location(external_location_properties())

    assert response == ExternalLocationResponse(
        external_location_name="my-location", physical_resource_id="my-location"
    )


def test_unchanged_external_location_is_not_updated(databricks_accounts_api):
    # no PATCH is registered, so sending one would fail the test
    databricks_accounts_api.get(f"{EXTERNAL_LOCATIONS_URL}/my-location", json=external_location_on_databricks())

    response = create_or_update_external_location(external_location_properties())

    assert response.physical_resource_id == "my-location"


def test_changed_external_location_is_updated(databricks_accounts_api):
    databricks_accounts_api.get(
        f"{EXTERNAL_LOCATIONS_URL}/my-location", json=external_location_on_databricks(url="s3://my-bucket/old-prefix")
    )
    databricks_accounts_api.patch(
        f"{EXTERNAL_LOCATIONS_URL}/my-location",
        match=[matchers.json_params_matcher({"url": "s3://my-bucket/my-prefix"}, strict_match=False)],
        json=external_location_on_databricks(),
    )

    response = create_or_update_external_location(external_location_properties())

    assert response.physical_resource_id == "my-location"


def test_delete_external_location(databricks_accounts_api):
    databricks_accounts_api.get(f"{EXTERNAL_LOCATIONS_URL}/my-location", json=external_location_on_databricks())
    databricks_accounts_api.delete(f"{EXTERNAL_LOCATIONS_URL}/my-location", json={})

    response = delete_external_location(external_location_properties(), physical_resource_id="my-location")

    assert response == CnfResponse(physical_resource_id="my-location")


def test_delete_external_location_already_removed(databricks_accounts_api):
    # no DELETE is registered, so sending one would fail the test
    databricks_accounts_api.get(f"{EXTERNAL_LOCATIONS_URL}/my-location", status=404, json=NOT_FOUND)

    response = delete_external_location(external_location_properties(), physical_resource_id="my-location")

    assert response == CnfResponse(physical_resource_id="my-location")
