import subprocess
from pathlib import Path
from shutil import copytree, ignore_patterns, rmtree

out = Path(".local/CoatBankLambda")


def stage():
    if out.exists():
        assert out.resolve().parent == Path.cwd() / ".local"
        rmtree(out)
    if not Path("coatbank/dist/index.html").exists():
        raise SystemExit("Build CoatBank web first")
    copytree(
        "coatbank",
        out / "coatbank",
        dirs_exist_ok=True,
        ignore=ignore_patterns("__pycache__", "*.pyc"),
    )
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--target",
            str(out),
            "--python-version",
            "3.12",
            "--python-platform",
            "x86_64-manylinux_2_34",
            "--only-binary",
            ":all:",
            "-r",
            "lambda.lock",
        ],
        check=True,
    )


def check_build():
    from shutil import copy2

    dest = Path(".aws-sam/CoatBankBuild/CoatBankFunction")
    count = 0
    for f in out.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(out)
        target = dest / rel
        if not target.exists() or target.stat().st_size != f.stat().st_size:
            target.parent.mkdir(exist_ok=True, parents=True)
            copy2(f, target)
            print("Restored", rel)
        count += 1
    assert list((dest / "pydantic_core").glob("*linux*.so"))
    assert (dest / "coatbank/dist/index.html").exists()
    print(count, "staged files checked")


if __name__ == "__main__":
    stage()
