# SPDX-FileCopyrightText: 2026 aas-core3.2-golang AUTHORS
#
# SPDX-License-Identifier: MIT

"""Regenerate the Go SDK, shared fixtures, and recorded test outputs."""

import argparse
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNIPPETS = ROOT / "_dev_scripts" / "codegen" / "snippets"
METAMODEL_REVISION = "feab6a1c7047e4b05f636c1fa16dfe5d3469b661"
METAMODEL_URL = (
    "https://raw.githubusercontent.com/eclipse-aascw/aas-core-meta/"
    f"{METAMODEL_REVISION}/aas_core_meta/v3_2.py"
)
FIXTURE_VERSION = "v0.0.5rc2"
FIXTURE_URL = (
    "https://github.com/eclipse-aascw/aas-core-testdatagen/releases/download/"
    f"{FIXTURE_VERSION}/test_data_for_v3_2.zip"
)
FIXTURE_SHA256 = "f6f6df9a8328f197c4be3e93bf36bcfb6d4ca599c823dcc1010607870ad6506d"
GOIMPORTS = "golang.org/x/tools/cmd/goimports@v0.51.0"
TEST_ENV_PREFIX = "GITHUB_COM_ECLIPSE_AASCW_AAS_CORE3_2_GOLANG_TEST_"

# aas-core-codegen leaves licensing to the SDKs (aas-core-codegen#908), so we
# prepend the header to every generated Go file ourselves.
# REUSE-IgnoreStart
LICENSE_HEADER = """\
// SPDX-FileCopyrightText: 2026 aas-core3.2-golang AUTHORS
//
// SPDX-License-Identifier: MIT

"""
# REUSE-IgnoreEnd


def download(url: str) -> bytes:
    """Fetch one of the pinned inputs."""
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def regenerate_code(output_dir: Path) -> None:
    """Generate and format the SDK before copying the Go files to the destination."""
    with tempfile.TemporaryDirectory() as temp_dir:
        work_dir = Path(temp_dir)
        model = work_dir / "v3_2.py"
        model.write_bytes(download(METAMODEL_URL))
        generated = work_dir / "generated"
        generated.mkdir()

        subprocess.run(
            [
                sys.executable,
                "-m",
                "aas_core_codegen",
                "--model_path",
                str(model),
                "--snippets_dir",
                str(SNIPPETS),
                "--output_dir",
                str(generated),
                "--target",
                "golang",
            ],
            check=True,
        )
        go_files = sorted(generated.rglob("*.go"))
        if not go_files:
            raise RuntimeError("aas-core-codegen did not generate any Go files")

        module = (SNIPPETS / "repo_url.txt").read_text(encoding="utf-8").strip()
        subprocess.run(
            ["go", "run", GOIMPORTS, "-w", "-local", module, str(generated)],
            cwd=ROOT,
            check=True,
        )

        for source in go_files:
            destination = output_dir / source.relative_to(generated)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(
                LICENSE_HEADER + source.read_text(encoding="utf-8"),
                encoding="utf-8",
                newline="\n",
            )

    print(f"Regenerated {len(go_files)} Go files in {output_dir}")


def download_fixtures(output_dir: Path) -> None:
    """Unpack the pinned shared fixtures into a new directory."""
    if output_dir.exists():
        raise FileExistsError(f"Choose a new fixture directory: {output_dir}")

    payload = download(FIXTURE_URL)
    if hashlib.sha256(payload).hexdigest() != FIXTURE_SHA256:
        raise RuntimeError(f"Fixture archive checksum does not match: {FIXTURE_URL}")

    output_dir.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        archive.extractall(output_dir)

    print(f"Extracted AAS V3.2 fixtures from {FIXTURE_VERSION} to {output_dir}")


def record_tests(test_data_dir: Path) -> None:
    """Run the SDK tests once with recording enabled."""
    for kind in ("Json", "Xml"):
        fixtures = test_data_dir / kind
        if not fixtures.is_dir():
            raise FileNotFoundError(f"Missing fixture directory: {fixtures}")

    env = os.environ.copy()
    env[f"{TEST_ENV_PREFIX}DATA_DIR"] = str(test_data_dir)
    env[f"{TEST_ENV_PREFIX}RECORD_MODE"] = "1"
    subprocess.run(["go", "test", "-count=1", "./..."], cwd=ROOT, env=env, check=True)


def main() -> None:
    """Select the regeneration step to run."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    code = commands.add_parser("code", help="Regenerate and format the Go files")
    code.add_argument("--output-dir", type=Path, default=ROOT)
    fixtures = commands.add_parser("fixtures", help="Download the pinned fixtures")
    fixtures.add_argument("--output-dir", type=Path, required=True)
    record = commands.add_parser("record", help="Record the expected Go test outputs")
    record.add_argument("--test-data-dir", type=Path, default=ROOT / "testdata")
    args = parser.parse_args()

    try:
        if args.command == "code":
            regenerate_code(args.output_dir.resolve())
        elif args.command == "fixtures":
            download_fixtures(args.output_dir.resolve())
        else:
            record_tests(args.test_data_dir.resolve())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
