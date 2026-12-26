"""Điều phối một lần chạy: nạp config, chạy một cấu hình (arm), tính metric, lưu artifact."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import yaml

from .baseline import StatelessBaseline
from .model import World
from .tester import Finding, StatefulBOLATester


@dataclass
class ArmResult:
    arm: str
    seed: int
    findings: list[Finding]
    covered: set[str]
    total_object_ops: int

    def metrics(self) -> dict:
        tp = sum(f.is_true_positive for f in self.findings)
        fp = sum(f.is_false_positive for f in self.findings)
        fn = sum(f.is_false_negative for f in self.findings)
        unique_bola = sum(f.verdict == "bola" for f in self.findings)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)
              if (precision + recall) else 0.0)
        coverage = len(self.covered) / self.total_object_ops if self.total_object_ops else 0.0
        return {
            "arm": self.arm, "seed": self.seed,
            "unique_bola_findings": unique_bola,
            "true_positives": tp, "false_positives": fp, "false_negatives": fn,
            "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(f1, 4),
            "path_coverage": round(coverage, 4),
            "covered_ops": sorted(self.covered),
        }


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


# Cấu hình các "arm" (cột ablation)
ARMS = {
    "A0_baseline_stateless":  dict(engine="baseline"),
    "A1_stateful_path_only":  dict(engine="stateful", test_body_ids=False, verify_writes=True),
    "A2_stateful_full":       dict(engine="stateful", test_body_ids=True,  verify_writes=True),
    "A3_stateful_no_verify":  dict(engine="stateful", test_body_ids=True,  verify_writes=False),
}


def run_arm(cfg: dict, arm: str, seed: int) -> ArmResult:
    spec = ARMS[arm]
    world = World(cfg["base_url"], cfg["identities"])
    status = world.login_all()
    if not all(status.values()):
        raise RuntimeError(f"Đăng nhập thất bại: {status}")

    ops = cfg["operations"]
    total_object_ops = sum(1 for o in ops if o.get("id_location") != "none" or o["object"] == "coupon")

    if spec["engine"] == "baseline":
        engine = StatelessBaseline(world, seed=seed)
    else:
        engine = StatefulBOLATester(
            world, seed=seed,
            test_body_ids=spec["test_body_ids"],
            verify_writes=spec["verify_writes"])

    findings = [engine.run_operation(o) for o in ops]
    return ArmResult(arm, seed, findings, engine.covered, total_object_ops), world


def save_run(outdir: str, arm: str, seed: int, result: ArmResult, world: World):
    d = os.path.join(outdir, arm, f"seed_{seed}")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(result.metrics(), fh, ensure_ascii=False, indent=2)
    with open(os.path.join(d, "findings.json"), "w", encoding="utf-8") as fh:
        json.dump([f.to_dict() for f in result.findings], fh, ensure_ascii=False, indent=2)
    with open(os.path.join(d, "trace.jsonl"), "w", encoding="utf-8") as fh:
        for ex in world.exchanges:
            fh.write(json.dumps(ex.to_dict(), ensure_ascii=False) + "\n")
