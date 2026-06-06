from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .models import ConversionPlan, PlanAction, RunResult, ValidationResult


def write_plan(root: Path, plan: ConversionPlan, validation: ValidationResult) -> RunResult:
    root = root.resolve()
    wrote: list[str] = []
    if not validation.ok:
        return RunResult(plan=plan, validation=validation, wrote_files=wrote)
    for gf in plan.files:
        if gf.action not in {PlanAction.CREATE, PlanAction.UPDATE_GENERATED}:
            continue
        abs_path = root / gf.path
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        if gf.copy_source_path:
            source = root / gf.copy_source_path
            abs_path.write_bytes(source.read_bytes())
        else:
            abs_path.write_text(gf.content, encoding="utf-8", newline="\n")
        wrote.append(gf.path)
    # Always write audit artifacts after generated files.
    audit = root / ".agent-portability"
    audit.mkdir(parents=True, exist_ok=True)
    (audit / "plan.json").write_text(json.dumps(plan.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
    (audit / "validation.json").write_text(json.dumps(validation.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
    (audit / "inventory.json").write_text(json.dumps([a.to_dict() for a in plan.artifacts], indent=2, sort_keys=True), encoding="utf-8")
    (audit / "run.json").write_text(json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "wrote_files": wrote}, indent=2), encoding="utf-8")
    wrote.extend([".agent-portability/plan.json", ".agent-portability/validation.json", ".agent-portability/inventory.json", ".agent-portability/run.json"])
    return RunResult(plan=plan, validation=validation, wrote_files=wrote)
