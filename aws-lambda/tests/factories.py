from databricks.sdk.service.catalog import VolumeInfo
from databricks.sdk.service.compute import GetInstancePool
from polyfactory.factories import DataclassFactory


class GetInstancePoolFactory(DataclassFactory[GetInstancePool]):
    __check_model__ = True
    __random_seed__ = 1


class VolumeInfoFactory(DataclassFactory[VolumeInfo]):
    __check_model__ = True
    __random_seed__ = 1
