from databricks.sdk.service.catalog import VolumeInfo
from databricks.sdk.service.compute import GetInstancePool
from polyfactory.factories import DataclassFactory

from databricks_cdk.resources.instance_pools.instance_pools import InstancePool, InstancePoolProperties
from databricks_cdk.resources.unity_catalog.volumes import Volume, VolumeProperties
from tests.conftest import WORKSPACE_URL


class GetInstancePoolFactory(DataclassFactory[GetInstancePool]):
    __check_model__ = True
    __random_seed__ = 1


class VolumeInfoFactory(DataclassFactory[VolumeInfo]):
    __check_model__ = True
    __random_seed__ = 1


def instance_pool_properties(instance_pool_name: str = "my-pool") -> InstancePoolProperties:
    return InstancePoolProperties(
        workspace_url=WORKSPACE_URL,
        instance_pool=InstancePool(
            instance_pool_name=instance_pool_name,
            node_type_id="i3.xlarge",
            preloaded_spark_versions=["17.3.x-scala2.13"],
        ),
    )


def volume_properties() -> VolumeProperties:
    return VolumeProperties(
        workspace_url=WORKSPACE_URL,
        volume=Volume(catalog_name="main", schema_name="default", name="my_volume", comment="some comment"),
    )
