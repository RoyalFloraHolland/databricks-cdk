from responses import matchers

from databricks_cdk.resources.instance_pools.instance_pools import (
    DockerBasicAuth,
    InstancePoolResponse,
    create_or_update_instance_pool,
    delete_instance_pool,
    get_instance_pool_by_id,
    get_instance_pools_url,
)
from databricks_cdk.utils import CnfResponse
from tests.factories import GetInstancePoolFactory
from tests.helpers import WORKSPACE_URL, instance_pool_properties

INSTANCE_POOLS_URL = f"{WORKSPACE_URL}/api/2.0/instance-pools"


def test_get_instance_pools_url():
    assert get_instance_pools_url(WORKSPACE_URL) == INSTANCE_POOLS_URL


def test_get_instance_pool_by_id(databricks_accounts_api):
    existing = GetInstancePoolFactory.build()
    databricks_accounts_api.get(
        f"{INSTANCE_POOLS_URL}/get",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json=existing.as_dict(),
    )

    instance_pool = get_instance_pool_by_id(existing.instance_pool_id, WORKSPACE_URL)

    assert instance_pool == existing.as_dict()


def test_create_instance_pool(databricks_accounts_api):
    databricks_accounts_api.post(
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


def test_update_instance_pool(databricks_accounts_api):
    existing = GetInstancePoolFactory.build(instance_pool_name="my-old-pool")
    databricks_accounts_api.get(
        f"{INSTANCE_POOLS_URL}/get",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json=existing.as_dict(),
    )
    databricks_accounts_api.post(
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


def test_delete_instance_pool(databricks_accounts_api):
    existing = GetInstancePoolFactory.build()
    databricks_accounts_api.get(
        f"{INSTANCE_POOLS_URL}/get",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json=existing.as_dict(),
    )
    databricks_accounts_api.post(
        f"{INSTANCE_POOLS_URL}/delete",
        match=[matchers.json_params_matcher({"instance_pool_id": existing.instance_pool_id})],
        json={},
    )

    response = delete_instance_pool(instance_pool_properties(), physical_resource_id=existing.instance_pool_id)

    assert response == CnfResponse(physical_resource_id=existing.instance_pool_id)


def test_docker_basic_auth_masks_password():
    dba = DockerBasicAuth(username="test", password="test123")

    # masked in logs
    assert str(dba) == "username='test' password=SecretStr('**********')"

    # plain when rendered to the http request body
    assert dba.model_dump() == {"username": "test", "password": "test123"}
