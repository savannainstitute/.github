"""Programs are found, downloaded and kept, and a missing one is named."""

import io
import socket
import tarfile
import threading
import zipfile

import pytest

from standards import machine
from standards.machine import CannotRunError


@pytest.mark.parametrize("name", ["gitleaks", "hadolint"])
def test_each_download_names_a_pinned_release_for_every_machine(name):
    builds = machine.DOWNLOADS[name]
    assert set(builds) == {
        "Windows x64",
        "Linux x64",
        "macOS x64",
        "macOS arm64",
    }
    version = {"gitleaks": "8.30.1", "hadolint": "2.15.1"}[name]
    for address, expected in builds.values():
        assert f"/v{version}/" in address
        assert len(bytes.fromhex(expected)) == 32


def test_a_download_with_another_checksum_is_never_kept(tmp_path):
    with pytest.raises(CannotRunError, match="SHA-256"):
        machine.downloaded("gitleaks", tmp_path, read=lambda _url: b"other")
    assert not [p for p in tmp_path.rglob("*") if p.name.startswith("gitl")]


@pytest.mark.parametrize("answer", [b"", b"HTTP/1.0 200 OK\r\n\r\npart"])
def test_a_download_that_stalls_ends_and_names_the_address(answer):
    """The server takes the connection, sends the answer and goes silent."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        address = f"http://127.0.0.1:{server.getsockname()[1]}/file"
        taken = []

        def serve():
            taken.append(server.accept()[0])
            taken[0].sendall(answer)

        thread = threading.Thread(target=serve)
        thread.start()
        with pytest.raises(CannotRunError) as error:
            machine.fetch(address, stall=0.5)
        thread.join()
        taken[0].close()
    assert address in str(error.value)
    assert "sent nothing for 0.5 seconds" in str(error.value)


def test_a_program_is_read_out_of_each_kind_of_archive():
    """The program is the archive's member of its name, or the file itself."""
    zipped, tarred = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as archive:
        archive.writestr("README.md", b"no")
        archive.writestr("gitleaks.exe", b"program")
    with tarfile.open(fileobj=tarred, mode="w:gz") as archive:
        entry = tarfile.TarInfo("gitleaks")
        entry.size = len(b"program")
        archive.addfile(entry, io.BytesIO(b"program"))
    for content, address in (
        (zipped.getvalue(), "a.zip"),
        (tarred.getvalue(), "a.tar.gz"),
        (b"program", "hadolint-linux-x86_64"),
    ):
        assert machine.member(content, address, "gitleaks") == b"program"


@pytest.mark.parametrize("name", sorted(machine.PLACES))
def test_a_missing_program_is_named_with_its_install_line(name):
    with pytest.raises(CannotRunError) as error:
        machine.find(name, places=[], search="")
    assert name in str(error.value)
    assert machine.INSTALL[name] in str(error.value)


def test_a_missing_gh_is_named_with_its_install_and_its_sign_in():
    told = "gh is not installed. Run: .*cli.*, then: gh auth login"
    with pytest.raises(CannotRunError, match=told):
        machine.find("gh", places=[], search="")


def test_a_program_is_found_where_its_installer_puts_it(tmp_path):
    """The shell's PATH is empty, as one opened before the install lacks it."""
    program = tmp_path / ("node.exe" if machine.WINDOWS else "node")
    program.write_bytes(b"")
    program.chmod(0o755)
    found = machine.find("node", places=[tmp_path], search="")
    assert found.lower() == str(program).lower()


def test_a_folder_is_made_again_when_its_key_changes(tmp_path):
    made = []

    def make(folder):
        made.append(folder)
        folder.mkdir()
        (folder / str(len(made))).write_text("")

    for key in ("one", "one", "two"):
        machine.kept(tmp_path / "kept", key, make)
    assert len(made) == 2
    names = {path.name for path in (tmp_path / "kept").iterdir()}
    assert names == {"2", machine.KEY}


def test_a_folder_whose_making_stopped_is_made_again(tmp_path):
    folder = tmp_path / "kept"

    def stop(path):
        path.mkdir()
        (path / "half").write_text("")
        raise CannotRunError("stopped")

    with pytest.raises(CannotRunError):
        machine.kept(folder, "key", stop)
    machine.kept(folder, "key", lambda path: path.mkdir())
    assert not (folder / "half").exists()


def test_a_persons_settings_do_not_reach_a_tool(monkeypatch):
    for name in ("PYTHONPATH", "R_LIBS", "RUFF_CONFIG", "GIT_DIR"):
        monkeypatch.setenv(name, "elsewhere")
    env = machine.environment(ADDED="yes")
    assert "elsewhere" not in env.values()
    assert env["ADDED"] == "yes"
    assert env["PATH"]
