from databricks.sdk.service import sql
from databricks.sdk.service.catalog import PrivilegeAssignment, VolumeInfo
from databricks.sdk.service.compute import GetInstancePool, Policy
from polyfactory.factories import DataclassFactory

from databricks_cdk.resources.cluster_policies.cluster_policy import (
    ClusterPolicy,
    ClusterPolicyProperties,
    PolicyElement,
)
from databricks_cdk.resources.instance_pools.instance_pools import InstancePool, InstancePoolProperties
from databricks_cdk.resources.permissions import experiment_permissions, registered_model_permissions
from databricks_cdk.resources.permissions.cluster_permissions import ClusterPermissionsProperties
from databricks_cdk.resources.permissions.cluster_policy_permissions import ClusterPolicyPermissionsProperties
from databricks_cdk.resources.permissions.job_permissions import JobPermissionsProperties
from databricks_cdk.resources.permissions.models import (
    GroupPermission,
    ServicePrincipal,
    ServicePrincipalPermission,
    UserPermission,
)
from databricks_cdk.resources.permissions.sql_warehouse_permissions import SQLWarehousePermissionsProperties
from databricks_cdk.resources.permissions.volume_permissions import VolumePermissionsProperties
from databricks_cdk.resources.sql_warehouses.sql_warehouses import SQLWarehouse, SQLWarehouseProperties
from databricks_cdk.resources.unity_catalog.volumes import Volume, VolumeProperties
from tests.conftest import WORKSPACE_URL


class GetInstancePoolFactory(DataclassFactory[GetInstancePool]):
    __check_model__ = True
    __random_seed__ = 1


class VolumeInfoFactory(DataclassFactory[VolumeInfo]):
    __check_model__ = True
    __random_seed__ = 1


class PolicyFactory(DataclassFactory[Policy]):
    __check_model__ = True
    __random_seed__ = 1


class EndpointInfoFactory(DataclassFactory[sql.EndpointInfo]):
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


def cluster_policy_properties(name: str = "my-policy") -> ClusterPolicyProperties:
    return ClusterPolicyProperties(
        workspace_url=WORKSPACE_URL,
        cluster_policy=ClusterPolicy(
            name=name,
            description="some description",
            definition={
                "autotermination_minutes": PolicyElement(type="range", maxValue=120, defaultValue=60),
                "spark_version": PolicyElement(type="fixed", value="auto:latest-lts", hidden=True),
            },
        ),
    )


def cluster_permissions_properties() -> ClusterPermissionsProperties:
    return ClusterPermissionsProperties(
        workspace_url=WORKSPACE_URL,
        cluster_id="0123-456789-abcdefgh",
        access_control_list=[
            GroupPermission(group_name="data-engineers", permission_level="CAN_RESTART"),
            ServicePrincipalPermission(
                service_principal_name="deploy-service-principal", permission_level="CAN_MANAGE"
            ),
        ],
    )


def cluster_policy_permissions_properties() -> ClusterPolicyPermissionsProperties:
    return ClusterPolicyPermissionsProperties(
        workspace_url=WORKSPACE_URL,
        cluster_policy_id="D0F3B2A4C6E81234",
        access_control_list=[
            UserPermission(user_name="someone@example.com", permission_level="CAN_USE"),
            GroupPermission(group_name="data-engineers", permission_level="CAN_USE"),
        ],
    )


def experiment_permissions_properties() -> experiment_permissions.ExperimentPermissionProperties:
    level = experiment_permissions.ExperimentPermission
    return experiment_permissions.ExperimentPermissionProperties(
        workspace_url=WORKSPACE_URL,
        experiment_id="1234567890",
        access_control_list=[
            experiment_permissions.UserPermission(user_name="someone@example.com", permission_level=level.CAN_EDIT),
            experiment_permissions.ServicePrincipalPermission(
                service_principal_name="deploy-service-principal", permission_level=level.CAN_MANAGE
            ),
            experiment_permissions.GroupPermission(group_name="data-scientists", permission_level=level.CAN_READ),
        ],
    )


def job_permissions_properties() -> JobPermissionsProperties:
    return JobPermissionsProperties(
        workspace_url=WORKSPACE_URL,
        job_id="123456789",
        access_control_list=[UserPermission(user_name="someone@example.com", permission_level="CAN_MANAGE_RUN")],
        owner=ServicePrincipal(service_principal_name="deploy-service-principal"),
    )


def registered_model_permissions_properties() -> (
    registered_model_permissions.RegisteredModelPermissionPermissionProperties
):
    level = registered_model_permissions.RegisteredModelPermission
    return registered_model_permissions.RegisteredModelPermissionPermissionProperties(
        workspace_url=WORKSPACE_URL,
        registered_model_id="0f3c9a2b7d1e4f5a8b6c3d2e1f0a9b8c",
        access_control_list=[
            registered_model_permissions.UserPermission(
                user_name="someone@example.com", permission_level=level.CAN_EDIT
            ),
            registered_model_permissions.ServicePrincipalPermission(
                service_principal_name="deploy-service-principal", permission_level=level.CAN_MANAGE
            ),
            registered_model_permissions.GroupPermission(
                group_name="data-scientists", permission_level=level.CAN_MANAGE_STAGING_VERSIONS
            ),
        ],
    )


def sql_warehouse_permissions_properties() -> SQLWarehousePermissionsProperties:
    return SQLWarehousePermissionsProperties(
        workspace_url=WORKSPACE_URL,
        endpoint_id="d1184e5b9f6c2a3e",
        access_control_list=[
            GroupPermission(group_name="data-analysts", permission_level="CAN_USE"),
            ServicePrincipalPermission(
                service_principal_name="deploy-service-principal", permission_level="CAN_MANAGE"
            ),
        ],
    )


def volume_permissions_properties(*privilege_assignments: PrivilegeAssignment) -> VolumePermissionsProperties:
    return VolumePermissionsProperties(
        workspace_url=WORKSPACE_URL,
        volume_name="main.default.my_volume",
        privilege_assignments=list(privilege_assignments),
    )


def sql_warehouse_properties(cluster_size: str = "Small") -> SQLWarehouseProperties:
    return SQLWarehouseProperties(
        workspace_url=WORKSPACE_URL,
        warehouse=SQLWarehouse(name="my-warehouse", cluster_size=cluster_size, max_num_clusters=1),
    )
