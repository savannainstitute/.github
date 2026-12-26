"""Programs are found and downloaded, and a missing one is named."""

import io
import socket
import tarfile
import threading
import zipfile
from pathlib import Path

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


@pytest.mark.parametrize("name", sorted(machine.INSTALL))
def test_a_missing_program_is_named_with_its_install_line(name):
    with pytest.raises(CannotRunError) as error:
        machine.find(name, search="")
    assert f"{name} is not on the PATH" in str(error.value)
    assert machine.INSTALL[name] in str(error.value)


def test_a_program_is_found_on_the_path(tmp_path):
    program = tmp_path / ("node.exe" if machine.WINDOWS else "node")
    program.write_bytes(b"")
    program.chmod(0o755)
    found = machine.find("node", search=str(tmp_path))
    assert found.lower() == str(program).lower()


def test_a_runs_folder_is_gone_when_the_run_stops():
    def stop():
        with machine.run_folder() as folder:
            (folder / "half").write_text("")
            raise CannotRunError(str(folder))

    with pytest.raises(CannotRunError) as error:
        stop()
    folder = Path(str(error.value))
    assert folder.name.startswith("standards-")
    assert not folder.exists()


def test_what_programs_download_goes_in_the_folder(tmp_path):
    """Two hold no path, and stop what conda would write in the home."""
    named = machine.contained(tmp_path / "run")
    assert named.pop("CONDA_REGISTER_ENVS") == "false"
    assert named.pop("CONDA_NUMBER_CHANNEL_NOTICES") == "0"
    assert {"TEMP", "TMPDIR", "UV_CACHE_DIR", "PIP_CACHE_DIR"} <= set(named)
    for place in named.values():
        assert Path(place).is_relative_to(tmp_path / "run")


def test_a_persons_settings_do_not_reach_a_tool(monkeypatch):
    for name in ("PYTHONPATH", "R_LIBS", "RUFF_CONFIG", "GIT_DIR"):
        monkeypatch.setenv(name, "elsewhere")
    env = machine.environment(ADDED="yes")
    assert "elsewhere" not in env.values()
    assert env["ADDED"] == "yes"
    assert env["PATH"]
