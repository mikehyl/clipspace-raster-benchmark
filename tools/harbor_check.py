"""Optional Harbor format check. Requires the separate harbor==0.32.0 package."""

from importlib.metadata import version
from pathlib import Path

from harbor.models.task.task import Task

root = Path(__file__).resolve().parents[1]
assert Task.is_valid_dir(root)
task = Task(root)
assert task.config.schema_version == "1.4"
assert task.config.environment.network_mode.value == "no-network"
print("Harbor", version("harbor"), "valid task directory", task.config.task.name)
print("schema", task.config.schema_version, "network", task.config.environment.network_mode.value)
print("verifier timeout", task.config.verifier.timeout_sec)
