import subprocess
import sys
import os

BASE_DIR = r"C:\Guru\Aprojects\ACombineProject\vehicle-transfer"

REPOS = [
    "transfer-frontend",
    "transfer-frontend-driver-app",
    "transfer-vendor",
    "samadhan",
]


def run_git(args, repo_dir):
    result = subprocess.run(
        ["git"] + args,
        cwd=repo_dir,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def main():
    print(f"{'='*50}")
    for repo in REPOS:
        repo_dir = os.path.join(BASE_DIR, repo)
        code, branch, err = run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo_dir)
        if code != 0:
            print(f"  {repo}: ERROR - {err}", file=sys.stderr)
        else:
            print(f"  {repo}: {branch}")
    print(f"{'='*50}")

    for repo in REPOS:
        repo_dir = os.path.join(BASE_DIR, repo)

        print(f"\n  [{repo}]")

        # Fetch
        print(f"    Fetching...", end=" ")
        code, _, err = run_git(["fetch"], repo_dir)
        if code != 0:
            print(f"FAILED - {err}", file=sys.stderr)
            continue
        print("done.")

        # Dry-run merge to detect conflicts before pulling
        code, out, err = run_git(["merge", "--no-commit", "--no-ff", "FETCH_HEAD"], repo_dir)
        if "Already up to date" in out:
            print(f"    Already up to date.")
            continue

        if code != 0:
            run_git(["merge", "--abort"], repo_dir)
            print(f"    Skipped pull (would create conflicts).")
            continue

        # No conflicts — abort dry-run and do the real pull
        run_git(["merge", "--abort"], repo_dir)
        print(f"    Pulling...", end=" ")
        code, out, err = run_git(["pull"], repo_dir)
        if code == 0:
            print("done.")
        elif "no tracking information" in err or "no upstream configured" in err:
            _, branch, _ = run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo_dir)
            code, out, err = run_git(["pull", "origin", branch], repo_dir)
            if code == 0:
                print("done.")
            else:
                print(f"FAILED - {err}", file=sys.stderr)
        else:
            print(f"FAILED - {err}", file=sys.stderr)

    print("Done.")


if __name__ == "__main__":
    main()
