"""Release configuration checks: shared storage for app + worker, one image tag, clean image context."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify_image_context  # noqa: E402

BASE = REPO_ROOT / "k8s" / "base"
SHARED_MOUNTS = {
    "/app/uploads": None,
    "/app/output": "output",
    "/app/static/reports": "reports",
    "/app/mlartifacts": "mlartifacts",
}


def _deployment(name: str) -> dict:
    return yaml.safe_load((BASE / f"{name}-deployment.yaml").read_text())


class SharedStorageManifestTests(unittest.TestCase):
    def test_app_and_worker_mount_the_same_persistent_paths(self):
        mounts = {}
        for name in ("app", "worker"):
            spec = _deployment(name)["spec"]["template"]["spec"]
            container = spec["containers"][0]
            mounts[name] = {m["mountPath"]: m.get("subPath") for m in container["volumeMounts"]}
            for path, sub in SHARED_MOUNTS.items():
                self.assertIn(path, mounts[name], f"{name} must mount {path}")
                self.assertEqual(mounts[name][path], sub, f"{name} {path} subPath")
            volume = next(v for v in spec["volumes"] if v["name"] == "uploads-storage")
            self.assertEqual(volume["persistentVolumeClaim"]["claimName"], "app-uploads-pvc")

    def test_app_and_worker_share_the_lineage_store_path(self):
        values = set()
        for name in ("app", "worker"):
            env = _deployment(name)["spec"]["template"]["spec"]["containers"][0]["env"]
            values.add(next(e["value"] for e in env if e["name"] == "LINEAGE_STORAGE_PATH"))
        self.assertEqual(values, {"/app/uploads/lineage_data"})

    def test_init_container_prepares_writable_dirs_for_the_app_user(self):
        for name in ("app", "worker"):
            spec = _deployment(name)["spec"]["template"]["spec"]
            init = spec["initContainers"][0]
            self.assertEqual(init["name"], "init-storage")
            self.assertEqual(init["securityContext"]["runAsUser"], 0)
            script = "\n".join(init["args"])
            for folder in ("output", "reports", "lineage_data"):
                self.assertIn(folder, script)
            self.assertIn("chown appuser:appuser", script)
            # The app image itself still runs unprivileged.
            self.assertNotEqual(spec["containers"][0].get("securityContext", {}).get("runAsUser"), 0)

    def test_single_replica_recreate_for_the_rwo_volume(self):
        for name in ("app", "worker"):
            dep = _deployment(name)["spec"]
            self.assertEqual(dep["replicas"], 1)
            self.assertEqual(dep["strategy"]["type"], "Recreate")
        pvc = yaml.safe_load((BASE / "app-pvc.yaml").read_text())
        self.assertEqual(pvc["spec"]["accessModes"], ["ReadWriteOnce"])

    @unittest.skipUnless(shutil.which("kubectl"), "kubectl is not installed")
    def test_prod_overlay_renders_with_one_tag_for_app_worker_and_init_containers(self):
        rendered = subprocess.run(
            ["kubectl", "kustomize", str(REPO_ROOT / "k8s" / "overlays" / "prod")],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        docs = [d for d in yaml.safe_load_all(rendered.stdout) if d]
        tags = set()
        for doc in docs:
            if doc.get("kind") not in ("Deployment", "Job", "CronJob"):
                continue
            spec = doc["spec"].get("template", {}).get("spec", {})
            for c in spec.get("containers", []) + spec.get("initContainers", []):
                match = re.fullmatch(r"iamaditya010/datakru-app:(.+)", c["image"])
                if match:
                    tags.add(match.group(1))
        self.assertEqual(len(tags), 1, f"app, worker and init images must share one tag, got {tags}")
        names = {d["metadata"]["name"] for d in docs if d.get("kind") == "Deployment"}
        self.assertTrue({"datakru-app", "datakru-worker"} <= names)


class ImageContextTests(unittest.TestCase):
    def test_build_context_has_no_local_data_and_keeps_demo_datasets(self):
        context = verify_image_context.build_context()
        import re as _re

        offenders = [
            rel for rel in context for rx, _ in verify_image_context.FORBIDDEN if _re.search(rx, rel)
        ]
        self.assertEqual(offenders, [], f"local data would ship in the image: {offenders[:10]}")
        present = set(context)
        for rel in verify_image_context.REQUIRED:
            self.assertIn(rel, present)

    def test_dockerfile_has_a_release_guard_and_creates_the_runtime_dirs(self):
        text = (REPO_ROOT / "Dockerfile.prod").read_text()
        self.assertIn("Release guard", text)
        self.assertIn("lineage_data", text)
        self.assertRegex(text, r"mkdir -p [^\n]*output")


if __name__ == "__main__":
    unittest.main()
