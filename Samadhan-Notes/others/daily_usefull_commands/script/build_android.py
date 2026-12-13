import subprocess
import sys
import os
import argparse

EXPO_BUILD_URL = "https://expo.dev/accounts/amit96pal/projects/transfer-frontend-driver-app/builds"


def run(cmd, label, project_dir):
    print(f"\nRunning: {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=project_dir)
    if result.returncode != 0:
        print(f"\nERROR: '{cmd}' failed with exit code {result.returncode}.")
        print("Stopping...")
        sys.exit(1)
    print(f"✓ {label} completed")


def main():
    parser = argparse.ArgumentParser(description="Build Android APK via EAS")
    parser.add_argument(
        "--project-dir",
        "-d",
        default=None,
        help="Absolute path to the project directory. Defaults to the directory containing this script.",
    )
    parser.add_argument(
        "--branch",
        "-b",
        default="test",
        help="Git branch to build from. Defaults to 'test'.",
    )
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project_dir) if args.project_dir else os.path.dirname(os.path.abspath(__file__))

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

    run("git fetch origin", "Git fetch", project_dir)
    run(f"git pull origin {args.branch}", "Git pull", project_dir)
    run("npm install", "npm install", project_dir)
    run("eas build -p android --profile preview", "EAS build command", project_dir)

    print("\n========================================")
    print("Build process completed")
    print("========================================")
    print(f"\nView your APK build at:")
    print(f"  {EXPO_BUILD_URL}")


if __name__ == "__main__":
    main()
