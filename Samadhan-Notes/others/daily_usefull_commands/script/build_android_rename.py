import subprocess
import sys
import os
import argparse
import re
from datetime import datetime

ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\x1b\][^\x07]*\x07")


def strip_ansi(text):
    return ANSI_ESCAPE.sub("", text)


def run(cmd, label, project_dir):
    print(f"\nRunning: {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=project_dir)
    if result.returncode != 0:
        print(f"\nERROR: '{cmd}' failed with exit code {result.returncode}.")
        print("Stopping...")
        sys.exit(1)
    print(f"✓ {label} completed")


def run_and_capture(cmd, project_dir):
    """Stream command output to terminal while also capturing it to extract build ID."""
    print(f"\nRunning: {cmd}")
    process = subprocess.Popen(
        cmd,
        shell=True,
        cwd=project_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    captured = []
    for line in process.stdout:
        print(line, end="", flush=True)
        captured.append(line)
    process.wait()
    return process.returncode, "".join(captured)


def main():
    parser = argparse.ArgumentParser(description="Build Android APK via EAS and rename it with a timestamp")
    parser.add_argument(
        "--project-dir",
        "-d",
        default=None,
        help="Absolute path to the project directory. Defaults to the directory containing this script.",
    )
    parser.add_argument(
        "--app-name",
        "-n",
        required=True,
        help="Base name for the APK file. Date and time will be appended automatically. Example: vehicle-app",
    )
    parser.add_argument(
        "--branch",
        "-b",
        default="test",
        help="Git branch to build from. Defaults to 'test'.",
    )
    args = parser.parse_args()

    project_dir = (
        os.path.abspath(args.project_dir)
        if args.project_dir
        else os.path.dirname(os.path.abspath(__file__))
    )

    if not os.path.isdir(project_dir):
        print(f"ERROR: Project directory does not exist: {project_dir}")
        sys.exit(1)

    print("========================================")
    print("Transfer Eaze Android APK Build")
    print("========================================")
    print(f"\nProject directory: {project_dir}")

    print("\nChecking Git branch...")
    result = subprocess.run(
        "git branch --show-current",
        shell=True,
        cwd=project_dir,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("ERROR: Could not determine current Git branch.")
        sys.exit(1)

    branch = result.stdout.strip()
    print(f"Current branch: {branch}")

    if branch != args.branch:
        print(f"ERROR: Build is allowed only from the '{args.branch}' branch.")
        print("Stopping...")
        sys.exit(1)

    print(f"✓ Correct branch: {args.branch}")

    eas_profile = "preview" if branch == "test" else "production"
    print(f"EAS profile: {eas_profile} ({'test server' if eas_profile == 'preview' else 'production server'})")

    run("git fetch origin", "Git fetch", project_dir)
    run(f"git pull origin {args.branch}", "Git pull", project_dir)
    run("npm install", "npm install", project_dir)

    exit_code, eas_output = run_and_capture(
        f"eas build -p android --profile {eas_profile} --non-interactive", project_dir
    )
    if exit_code != 0:
        print(f"\nERROR: EAS build failed with exit code {exit_code}.")
        print("Stopping...")
        sys.exit(1)
    print("✓ EAS build command completed")

    # Strip ANSI escape codes before parsing, then match UUID case-insensitively
    clean_output = strip_ansi(eas_output)
    match = re.search(
        r"builds/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
        clean_output,
        re.IGNORECASE,
    )
    if not match:
        print("\nWARNING: Could not extract build ID from EAS output. Skipping APK download.")
        print("\nManually download your APK at:")
        print("  https://expo.dev/accounts/manjil2toe/projects/transfer-frontend/builds")
    else:
        build_id = match.group(1).lower()
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        apk_name = f"{args.app_name}-{timestamp}.apk"
        apk_path = os.path.join(project_dir, apk_name)

        print(f"\nDownloading APK as: {apk_name}")
        run(
            f'eas build:download --id {build_id} --output "{apk_path}"',
            f"APK download -> {apk_name}",
            project_dir,
        )
        print(f"\nAPK saved at: {apk_path}")

    print("\n========================================")
    print("Build process completed")
    print("========================================")


if __name__ == "__main__":
    main()
