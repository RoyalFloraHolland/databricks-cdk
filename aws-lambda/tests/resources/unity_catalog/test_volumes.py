import pytest
from responses import matchers

from databricks_cdk.resources.unity_catalog.volumes import (
    Volume,
    VolumeCreationError,
    VolumeProperties,
    VolumeResponse,
    create_or_update_volume,
    delete_volume,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import VolumeInfoFactory

VOLUMES_URL = f"{WORKSPACE_URL}/api/2.1/unity-catalog/volumes"


def volume_properties() -> VolumeProperties:
    return VolumeProperties(
        workspace_url=WORKSPACE_URL,
        volume=Volume(catalog_name="main", schema_name="default", name="my_volume", comment="some comment"),
    )


def test_create_volume(workspace_auth):
    created = VolumeInfoFactory.build(volume_id="new-volume-id", full_name="main.default.my_volume")
    workspace_auth.post(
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
    # create_volume waits until the new volume can be read
    workspace_auth.get(f"{VOLUMES_URL}/main.default.my_volume", json=created.as_dict())

    response = create_or_update_volume(volume_properties(), physical_resource_id=None)

    assert response == VolumeResponse(name="my_volume", physical_resource_id="new-volume-id")


def test_create_volume_waits_until_volume_is_readable(workspace_auth, patched_sleep):
    created = VolumeInfoFactory.build(volume_id="new-volume-id", full_name="main.default.my_volume")
    workspace_auth.post(VOLUMES_URL, json=created.as_dict())

    # the first read happens before Databricks makes the volume visible, the second one finds it
    workspace_auth.get(
        f"{VOLUMES_URL}/main.default.my_volume",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Volume does not exist"},
    )
    workspace_auth.get(f"{VOLUMES_URL}/main.default.my_volume", json=created.as_dict())

    response = create_or_update_volume(volume_properties(), physical_resource_id=None)

    assert response == VolumeResponse(name="my_volume", physical_resource_id="new-volume-id")
    patched_sleep.assert_called_once()


def test_create_volume_without_id_in_response(workspace_auth):
    workspace_auth.post(VOLUMES_URL, json=VolumeInfoFactory.build(volume_id=None).as_dict())

    with pytest.raises(VolumeCreationError):
        create_or_update_volume(volume_properties(), physical_resource_id=None)


def test_update_volume(workspace_auth):
    other = VolumeInfoFactory.build(volume_id="other-volume-id")
    existing = VolumeInfoFactory.build(volume_id="existing-volume-id", full_name="main.default.my_old_volume")
    workspace_auth.get(
        VOLUMES_URL,
        match=[matchers.query_param_matcher({"catalog_name": "main", "schema_name": "default"})],
        json={"volumes": [other.as_dict(), existing.as_dict()]},
    )
    workspace_auth.patch(
        f"{VOLUMES_URL}/main.default.my_old_volume",
        match=[matchers.json_params_matcher({"new_name": "my_volume", "comment": "some comment"})],
        json=existing.as_dict(),
    )

    response = create_or_update_volume(volume_properties(), physical_resource_id="existing-volume-id")

    assert response == VolumeResponse(name="my_volume", physical_resource_id="existing-volume-id")


def test_update_volume_not_found(workspace_auth):
    other = VolumeInfoFactory.build(volume_id="other-volume-id")
    workspace_auth.get(VOLUMES_URL, json={"volumes": [other.as_dict()]})

    with pytest.raises(VolumeCreationError):
        create_or_update_volume(volume_properties(), physical_resource_id="existing-volume-id")


def test_delete_volume(workspace_auth):
    workspace_auth.delete(f"{VOLUMES_URL}/main.default.my_volume", json={})

    response = delete_volume(volume_properties(), physical_resource_id="existing-volume-id")

    assert response == CnfResponse(physical_resource_id="existing-volume-id")


def test_delete_volume_already_removed(workspace_auth):
    workspace_auth.delete(
        f"{VOLUMES_URL}/main.default.my_volume",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Volume does not exist"},
    )

    response = delete_volume(volume_properties(), physical_resource_id="existing-volume-id")

    assert response == CnfResponse(physical_resource_id="existing-volume-id")
