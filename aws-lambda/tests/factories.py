from databricks.sdk.service import iam, sql
from databricks.sdk.service.catalog import VolumeInfo
from databricks.sdk.service.compute import GetInstancePool, Policy
from polyfactory.factories import DataclassFactory

from tests.helpers import APPLICATION_ID, SERVICE_PRINCIPAL_ID


class GetInstancePoolFactory(DataclassFactory[GetInstancePool]):
    __check_model__ = True
    __random_seed__ = 1


class VolumeInfoFactory(DataclassFactory[VolumeInfo]):
    __check_model__ = True
    __random_seed__ = 1


class PolicyFactory(DataclassFactory[Policy]):
    __check_model__ = True
    __random_seed__ = 1


class ServicePrincipalFactory(DataclassFactory[iam.ServicePrincipal]):
    __check_model__ = True
    __random_seed__ = 1


class EndpointInfoFactory(DataclassFactory[sql.EndpointInfo]):
    __check_model__ = True
    __random_seed__ = 1


def service_principal_on_databricks(display_name: str = "deploy-service-principal") -> iam.ServicePrincipal:
    """The service principal as Databricks returns it"""
    return ServicePrincipalFactory.build(
        id=SERVICE_PRINCIPAL_ID, application_id=APPLICATION_ID, display_name=display_name
    )
