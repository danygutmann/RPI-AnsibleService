import pytest

import app as appmod


@pytest.fixture
def files(tmp_path, monkeypatch):
    categories = {}
    for category, name, extensions in (
        ("inventories", "example.ini", {".ini", ".yml", ".yaml"}),
        ("jobs", "example.yml", {".yml", ".yaml"}),
        ("tasks", "example.yml", {".yml", ".yaml"}),
    ):
        directory = tmp_path / category
        directory.mkdir()
        (directory / name).write_text("- hosts: all\n", encoding="utf-8")
        categories[category] = (directory, extensions, category)
    monkeypatch.setattr(appmod, "EDITOR_CATEGORIES", categories)
    monkeypatch.setattr(appmod, "INVENTORY_DIR", categories["inventories"][0])
    monkeypatch.setattr(appmod, "JOB_DIR", categories["jobs"][0])
    monkeypatch.setattr(appmod, "TASK_DIR", categories["tasks"][0])
    return appmod.app.test_client(), categories


@pytest.mark.parametrize(
    ("category", "name", "page"),
    [
        ("inventories", "example.ini", "/inventories"),
        ("jobs", "example.yml", "/playbooks"),
        ("tasks", "example.yml", "/tasks"),
    ],
)
def test_delete_file(files, category, name, page):
    client, categories = files
    path = categories[category][0] / name
    assert f"/delete/{category}/{name}" in client.get(page).get_data(as_text=True)
    assert client.get(f"/delete/{category}/{name}").status_code == 405
    response = client.post(f"/delete/{category}/{name}")
    assert response.status_code == 302 and response.location == page
    assert not path.exists()
    assert client.post(f"/delete/{category}/{name}").status_code == 404


def test_delete_rejects_invalid_paths_and_symlinks(files, tmp_path):
    client, categories = files
    directory = categories["jobs"][0]
    target = tmp_path / "outside.yml"
    target.write_text("keep", encoding="utf-8")
    (directory / "link.yml").symlink_to(target)
    (directory / "wrong.txt").write_text("keep", encoding="utf-8")
    for url in (
        "/delete/unknown/example.yml",
        "/delete/jobs/link.yml",
        "/delete/jobs/wrong.txt",
        "/delete/jobs/%2e%2e/outside.yml",
    ):
        assert client.post(url).status_code == 404
    assert target.read_text(encoding="utf-8") == "keep"


def test_delete_reports_io_error(files, monkeypatch):
    client, _ = files

    def fail(_path):
        raise OSError("permission denied")

    monkeypatch.setattr(appmod.Path, "unlink", fail)
    response = client.post("/delete/jobs/example.yml")
    assert response.status_code == 500
    assert "konnte nicht gelöscht werden" in response.get_data(as_text=True)
