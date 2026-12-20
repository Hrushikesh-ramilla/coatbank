"""Portable CoatBank commands. Run from the project root with Python 3.12."""

import hashlib
import os
import socket
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
home = Path(".local")
home.mkdir(exist_ok=True)
win = os.name == "nt"
bin_dir = "Scripts" if win else "bin"
py = Path(".venv") / bin_dir / ("python.exe" if win else "python")
npm = "npm.cmd" if win else "npm"
sam = home / "sam" / bin_dir / ("sam.exe" if win else "sam")
task = sys.argv[1] if len(sys.argv) > 1 else "up"
os.environ.update(SAM_CLI_TELEMETRY="0", AWS_EC2_METADATA_DISABLED="true")


def run(*args):
    subprocess.run(args, check=True)


def listening(port):
    with socket.socket() as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def owned(service):
    path = home / (service + ".pid")
    if not path.exists():
        return None
    import psutil

    try:
        p = psutil.Process(int(path.read_text().strip()))
        mark = "DynamoDBLocal.jar" if service == "db" else "coatbank.api:app"
        if mark not in " ".join(p.cmdline()):
            return None
        if Path(p.cwd()).resolve() == root:
            return p
        # uv's Windows launcher can change its own cwd to Temp after
        # spawning the interpreter. Verify both the wrapper and its child.
        if win and service == "api" and Path(p.exe()).resolve() == py.resolve():
            if any(
                mark in child.cmdline() and Path(child.cwd()).resolve() == root
                for child in p.children()
            ):
                return p
    except psutil.NoSuchProcess:
        return None


def start(service, port, *args):
    if listening(port):
        if not owned(service):
            raise SystemExit(f"Port {port} is already in use by a different process")
        return
    options = (
        dict(creationflags=subprocess.CREATE_NO_WINDOW)
        if win
        else dict(start_new_session=True)
    )
    with (home / (service + ".log")).open("wb") as log:
        p = subprocess.Popen(
            args, stdout=log, stderr=log, stdin=subprocess.DEVNULL, **options
        )
    (home / (service + ".pid")).write_text(str(p.pid))
    for _ in range(150):
        if p.poll() is not None:
            break
        if listening(port):
            return
        time.sleep(0.2)
    raise SystemExit(f"Check .local/{service}.log")


def database():
    jar = home / "DynamoDBLocal.jar"
    if not jar.exists():
        archive = home / "ddb.tar.gz"
        urllib.request.urlretrieve(
            "https://d1ni2b6xgvw0s0.cloudfront.net/dynamodb_local_latest.tar.gz",
            archive,
        )
        if (
            hashlib.sha256(archive.read_bytes()).hexdigest()
            != "55b425a9a42cfc728436eaf0e4ae64d688b64d177c99c4f4c4d7e3dbb3ac6c09"
        ):
            raise SystemExit(
                "DynamoDB Local archive changed. Check the upstream release and digest."
            )
        with tarfile.open(archive) as tar:
            tar.extractall(home, filter="data")
    start(
        "db",
        8765,
        "java",
        "-Djava.library.path=.local/DynamoDBLocal_lib",
        "-cp",
        os.pathsep.join([str(jar), ".local/DynamoDBLocal_lib/*"]),
        "tools/CoatBankLocal.java",
        "-cors",
        "http://127.0.0.1:8076",
        "-sharedDb",
        "-dbPath",
        ".local",
        "-port",
        "8765",
        "-disableTelemetry",
    )


def frontend():
    run(npm, "--prefix", "web", "ci", "--prefer-offline", "--no-audit", "--no-fund")
    run(npm, "--prefix", "web", "run", "build")


def package():
    if not sam.exists():
        run("uv", "venv", "--python", "3.12", ".local/sam")
        run(
            "uv",
            "pip",
            "install",
            "--python",
            sam.parent / py.name,
            "aws-sam-cli==1.175.0",
        )
    run(py, "package_coatbank.py")
    os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
    os.environ["PATH"] = str(py.parent.resolve()) + os.pathsep + os.environ["PATH"]
    run(sam, "validate", "--lint")
    run(sam, "build", "--build-dir", ".aws-sam/CoatBankBuild")
    from package_coatbank import check_build

    check_build()


def main():
    if task == "teardown":
        for service in ["api", "db"]:
            p = owned(service)
            if p:
                children = p.children(recursive=True)
                for child in children:
                    child.terminate()
                if p.is_running():
                    p.terminate()
                p.wait(10)
        return
    if task in ("deploy", "package", "verify", "up"):
        frontend()
    if task in ("deploy", "package"):
        package()
        if task == "deploy":
            run(
                sam,
                "deploy",
                "--guided",
                "--stack-name",
                "CoatBank",
                "--template-file",
                ".aws-sam/CoatBankBuild/template.yaml",
            )
        return
    if task == "cloud-seed":
        if not os.getenv("COATBANK_TABLE") or os.getenv("COATBANK_LOCAL") == "1":
            raise SystemExit(
                "Set the deployed COATBANK_TABLE and unset COATBANK_LOCAL."
            )
        from coatbank import store

        store.bootstrap(store.client())
        return
    os.environ.update(
        COATBANK_LOCAL="1",
        COATBANK_TABLE="CoatBankLocal",
        COATBANK_ENDPOINT="http://127.0.0.1:8765",
    )
    database()
    if task == "up":
        start(
            "api",
            8076,
            str(py),
            "-m",
            "uvicorn",
            "coatbank.api:app",
            "--port",
            "8076",
            "--no-access-log",
        )
        print("CoatBank http://127.0.0.1:8076")
    elif task in ("seed", "reset"):
        from coatbank import store
        from coatbank.domain import Reset

        db = store.client()
        store.bootstrap(db)
        if task == "reset":
            import uuid

            for name in store.NAMES[:-1]:
                store.mutate(
                    db,
                    name,
                    "local-reset",
                    uuid.uuid4().hex,
                    Reset(op="reset", version=store.read(db, name)["version"]),
                )
    elif task in ("test", "verify"):
        run(py, "-m", "pytest", "-qs", "tests")
        if task == "verify":
            run(py, "-m", "tests.bench")
            run(py, "-m", "tests.browser")
            run(py, "-m", "tests.custody_browser")
            package()
    else:
        raise SystemExit(
            "Use up, seed, reset, test, verify, package, deploy, cloud-seed or teardown"
        )


if __name__ == "__main__":
    if Path(sys.prefix).resolve() != py.parent.parent.resolve():
        if not py.exists():
            run("uv", "venv", "--python", "3.12", ".venv")
        if task != "teardown":
            run("uv", "pip", "sync", "--python", py, "requirements.lock")
        run(py, "manage.py", task)
    else:
        main()
