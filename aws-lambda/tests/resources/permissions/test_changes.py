from databricks.sdk.service.catalog import PermissionsChange, Privilege, PrivilegeAssignment

from databricks_cdk.resources.permissions.changes import get_permission_changes


def sorted_changes(changes: list[PermissionsChange]) -> list[PermissionsChange]:
    """
    get_permission_changes builds its result from sets, so compare changes and privileges in a fixed order.
    An empty list and None both mean nothing to add or remove, so compare them as None.
    """

    def sort_privileges(privileges: list[Privilege] | None) -> list[Privilege] | None:
        if privileges is None or len(privileges) == 0:
            return None
        return sorted(privileges, key=lambda privilege: privilege.value)

    return sorted(
        (
            PermissionsChange(principal=c.principal, add=sort_privileges(c.add), remove=sort_privileges(c.remove))
            for c in changes
        ),
        key=lambda c: c.principal or "",
    )


def test_no_changes_when_grants_match_properties():
    on_databricks = [
        PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME, Privilege.WRITE_VOLUME]),
        PrivilegeAssignment(principal="data-analysts", privileges=[Privilege.READ_VOLUME]),
    ]
    from_properties = [
        # the order of the privileges does not matter
        PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.WRITE_VOLUME, Privilege.READ_VOLUME]),
        PrivilegeAssignment(principal="data-analysts", privileges=[Privilege.READ_VOLUME]),
    ]

    assert get_permission_changes(on_databricks, from_properties) == []


def test_adds_principal_missing_on_databricks():
    from_properties = [
        PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME, Privilege.WRITE_VOLUME]),
    ]

    result = get_permission_changes([], from_properties)

    assert sorted_changes(result) == [
        PermissionsChange(principal="data-engineers", add=[Privilege.READ_VOLUME, Privilege.WRITE_VOLUME]),
    ]


def test_removes_principal_not_in_properties():
    on_databricks = [
        PrivilegeAssignment(principal="someone@example.com", privileges=[Privilege.WRITE_VOLUME]),
    ]

    result = get_permission_changes(on_databricks, [])

    assert sorted_changes(result) == [
        PermissionsChange(principal="someone@example.com", remove=[Privilege.WRITE_VOLUME]),
    ]


def test_updates_privileges_of_existing_principals():
    on_databricks = [
        PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME, Privilege.WRITE_VOLUME]),
        PrivilegeAssignment(principal="data-analysts", privileges=[Privilege.READ_VOLUME]),
    ]
    from_properties = [
        PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME, Privilege.APPLY_TAG]),
        PrivilegeAssignment(principal="data-analysts", privileges=[Privilege.READ_VOLUME, Privilege.WRITE_VOLUME]),
    ]

    result = get_permission_changes(on_databricks, from_properties)

    assert sorted_changes(result) == [
        PermissionsChange(principal="data-analysts", add=[Privilege.WRITE_VOLUME]),
        PermissionsChange(principal="data-engineers", add=[Privilege.APPLY_TAG], remove=[Privilege.WRITE_VOLUME]),
    ]


def test_privileges_from_databricks_as_strings_are_compared_as_privileges():
    on_databricks = [
        PrivilegeAssignment(principal="data-engineers", privileges=["READ_VOLUME"]),  # ty: ignore[invalid-argument-type]
    ]
    from_properties = [
        PrivilegeAssignment(principal="data-engineers", privileges=[Privilege.READ_VOLUME]),
    ]

    assert get_permission_changes(on_databricks, from_properties) == []


def test_ignores_assignments_without_principal_or_privileges():
    on_databricks = [
        PrivilegeAssignment(principal=None, privileges=[Privilege.READ_VOLUME]),
        PrivilegeAssignment(principal="data-engineers", privileges=None),
    ]
    from_properties = [
        PrivilegeAssignment(principal=None, privileges=[Privilege.WRITE_VOLUME]),
        PrivilegeAssignment(principal="data-analysts", privileges=None),
    ]

    assert get_permission_changes(on_databricks, from_properties) == []


def test_adds_removes_and_updates_principals_together():
    on_databricks = [
        PrivilegeAssignment(principal="unchanged", privileges=[Privilege.APPLY_TAG]),
        PrivilegeAssignment(principal="changed", privileges=[Privilege.CREATE]),
        PrivilegeAssignment(principal="removed", privileges=[Privilege.CREATE]),
    ]
    from_properties = [
        PrivilegeAssignment(principal="unchanged", privileges=[Privilege.APPLY_TAG]),
        PrivilegeAssignment(principal="changed", privileges=[Privilege.APPLY_TAG]),
        PrivilegeAssignment(principal="added", privileges=[Privilege.CREATE]),
    ]

    result = get_permission_changes(on_databricks, from_properties)

    assert sorted_changes(result) == [
        PermissionsChange(principal="added", add=[Privilege.CREATE]),
        PermissionsChange(principal="changed", add=[Privilege.APPLY_TAG], remove=[Privilege.CREATE]),
        PermissionsChange(principal="removed", remove=[Privilege.CREATE]),
    ]
