from ytcraft.updater import version_tuple


def test_version_tuple():
    assert version_tuple("v2.1.0") == (2, 1, 0)
    assert version_tuple("2.0.0-beta.1") == (2, 0, 0)

