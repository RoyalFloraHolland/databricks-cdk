from databricks_cdk.resources.clusters.cluster import DockerBasicAuth


def test_docker_basic_auth_masks_password():
    dba = DockerBasicAuth(username="test", password="test123")

    # masked in logs
    assert str(dba) == "username='test' password=SecretStr('**********')"

    # plain when rendered to the http request body
    assert dba.model_dump() == {"username": "test", "password": "test123"}
