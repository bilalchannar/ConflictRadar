"""Create deterministic four-scenario bare Git repositories for the local demo."""
import time
from pathlib import Path

import pygit2

from engine import ROOT


SCENARIOS = (
    {
        "id": "safe-independent",
        "name": "Safe Scenario - Independent Changes",
        "path": "testdata/demo-safe-independent.git",
        "base": {
            "README.md": "# Independent changes demo\n",
            "src/alpha.py": "def alpha():\n    return 'base'\n",
            "docs/operations.md": "# Operations\n\nInitial notes.\n",
        },
        "source": {"src/alpha.py": "def alpha():\n    return 'source update'\n"},
        "target": {"docs/operations.md": "# Operations\n\nUpdated target notes.\n"},
    },
    {
        "id": "safe-separate-files",
        "name": "Safe Scenario - Separate Files",
        "path": "testdata/demo-safe-separate-files.git",
        "base": {
            "README.md": "# Separate files demo\n",
            "src/cache.py": "def cache_key(value):\n    return str(value)\n",
            "docs/cache.md": "# Cache\n\nDefault policy.\n",
        },
        "source": {"src/cache.py": "def cache_key(value):\n    return f'item:{value}'\n"},
        "target": {"docs/cache.md": "# Cache\n\nDocumented cache policy.\n"},
    },
    {
        "id": "moderate-related-code",
        "name": "Moderate Scenario - Related Code Changes",
        "path": "testdata/demo-moderate-related.git",
        "base": {
            "README.md": "# Related code demo\n",
            "src/policy.py": (
                "def apply_policy(record):\n"
                "    normalized = record.strip()\n"
                "    mode = 'legacy'\n"
                "    return normalized, mode\n"
            ),
        },
        "source": {
            "src/policy.py": (
                "def apply_policy(record):\n"
                "    normalized = record.strip().lower()\n"
                "    mode = 'legacy'\n"
                "    return normalized, mode\n"
            ),
        },
        "target": {
            "src/policy.py": (
                "def apply_policy(record):\n"
                "    normalized = record.strip()\n"
                "    mode = 'strict'\n"
                "    return normalized, mode\n"
            ),
        },
    },
    {
        "id": "high-same-line-conflict",
        "name": "High-Conflict Scenario - Same-Line Changes",
        "path": "testdata/demo-high-risk.git",
        "base": {
            "README.md": "# Same-line conflict demo\n",
            "src/settings.py": (
                "def retry_policy():\n"
                "    retry_limit = 3\n"
                "    backoff_seconds = 2\n"
                "    return retry_limit, backoff_seconds\n"
            ),
        },
        "source": {
            "src/settings.py": (
                "def retry_policy():\n"
                "    retry_limit = 8\n"
                "    backoff_seconds = 2\n"
                "    return retry_limit, backoff_seconds\n"
            ),
        },
        "target": {
            "src/settings.py": (
                "def retry_policy():\n"
                "    retry_limit = 12\n"
                "    backoff_seconds = 2\n"
                "    return retry_limit, backoff_seconds\n"
            ),
        },
    },
)


def read_tree_files(repo, tree, prefix=""):
    files = {}
    for entry in tree:
        file_path = f"{prefix}{entry.name}"
        obj = repo[entry.id]
        if isinstance(obj, pygit2.Tree):
            files.update(read_tree_files(repo, obj, f"{file_path}/"))
        else:
            files[file_path] = obj.data.decode("utf-8")
    return files


def build_tree(repo, files):
    root = {}
    for file_path, content in files.items():
        parts = file_path.split("/")
        current = root
        for directory in parts[:-1]:
            current = current.setdefault(directory, {})
        current[parts[-1]] = content

    def write_node(entries):
        builder = repo.TreeBuilder()
        for name, value in entries.items():
            if isinstance(value, dict):
                builder.insert(name, write_node(value), pygit2.GIT_FILEMODE_TREE)
            else:
                builder.insert(
                    name,
                    repo.create_blob(value.encode("utf-8")),
                    pygit2.GIT_FILEMODE_BLOB,
                )
        return builder.write()

    return write_node(root)


def create_commit(repo, message, files, parent, author_name, timestamp):
    parent_commit = repo[parent] if parent else None
    tree_files = read_tree_files(repo, parent_commit.tree) if parent_commit else {}
    tree_files.update(files)
    tree_id = build_tree(repo, tree_files)
    signature = pygit2.Signature(
        author_name,
        f"{author_name.lower().replace(' ', '.')}@conflictradar.invalid",
        timestamp,
        0,
    )
    parents = [parent_commit.id] if parent_commit else []
    return repo.create_commit(None, signature, signature, message, tree_id, parents)


def create_scenario(scenario, base_time):
    repository_path = ROOT / scenario["path"]
    repo = None
    recovered_base = None
    if repository_path.exists():
        try:
            existing = pygit2.Repository(str(repository_path))
        except (KeyError, ValueError, pygit2.GitError) as error:
            raise RuntimeError(f"Refusing to overwrite existing path: {repository_path}") from error
        expected = {"main", "source", "target"}
        actual = {
            reference_name.rsplit("/", 1)[-1]
            for reference_name in existing.references
            if reference_name.startswith("refs/heads/")
        }
        if not existing.is_bare:
            raise RuntimeError(
                f"Existing repository is not the expected complete bare fixture: {repository_path}"
            )
        if actual == expected:
            return repository_path
        if actual == {"main"}:
            recovered_base = existing.references["refs/heads/main"].target
            base_commit = existing[recovered_base]
            if (
                base_commit.message.strip() != "Create shared scenario base"
                or read_tree_files(existing, base_commit.tree) != scenario["base"]
            ):
                raise RuntimeError(
                    f"Refusing to overwrite an unexpected partial repository: {repository_path}"
                )
            base_time = base_commit.commit_time
            repo = existing
        elif actual:
            raise RuntimeError(
                f"Refusing to overwrite an incomplete repository with branch refs: {repository_path}"
            )
        else:
            repo = existing
    if repo is None:
        repository_path.parent.mkdir(parents=True, exist_ok=True)
        repo = pygit2.init_repository(str(repository_path), bare=True)
    if recovered_base is None:
        base = create_commit(
            repo,
            "Create shared scenario base",
            scenario["base"],
            None,
            "ConflictRadar Base",
            base_time,
        )
        repo.references.create("refs/heads/main", base)
    else:
        base = recovered_base
    source = create_commit(
        repo,
        "Apply source branch changes",
        scenario["source"],
        base,
        "ConflictRadar Source",
        base_time + 60,
    )
    target = create_commit(
        repo,
        "Apply target branch changes",
        scenario["target"],
        base,
        "ConflictRadar Target",
        base_time + 120,
    )
    repo.references.create("refs/heads/source", source)
    repo.references.create("refs/heads/target", target)
    return repository_path


def main():
    base_time = int(time.time()) - 300
    for scenario in SCENARIOS:
        path = create_scenario(scenario, base_time)
        repo = pygit2.Repository(str(path))
        print(f"{scenario['id']}\t{scenario['name']}\t{path.relative_to(ROOT)}")
        for branch in ("main", "source", "target"):
            print(f"  {branch}\t{repo.references[f'refs/heads/{branch}'].target}")


if __name__ == "__main__":
    main()
