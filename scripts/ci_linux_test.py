#!/usr/bin/env python3
"""Script run in CI for tests in Linux."""

import os
import subprocess
import typing

import click

BUILD_TYPE_DICT = {
    "debug": "Debug",
    "release": "Release",
    "bench": "Release",
    "example": "Release",
    "asan_ubsan": "Debug",
}


TEST_TYPE_VARIABLES = {
    "debug": {
        "NUM_COLLECT_TESTING": "ON",
        "NUM_COLLECT_ENABLE_UNIT_TESTS": "ON",
        "NUM_COLLECT_ENABLE_INTEG_TESTS": "ON",
        "NUM_COLLECT_ENABLE_BENCH": "OFF",
        "NUM_COLLECT_BUILD_EXAMPLES": "OFF",
        "NUM_COLLECT_BUILD_EXPERIMENTS": "OFF",
        "NUM_COLLECT_WRITE_JUNIT": "ON",
        "BUILD_SHARED_LIBS": "ON",
    },
    "release": {
        "NUM_COLLECT_TESTING": "ON",
        "NUM_COLLECT_ENABLE_UNIT_TESTS": "ON",
        "NUM_COLLECT_ENABLE_INTEG_TESTS": "ON",
        "NUM_COLLECT_ENABLE_BENCH": "OFF",
        "NUM_COLLECT_BUILD_EXAMPLES": "OFF",
        "NUM_COLLECT_BUILD_EXPERIMENTS": "OFF",
        "NUM_COLLECT_WRITE_JUNIT": "ON",
        "BUILD_SHARED_LIBS": "ON",
    },
    "bench": {
        "NUM_COLLECT_TESTING": "ON",
        "NUM_COLLECT_ENABLE_UNIT_TESTS": "OFF",
        "NUM_COLLECT_ENABLE_INTEG_TESTS": "OFF",
        "NUM_COLLECT_ENABLE_BENCH": "ON",
        "NUM_COLLECT_ENABLE_HEAVY_BENCH": "OFF",
        "NUM_COLLECT_TEST_BENCHMARKS": "ON",
        "NUM_COLLECT_BUILD_EXAMPLES": "OFF",
        "NUM_COLLECT_BUILD_EXPERIMENTS": "OFF",
        "NUM_COLLECT_WRITE_JUNIT": "ON",
        "BUILD_SHARED_LIBS": "OFF",
    },
    "example": {
        "NUM_COLLECT_TESTING": "ON",
        "NUM_COLLECT_ENABLE_UNIT_TESTS": "OFF",
        "NUM_COLLECT_ENABLE_INTEG_TESTS": "OFF",
        "NUM_COLLECT_ENABLE_BENCH": "OFF",
        "NUM_COLLECT_BUILD_EXAMPLES": "ON",
        "NUM_COLLECT_BUILD_EXPERIMENTS": "ON",
        "NUM_COLLECT_TEST_EXAMPLES": "ON",
        "NUM_COLLECT_TEST_EXPERIMENTS": "ON",
        "NUM_COLLECT_WRITE_JUNIT": "ON",
        "BUILD_SHARED_LIBS": "OFF",
        # Without this option, targets using VTK are silently skipped
        # when VTK is not found.
        "CMAKE_REQUIRE_FIND_PACKAGE_VTK": "ON",
    },
    "asan_ubsan": {
        "NUM_COLLECT_TESTING": "ON",
        "NUM_COLLECT_ENABLE_UNIT_TESTS": "ON",
        "NUM_COLLECT_ENABLE_INTEG_TESTS": "ON",
        "NUM_COLLECT_ENABLE_BENCH": "OFF",
        "NUM_COLLECT_BUILD_EXAMPLES": "OFF",
        "NUM_COLLECT_BUILD_EXPERIMENTS": "OFF",
        "NUM_COLLECT_WRITE_JUNIT": "ON",
        "NUM_COLLECT_ENABLE_AUSAN": "ON",
    },
}

# Additional APT packages required only in specific types of tests.
TEST_TYPE_APT_PACKAGES = {
    "example": ["libvtk9-dev"],
}


def execute_command(command: typing.List[str], cwd: str, env=None) -> None:
    """Execute a command in a subprocess.

    Args:
        command (typing.List[str]): Command to execute.
        cwd (str): Working directory for the command.
    """
    click.echo(click.style(f">> {command}", bold=True, fg="green"))
    subprocess.run(command, check=True, cwd=cwd, env=env)


def install_apt_packages(test_type: str, cwd: str) -> None:
    """Install additional APT packages required for a type of tests.

    Args:
        test_type (str): Type of the test.
        cwd (str): Working directory for the commands.
    """
    packages = TEST_TYPE_APT_PACKAGES.get(test_type, [])
    if not packages:
        return
    execute_command(["apt-get", "update"], cwd=cwd)
    execute_command(
        ["apt-get", "install", "-y", "--no-install-recommends"] + packages,
        cwd=cwd,
    )


def _ignore(_):
    pass


@click.command()
@click.option("--compiler_type", "compiler_type", required=True)
@click.option("--test_type", "test_type", required=True)
@click.option("--build_dir", "build_dir", required=True)
def check_tests_for_condition(
    compiler_type: str,
    test_type: str,
    build_dir: str,
) -> None:
    """Check tests for a specific condition.

    Args:
        compiler_type (str): Type of the compiler.
        test_type (str): Type of the test.
        build_dir (str): Path to the build directory.
    """
    _ignore(compiler_type)
    os.makedirs(build_dir, exist_ok=True)

    install_apt_packages(test_type, cwd=build_dir)

    # Clear ccache statistics
    execute_command(["ccache", "-z"], cwd=build_dir)

    # Configure
    command = [
        "cmake",
        "..",
        "-G",
        "Ninja",
        "-DCMAKE_TOOLCHAIN_FILE=../vcpkg/scripts/buildsystems/vcpkg.cmake",
    ]
    build_type = BUILD_TYPE_DICT[test_type]
    command = command + [f"-DCMAKE_BUILD_TYPE={build_type}"]
    command = command + [
        "-DNUM_COLLECT_ENABLE_CCACHE:BOOL=ON",
        # Use only minimal debug information for smaller cache usage.
        # This information is sufficient for backtraces.
        "-DCMAKE_CXX_FLAGS_DEBUG=-g1",
    ]
    for key, value in TEST_TYPE_VARIABLES[test_type].items():
        command = command + [f"-D{key}={value}"]

    # Workaround issue with Clang 22.
    env = None
    if compiler_type == "clang22":
        env = os.environ.copy()
        env["CXXFLAGS"] = "--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15"

    execute_command(command, cwd=build_dir, env=env)

    # Build
    execute_command(["cmake", "--build", "."], cwd=build_dir)

    # Test
    execute_command(["ctest", "-V"], cwd=build_dir)

    # Show ccache statistics
    execute_command(["ccache", "-sv"], cwd=build_dir)


if __name__ == "__main__":
    check_tests_for_condition()  # pylint: disable=no-value-for-parameter
