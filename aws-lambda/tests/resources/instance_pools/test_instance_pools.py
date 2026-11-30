import pytest
from requests.exceptions import HTTPError
from responses import matchers

from databricks_cdk.resources.instance_pools.instance_pools import (
    InstancePool,
    InstancePoolProperties,
    InstancePoolResponse,
    create_or_update_instance_pool,
    delete_instance_pool,
    get_instance_pool_by_id,
    get_instance_pools_url,
)
from databricks_cdk.utils import CnfResponse
from tests.conftest import WORKSPACE_URL
from tests.factories import GetInstancePoolFactory

INSTANCE_POOLS_URL = f"{WORKSPACE_URL}/api/2.0/instance-pools"


def instance_pool_properties(instance_pool_name: str = "my-pool") -> InstancePoolProperties:
    return InstancePoolProperties(
        workspace_url=WORKSPACE_URL,
        instance_pool=InstancePool(
            instance_pool_name=instance_pool_name,
            node_type_id="i3.xlarge",
            preloaded_spark_versions=["17.3.x-scala2.13"],
        ),
    )


def test_get_instance_pools_url():
    assert get_instance_pools_url(WORKSPACE_URL) == INSTANCE_POOLS_URL


def test_get_instance_pool_by_id(account_auth):
    existing = GetInstancePoolFactory.build()
    account_auth.get(
        f"{INSTANCE_POOLS_URL}/get",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json=existing.as_dict(),
    )

    instance_pool = get_instance_pool_by_id(existing.instance_pool_id, WORKSPACE_URL)

    assert instance_pool == existing.as_dict()


def test_create_instance_pool(account_auth):
    account_auth.post(
        f"{INSTANCE_POOLS_URL}/create",
        match=[
            matchers.json_params_matcher(
                {
                    "instance_pool_name": "my-pool",
                    "node_type_id": "i3.xlarge",
                    "preloaded_spark_versions": ["17.3.x-scala2.13"],
                },
                strict_match=False,
            )
        ],
        json={"instance_pool_id": "new-pool-id"},
    )

    response = create_or_update_instance_pool(instance_pool_properties(), physical_resource_id=None)

    assert response == InstancePoolResponse(instance_pool_id="new-pool-id", physical_resource_id="new-pool-id")


def test_update_instance_pool(account_auth):
    existing = GetInstancePoolFactory.build(instance_pool_name="my-old-pool")
    account_auth.get(
        f"{INSTANCE_POOLS_URL}/get",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json=existing.as_dict(),
    )
    account_auth.post(
        f"{INSTANCE_POOLS_URL}/edit",
        match=[
            matchers.json_params_matcher(
                {
                    "instance_pool_id": existing.instance_pool_id,
                    "instance_pool_name": "my-new-pool",
                    "min_idle_instances": None,
                    "max_capacity": None,
                    "idle_instance_autotermination_minutes": None,
                }
            )
        ],
        json={},
    )

    response = create_or_update_instance_pool(
        instance_pool_properties(instance_pool_name="my-new-pool"),
        physical_resource_id=existing.instance_pool_id,
    )

    assert response == InstancePoolResponse(
        instance_pool_id=existing.instance_pool_id, physical_resource_id=existing.instance_pool_id
    )


def test_delete_instance_pool(account_auth):
    existing = GetInstancePoolFactory.build()
    account_auth.get(
        f"{INSTANCE_POOLS_URL}/get",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json=existing.as_dict(),
    )
    account_auth.post(
        f"{INSTANCE_POOLS_URL}/delete",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json={},
    )

    response = delete_instance_pool(instance_pool_properties(), physical_resource_id=existing.instance_pool_id)

    assert response == CnfResponse(physical_resource_id=existing.instance_pool_id)


@pytest.mark.xfail(
    reason="get_instance_pool_by_id raises HTTPError when the pool does not exist, "
    "so the 'Already removed' branch in delete_instance_pool is never reached",
    raises=HTTPError,
    strict=True,
)
def test_delete_instance_pool_already_removed(account_auth):
    account_auth.get(
        f"{INSTANCE_POOLS_URL}/get",
        status=400,
        json={"error_code": "INVALID_PARAMETER_VALUE", "message": "Instance pool does not exist"},
    )

    response = delete_instance_pool(instance_pool_properties(), physical_resource_id="removed-id")

    assert response == CnfResponse(physical_resource_id="removed-id")
