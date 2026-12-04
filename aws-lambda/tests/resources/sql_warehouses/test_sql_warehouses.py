from responses import matchers

from databricks_cdk.resources.sql_warehouses.sql_warehouses import (
    SQLWarehouseResponse,
    create_or_update_warehouse,
    delete_warehouse,
    get_warehouse_by_name,
)
from databricks_cdk.utils import CnfResponse
from tests.factories import EndpointInfoFactory
from tests.helpers import WORKSPACE_URL, sql_warehouse_properties

WAREHOUSES_URL = f"{WORKSPACE_URL}/api/2.0/sql/warehouses/"
WAREHOUSE_ID = "d1184e5b9f6c2a3e"


def test_get_warehouse_by_name(databricks_accounts_api):
    other = EndpointInfoFactory.build(id="a2c4e6f8b1d3f5a7", name="other-warehouse")
    existing = EndpointInfoFactory.build(id=WAREHOUSE_ID, name="my-warehouse")
    databricks_accounts_api.get(WAREHOUSES_URL, json={"warehouses": [other.as_dict(), existing.as_dict()]})

    warehouse = get_warehouse_by_name("my-warehouse", WORKSPACE_URL)

    assert warehouse == existing.as_dict()


def test_create_warehouse(databricks_accounts_api):
    # a workspace without warehouses returns an empty object
    databricks_accounts_api.get(WAREHOUSES_URL, json={})
    databricks_accounts_api.post(
        WAREHOUSES_URL,
        match=[
            matchers.json_params_matcher(
                {"name": "my-warehouse", "cluster_size": "Small", "max_num_clusters": 1}, strict_match=False
            )
        ],
        json={"id": WAREHOUSE_ID},
    )
    # create waits until the warehouse is readable, here it is found on the first read
    databricks_accounts_api.get(
        f"{WAREHOUSES_URL}{WAREHOUSE_ID}",
        json=EndpointInfoFactory.build(id=WAREHOUSE_ID, name="my-warehouse").as_dict(),
    )

    response = create_or_update_warehouse(sql_warehouse_properties(), physical_resource_id=None)

    assert response == SQLWarehouseResponse(id=WAREHOUSE_ID, physical_resource_id=WAREHOUSE_ID)


def test_create_warehouse_waits_until_warehouse_is_readable(databricks_accounts_api, patched_sleep):
    databricks_accounts_api.get(WAREHOUSES_URL, json={})
    databricks_accounts_api.post(WAREHOUSES_URL, json={"id": WAREHOUSE_ID})
    # the first read happens before Databricks makes the warehouse visible, the second one finds it
    databricks_accounts_api.get(
        f"{WAREHOUSES_URL}{WAREHOUSE_ID}",
        status=404,
        json={"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "Warehouse does not exist"},
    )
    databricks_accounts_api.get(
        f"{WAREHOUSES_URL}{WAREHOUSE_ID}",
        json=EndpointInfoFactory.build(id=WAREHOUSE_ID, name="my-warehouse").as_dict(),
    )

    create_or_update_warehouse(sql_warehouse_properties(), physical_resource_id=None)

    patched_sleep.assert_called_once()


def test_update_warehouse_found_by_name(databricks_accounts_api):
    existing = EndpointInfoFactory.build(id=WAREHOUSE_ID, name="my-warehouse", cluster_size="2X-Small")
    databricks_accounts_api.get(WAREHOUSES_URL, json={"warehouses": [existing.as_dict()]})
    databricks_accounts_api.post(
        f"{WAREHOUSES_URL}{WAREHOUSE_ID}/edit",
        match=[
            matchers.json_params_matcher(
                {"id": WAREHOUSE_ID, "name": "my-warehouse", "cluster_size": "Small", "max_num_clusters": 1},
                strict_match=False,
            )
        ],
        json={},
    )

    response = create_or_update_warehouse(
        sql_warehouse_properties(cluster_size="Small"), physical_resource_id=WAREHOUSE_ID
    )

    assert response == SQLWarehouseResponse(id=WAREHOUSE_ID, physical_resource_id=WAREHOUSE_ID)


def test_renamed_warehouse_is_created_again(databricks_accounts_api):
    # warehouses are looked up by name, so the physical resource id of the renamed one is not used
    renamed = EndpointInfoFactory.build(id=WAREHOUSE_ID, name="old-warehouse")
    databricks_accounts_api.get(WAREHOUSES_URL, json={"warehouses": [renamed.as_dict()]})
    databricks_accounts_api.post(
        WAREHOUSES_URL,
        match=[matchers.json_params_matcher({"name": "my-warehouse"}, strict_match=False)],
        json={"id": "a2c4e6f8b1d3f5a7"},
    )
    databricks_accounts_api.get(
        f"{WAREHOUSES_URL}a2c4e6f8b1d3f5a7",
        json=EndpointInfoFactory.build(id="a2c4e6f8b1d3f5a7", name="my-warehouse").as_dict(),
    )

    response = create_or_update_warehouse(sql_warehouse_properties(), physical_resource_id=WAREHOUSE_ID)

    assert response == SQLWarehouseResponse(id="a2c4e6f8b1d3f5a7", physical_resource_id="a2c4e6f8b1d3f5a7")


def test_delete_warehouse(databricks_accounts_api):
    existing = EndpointInfoFactory.build(id=WAREHOUSE_ID, name="my-warehouse")
    databricks_accounts_api.get(WAREHOUSES_URL, json={"warehouses": [existing.as_dict()]})
    databricks_accounts_api.delete(f"{WAREHOUSES_URL}{WAREHOUSE_ID}", json={})

    response = delete_warehouse(sql_warehouse_properties(), physical_resource_id=WAREHOUSE_ID)

    assert response == CnfResponse(physical_resource_id=WAREHOUSE_ID)


def test_delete_warehouse_already_removed(databricks_accounts_api):
    # no warehouse with this name is left, so no delete request is registered: sending one would fail the test
    other = EndpointInfoFactory.build(id="a2c4e6f8b1d3f5a7", name="other-warehouse")
    databricks_accounts_api.get(WAREHOUSES_URL, json={"warehouses": [other.as_dict()]})

    response = delete_warehouse(sql_warehouse_properties(), physical_resource_id=WAREHOUSE_ID)

    assert response == CnfResponse(physical_resource_id=WAREHOUSE_ID)
