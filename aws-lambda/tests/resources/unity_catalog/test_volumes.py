import pytest
from responses import matchers

from databricks_cdk.resources.unity_catalog.volumes import (
    VolumeCreationError,
    VolumeResponse,
    create_or_update_volume,
    delete_volume,
)
from databricks_cdk.utils import CnfResponse
from tests.factories import VolumeInfoFactory
from tests.helpers import WORKSPACE_URL, volume_properties

VOLUMES_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/volumes"


def test_create_volume(databricks_workspace_api):
    created = VolumeInfoFactory.build(volume_id="new-volume-id", full_name="main.default.my_volume")
    databricks_workspace_api.post(
        VOLUMES_URL,
        match=[
            matchers.json_params_matcher(
                {
                    "catalog_name": "main",
                    "schema_name": "default",
                    "name": "my_volume",
                    "volume_type": "MANAGED",
                    "comment": "some comment",
                }
            )
        ],
        json=created.as_dict(),
    )
    # create waits until the volume is readable, here it is found on the first read
    databricks_workspace_api.get(f"{VOLUMES_URL}/main.default.my_volume", json=created.as_dict())

    response = create_or_update_volume(volume_properties(), physical_resource_id=None)

    assert response == VolumeResponse(name="my_volume", physical_resource_id="new-volume-id")


def test_create_volume_waits_until_volume_is_readable(databricks_workspace_api, patched_sleep):
    created = VolumeInfoFactory.build(volume_id="new-volume-id", full_name="main.default.my_volume")
    databricks_workspace_api.post(VOLUMES_URL, json=created.as_dict())

    # the first read happens before Databricks makes the volume visible, the second one finds it
    databricks_workspace_api.get(
        f"{VOLUMES_URL}/main.default.my_volume",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Volume does not exist"},
    )
    databricks_workspace_api.get(f"{VOLUMES_URL}/main.default.my_volume", json=created.as_dict())

    response = create_or_update_volume(volume_properties(), physical_resource_id=None)

    assert response == VolumeResponse(name="my_volume", physical_resource_id="new-volume-id")
    patched_sleep.assert_called_once()


def test_create_volume_without_id_in_response(databricks_workspace_api):
    databricks_workspace_api.post(VOLUMES_URL, json=VolumeInfoFactory.build(volume_id=None).as_dict())

    with pytest.raises(VolumeCreationError):
        create_or_update_volume(volume_properties(), physical_resource_id=None)


def test_update_volume(databricks_workspace_api):
    other = VolumeInfoFactory.build(volume_id="other-volume-id")
    existing = VolumeInfoFactory.build(volume_id="existing-volume-id", full_name="main.default.my_old_volume")
    databricks_workspace_api.get(
        VOLUMES_URL,
        match=[matchers.query_param_matcher({"catalog_name": "main", "schema_name": "default"})],
        json={"volumes": [other.as_dict(), existing.as_dict()]},
    )
    databricks_workspace_api.patch(
        f"{VOLUMES_URL}/main.default.my_old_volume",
        match=[matchers.json_params_matcher({"new_name": "my_volume", "comment": "some comment"})],
        json=existing.as_dict(),
    )

    response = create_or_update_volume(volume_properties(), physical_resource_id="existing-volume-id")

    assert response == VolumeResponse(name="my_volume", physical_resource_id="existing-volume-id")


def test_update_volume_not_found(databricks_workspace_api):
    other = VolumeInfoFactory.build(volume_id="other-volume-id")
    databricks_workspace_api.get(VOLUMES_URL, json={"volumes": [other.as_dict()]})

    with pytest.raises(VolumeCreationError):
        create_or_update_volume(volume_properties(), physical_resource_id="existing-volume-id")


def test_delete_volume(databricks_workspace_api):
    databricks_workspace_api.delete(f"{VOLUMES_URL}/main.default.my_volume", json={})

    response = delete_volume(volume_properties(), physical_resource_id="existing-volume-id")

    assert response == CnfResponse(physical_resource_id="existing-volume-id")


def test_delete_volume_already_removed(databricks_workspace_api):
    databricks_workspace_api.delete(
        f"{VOLUMES_URL}/main.default.my_volume",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Volume does not exist"},
    )

    response = delete_volume(volume_properties(), physical_resource_id="existing-volume-id")

    assert response == CnfResponse(physical_resource_id="existing-volume-id")
