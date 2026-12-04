from databricks.sdk.service import iam
from databricks.sdk.service.catalog import PrivilegeAssignment
from databricks.sdk.service.ml import ModelTag

from databricks_cdk.resources.account.credentials import CredentialsProperties
from databricks_cdk.resources.cluster_policies.cluster_policy import (
    ClusterPolicy,
    ClusterPolicyProperties,
    PolicyElement,
)
from databricks_cdk.resources.instance_pools.instance_pools import InstancePool, InstancePoolProperties
from databricks_cdk.resources.mlflow.experiment import ExperimentProperties
from databricks_cdk.resources.mlflow.registered_model import RegisteredModelProperties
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
from databricks_cdk.resources.service_principals.service_principal import ServicePrincipalProperties
from databricks_cdk.resources.service_principals.service_principal_secrets import ServicePrincipalSecretsProperties
from databricks_cdk.resources.serving.serving_endpoints import EndpointTag, ServingEndpointProperties
from databricks_cdk.resources.sql_warehouses.sql_warehouses import SQLWarehouse, SQLWarehouseProperties
from databricks_cdk.resources.tokens.token import TokenProperties
from databricks_cdk.resources.unity_catalog.external_storage import ExternalLocation, ExternalLocationProperties
from databricks_cdk.resources.unity_catalog.registered_models import (
    RegisteredModelTag,
    UnityCatalogRegisteredModel,
    UnityCatalogRegisteredModelProperties,
)
from databricks_cdk.resources.unity_catalog.storage_credentials import (
    AwsIamRole,
    StorageCredentialAws,
    StorageCredentialsProperties,
)
from databricks_cdk.resources.unity_catalog.volumes import Volume, VolumeProperties

WORKSPACE_URL = "https://dbc-test.cloud.databricks.com"
ACCOUNT_ID = "00000000-0000-0000-0000-000000000001"  # Databricks account id (a UUID), not the AWS account id
# the service principal returned by factories.service_principal_on_databricks
SERVICE_PRINCIPAL_ID = "1234567890123456"
APPLICATION_ID = "5f2c8a1e-3b4d-4e6f-9a7b-8c0d1e2f3a4b"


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


def service_principal_properties(
    display_name: str = "deploy-service-principal",
    id: str | None = None,
    application_id: str | None = None,
) -> ServicePrincipalProperties:
    return ServicePrincipalProperties(
        workspace_url=WORKSPACE_URL,
        service_principal=iam.ServicePrincipal(
            active=True, display_name=display_name, id=id, application_id=application_id
        ),
    )


def token_properties(comment: str = "deploy token") -> TokenProperties:
    return TokenProperties(
        workspace_url=WORKSPACE_URL, token_name="deploy-token", comment=comment, lifetime_seconds=7776000
    )


def credentials_properties(
    role_arn: str = "arn:aws:iam::123456789012:role/databricks-cross-account",
) -> CredentialsProperties:
    return CredentialsProperties(credentials_name="my-credentials", role_arn=role_arn)


def experiment_properties(name: str = "/Shared/my-experiment", description: str | None = None) -> ExperimentProperties:
    return ExperimentProperties(workspace_url=WORKSPACE_URL, name=name, description=description)


def mlflow_registered_model_properties(description: str = "my description") -> RegisteredModelProperties:
    return RegisteredModelProperties(
        workspace_url=WORKSPACE_URL,
        name="my-model",
        description=description,
        tags=[ModelTag(key="team", value="data-science")],
    )


def unity_catalog_registered_model_properties(
    name: str = "my_model",
    comment: str | None = "my comment",
    tags: list[RegisteredModelTag] | None = None,
    adopt_existing: bool = False,
) -> UnityCatalogRegisteredModelProperties:
    return UnityCatalogRegisteredModelProperties(
        workspace_url=WORKSPACE_URL,
        registered_model=UnityCatalogRegisteredModel(
            catalog_name="main", schema_name="default", name=name, comment=comment, tags=tags
        ),
        adopt_existing=adopt_existing,
    )


def external_location_properties(url: str = "s3://my-bucket/my-prefix") -> ExternalLocationProperties:
    return ExternalLocationProperties(
        workspace_url=WORKSPACE_URL,
        external_location=ExternalLocation(name="my-location", url=url, credential_name="my-credential"),
    )


def storage_credential_properties(
    role_arn: str = "arn:aws:iam::123456789012:role/unity-catalog-access",
) -> StorageCredentialsProperties:
    return StorageCredentialsProperties(
        workspace_url=WORKSPACE_URL,
        storage_credential=StorageCredentialAws(name="my-credential", aws_iam_role=AwsIamRole(role_arn=role_arn)),
    )


def serving_endpoint_properties(
    tags: list[EndpointTag] | None = None, adopt_existing: bool = False, **served_entity
) -> ServingEndpointProperties:
    """Serves main.default.my_model through its champion alias, unless served_entity says otherwise"""
    entity = {"entity_name": "main.default.my_model", "alias": "champion", **served_entity}
    return ServingEndpointProperties(
        workspace_url=WORKSPACE_URL,
        name="my-endpoint",
        served_entity=entity,
        tags=tags,
        adopt_existing=adopt_existing,
    )


def service_principal_secrets_properties() -> ServicePrincipalSecretsProperties:
    return ServicePrincipalSecretsProperties(service_principal_id=int(SERVICE_PRINCIPAL_ID))
