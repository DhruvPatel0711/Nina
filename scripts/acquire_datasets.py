#!/usr/bin/env python3
"""AI Knowledge & Memory Engine — Phase 0 dataset acquisition (clean rebuild).

This is a self-contained, resumable acquisition utility for the five core public
benchmark sources, plus a small OmniDocBench page sample. It is designed to run from
the project root and to reuse verified files already present there.

It does NOT build parsers, RAG, memory engines, a job queue, a web app or MCP
server. It does NOT run dataset code, trust_remote_code, pickle.load, model
inference or upload local data anywhere.

Commands:
  init       Create folders, requirements and safe .gitignore rules.
  inspect    Inspect source revisions, file trees, sizes and licence metadata.
  download   Download explicit allow-listed source files only.
  subset     Build deterministic Vectara and memory subsets from local raw data.
  validate   Verify checksums, subset files, split isolation and Git ignores.
  report     Reconcile the manifest from disk and write the acquisition report.
  audit      Local-only: reconcile, validate and report without network access.
  all        Run init -> inspect -> download -> subset -> validate -> report.

Examples (from the project root):
  uv run python scripts/acquire_datasets.py init
  uv run python scripts/acquire_datasets.py all
  uv run python scripts/acquire_datasets.py all --download-pdfs
  uv run python scripts/acquire_datasets.py audit

Dependencies: `uv sync` (group "data" in pyproject.toml).

The script is deliberately conservative: unknown MemoryAgentBench fields are
routed to evaluation-only; no missing label or qrel is invented; and PDF
acquisition is opt-in.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

VERSION = "3.0.0"
SEED = 20261221
USER_AGENT = "AI-Knowledge-Memory-Engine-Dataset-Acquisition/2.0 (research; contact: local-project)"

HF_SOURCES = {
    "vectara_open_ragbench": "vectara/open_ragbench",
    "memoryagentbench": "ai-hyz/MemoryAgentBench",
    "longmemeval": "xiaowu0162/longmemeval-cleaned",
    "agent_memory_benchmark": "kushalicious/agent-memory-benchmark",
    "omnidocbench": "opendatalab/OmniDocBench",
}
LICENSE_NOTES = {
    "omnidocbench": "No licence field. Card: research purposes only, not for commercial use; do not redistribute pages.",
    "vectara_open_ragbench": "Benchmark licence does not grant rights to the underlying arXiv papers.",
}
# Keys that carry answers or evidence. They must never appear in agent inputs, at any depth.
GOLD_KEYS = {
    "answer", "answers", "ground_truth", "expected_answer", "reference_answer", "evidence", "evidence_ids",
    "has_answer", "hidden_facts", "answer_session_ids", "qrels", "relevance", "question", "questions",
    "question_id", "question_ids", "question_type", "qa", "event_summary", "observation", "session_summary",
    "keypoints", "qa_pair_ids",
}
GITHUB_SOURCES = {"locomo": "snap-research/LoCoMo"}
COMPETENCIES = [
    "Accurate_Retrieval", "Conflict_Resolution",
    "Long_Range_Understanding", "Test_Time_Learning",
]
LONGMEM_FILES = ["longmemeval_oracle.json", "longmemeval_s_cleaned.json"]
VECTARA_META = ["queries.json", "qrels.json", "answers.json", "pdf_urls.json"]

DIRS = [
    "data/raw/vectara_open_ragbench", "data/raw/memoryagentbench",
    "data/raw/longmemeval", "data/raw/agent_memory_benchmark", "data/raw/locomo",
    "data/selected/vectara_subset", "data/selected/memory_subsets",
    "data/normalized/rag", "data/normalized/memory",
    "data/evaluation_only/rag/vectara",
    "data/evaluation_only/memory/memoryagentbench",
    "data/evaluation_only/memory/longmemeval",
    "data/evaluation_only/memory/agent_memory_benchmark",
    "data/evaluation_only/memory/locomo",
    "data/selected/omnidocbench", "data/evaluation_only/docs/omnidocbench", "data/inspection", "docs",
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def stable_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def safe_rel(value: str) -> Path:
    p = PurePosixPath(str(value).replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts:
        raise ValueError(f"Unsafe relative path: {value}")
    return Path(*p.parts)


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    count = 0
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            count += 1
    os.replace(tmp, path)
    return count


def json_rows(path: Path) -> list[Any]:
    if path.suffix.lower() in {".jsonl", ".ndjson"}:
        rows = []
        with path.open("r", encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError as e:
                        raise ValueError(f"Invalid JSONL {path}:{n}: {e}") from e
        return rows
    data = read_json(path)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("data", "records", "examples", "items", "samples"):
            if isinstance(data.get(key), list):
                return data[key]
    return [data]


def load_manifest(root: Path) -> dict[str, Any]:
    path = root / "data" / "manifest.json"
    if path.exists():
        m = read_json(path)
        if not isinstance(m, dict):
            raise ValueError("data/manifest.json must contain a JSON object")
    else:
        m = {
            "manifest_version": "2.0",
            "project": "AI Knowledge & Memory Engine",
            "datasets": {}, "warnings": [], "artifacts": {},
        }
    m.setdefault("datasets", {})
    m.setdefault("warnings", [])
    m.setdefault("artifacts", {})
    m.setdefault("acquisition_run", {})
    m["acquisition_run"].setdefault("started_at_utc", now())
    m["acquisition_run"].update({
        "tooling_version": VERSION,
        "python_version": platform.python_version(),
        "seed": SEED,
    })
    return m


def save_manifest(root: Path, m: dict[str, Any]) -> None:
    write_json(root / "data" / "manifest.json", m)


def entry_for(m: dict[str, Any], key: str) -> dict[str, Any]:
    src = HF_SOURCES.get(key) or GITHUB_SOURCES.get(key)
    ds = m.setdefault("datasets", {}).setdefault(key, {
        "dataset_id": key,
        "repository": src or "unknown",
        "repository_type": "dataset" if key in HF_SOURCES else "github",
        "source_url": (f"https://huggingface.co/datasets/{src}" if key in HF_SOURCES
                       else f"https://github.com/{src}" if src else "unknown"),
        "source_revision": "unknown", "license": "unknown",
        "license_notes": [], "remote_files_inspected": [], "files_downloaded": [],
        "agent_input_files": [], "evaluation_only_files": [],
        "validation_warnings": [], "validation_errors": [],
    })
    ds.setdefault("files_downloaded", [])
    ds.setdefault("validation_warnings", [])
    ds.setdefault("validation_errors", [])
    return ds


def add_file_record(entry: dict[str, Any], record: dict[str, Any]) -> None:
    records = entry.setdefault("files_downloaded", [])
    key = (record.get("local_path"), record.get("sha256"), record.get("source_revision"))
    records[:] = [r for r in records if (r.get("local_path"), r.get("sha256"), r.get("source_revision")) != key]
    records.append(record)


def ensure_layout(root: Path) -> None:
    for d in DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
    m = load_manifest(root)
    save_manifest(root, m)
    log("Repository layout initialized; existing files were not deleted.")


def import_hf(root: Path):
    # Keep the cache beside the project; it must be set before the first import.
    os.environ.setdefault("HF_HOME", str(root / "data/.cache/huggingface"))
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    try:
        from huggingface_hub import HfApi, hf_hub_download
    except ImportError as e:
        raise RuntimeError("Install dependencies: uv sync") from e
    return HfApi(token=os.environ.get("HF_TOKEN") or None), hf_hub_download


def hf_tree(info: Any) -> list[dict[str, Any]]:
    rows = []
    for s in getattr(info, "siblings", []) or []:
        name = getattr(s, "rfilename", None)
        if not name:
            continue
        size = getattr(s, "size", None)
        if size is None and getattr(s, "lfs", None) is not None:
            lfs = s.lfs
            size = lfs.get("size") if isinstance(lfs, dict) else getattr(lfs, "size", None)
        rows.append({"path": name, "size_bytes": int(size) if size is not None else None})
    return sorted(rows, key=lambda x: x["path"].lower())


def pick_path(files: list[dict[str, Any]], basename: str, preferred: tuple[str, ...] = ()) -> str | None:
    candidates = [x["path"] for x in files if PurePosixPath(x["path"]).name.lower() == basename.lower()]
    for prefix in preferred:
        p = [x for x in candidates if x.lower().startswith(prefix.lower())]
        if p:
            candidates = p
            break
    if not candidates:
        return None
    return sorted(candidates, key=lambda x: (x.count("/"), x.lower()))[0]


def license_from_readme(text: str) -> str:
    # Only use explicit front-matter declarations. Never infer from general prose.
    head = text[:15000]
    match = re.search(r"(?im)^license\s*:\s*['\"]?([^\n'\"]+)", head)
    if match:
        return match.group(1).strip().split(" #", 1)[0].strip()
    return "unknown"


def install_immutable(source: Path, target: Path, root: Path, remote: str,
                      revision: str, source_url: str) -> dict[str, Any]:
    size = source.stat().st_size
    digest = sha256(source)
    chosen = target
    if target.exists():
        if target.stat().st_size == size and sha256(target) == digest:
            status = "reused_verified"
        else:
            chosen = target.parent / "versions" / digest[:12] / target.name
            if chosen.exists():
                if chosen.stat().st_size != size or sha256(chosen) != digest:
                    raise RuntimeError(f"Immutable version conflict; refusing overwrite: {chosen}")
                status = "reused_versioned_verified"
            else:
                chosen.parent.mkdir(parents=True, exist_ok=True)
                tmp = chosen.with_name(chosen.name + ".part")
                shutil.copyfile(source, tmp)
                if tmp.stat().st_size != size or sha256(tmp) != digest:
                    tmp.unlink(missing_ok=True)
                    raise IOError(f"Copy verification failed: {chosen}")
                os.replace(tmp, chosen)
                status = "downloaded_versioned_verified"
    else:
        chosen.parent.mkdir(parents=True, exist_ok=True)
        tmp = chosen.with_name(chosen.name + ".part")
        shutil.copyfile(source, tmp)
        if tmp.stat().st_size != size or sha256(tmp) != digest:
            tmp.unlink(missing_ok=True)
            raise IOError(f"Copy verification failed: {chosen}")
        os.replace(tmp, chosen)
        status = "downloaded_verified"
    return {
        "remote_path": remote, "local_path": rel(chosen, root), "bytes": size,
        "sha256": digest, "hash_source": "locally_computed", "status": status,
        "source_revision": revision, "source_url": source_url,
    }


def inspect_hf(root: Path, m: dict[str, Any], repin: bool = False) -> dict[str, tuple[str, list[dict[str, Any]]]]:
    api, _ = import_hf(root)
    found: dict[str, tuple[str, list[dict[str, Any]]]] = {}
    for key, repo in HF_SOURCES.items():
        log(f"Inspecting Hugging Face dataset {repo}")
        pinned = entry_for(m, key).get("source_revision", "unknown")
        info = api.dataset_info(repo, files_metadata=True,
                                revision=None if repin or pinned == "unknown" else pinned)
        revision = getattr(info, "sha", None) or "unknown"
        files = hf_tree(info)
        card = getattr(info, "card_data", None)
        lic = None
        if card is not None:
            lic = card.get("license") if isinstance(card, dict) else getattr(card, "license", None)
        e = entry_for(m, key)
        e.update({"repository": repo, "repository_type": "dataset",
                  "source_url": f"https://huggingface.co/datasets/{repo}",
                  "source_revision": revision, "license": str(lic) if lic else "unknown",
                  "license_notes": [LICENSE_NOTES[key]] if key in LICENSE_NOTES else [],
                  "inspected_at_utc": now(), "remote_files_inspected": files,
                  "authenticated": bool(os.environ.get("HF_TOKEN"))})
        readme = pick_path(files, "README.md")
        if readme and revision != "unknown":
            _, hf_download = import_hf(root)
            cached = Path(hf_download(repo_id=repo, filename=readme, repo_type="dataset", revision=revision,
                                      token=os.environ.get("HF_TOKEN") or None))
            target = root / "data/raw" / key / f"revision_{revision[:12]}" / safe_rel(readme)
            rec = install_immutable(cached, target, root, readme, revision,
                                     f"https://huggingface.co/datasets/{repo}/blob/{revision}/{readme}")
            add_file_record(e, rec)
            e["dataset_card_path"] = rec["local_path"]
            detected = license_from_readme(cached.read_text(encoding="utf-8", errors="replace"))
            if e["license"] == "unknown" and detected != "unknown":
                e["license"] = detected
        write_json(root / "data/inspection" / f"{key}.json", {
            "repository": repo, "revision": revision, "license": e["license"],
            "files": files, "inspected_at_utc": e["inspected_at_utc"],
        })
        found[key] = (revision, files)
        save_manifest(root, m)
    return found


def github_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def inspect_github(root: Path, m: dict[str, Any], repin: bool = False) -> dict[str, tuple[str, list[dict[str, Any]]]]:
    out = {}
    for key, repo in GITHUB_SOURCES.items():
        log(f"Inspecting GitHub repository {repo}")
        owner, name = repo.split("/", 1)
        meta = github_json(f"https://api.github.com/repos/{owner}/{name}")
        branch = meta.get("default_branch") or "main"
        pinned = entry_for(m, key).get("source_revision", "unknown")
        if repin or pinned == "unknown":
            revision = github_json(f"https://api.github.com/repos/{owner}/{name}/commits/{urllib.parse.quote(branch, safe='')}").get("sha")
        else:
            revision = pinned
        if not revision:
            raise RuntimeError(f"Could not pin commit for {repo}")
        tree = github_json(f"https://api.github.com/repos/{owner}/{name}/git/trees/{revision}?recursive=1")
        files = [{"path": x["path"], "size_bytes": x.get("size")} for x in tree.get("tree", []) if x.get("type") == "blob"]
        e = entry_for(m, key)
        e.update({"repository": repo, "repository_type": "github",
                  "source_url": f"https://github.com/{repo}", "source_revision": revision,
                  "default_branch": branch, "inspected_at_utc": now(),
                  "remote_files_inspected": sorted(files, key=lambda x: x["path"].lower())})
        out[key] = (revision, files)
        write_json(root / "data/inspection" / f"{key}.json", {
            "repository": repo, "revision": revision, "default_branch": branch,
            "license": e.get("license", "unknown"), "files": files, "inspected_at_utc": e["inspected_at_utc"]})
        save_manifest(root, m)
    return out


def expected_hf_files(key: str, files: list[dict[str, Any]]) -> list[str]:
    paths = [x["path"] for x in files]
    selected: list[str] = []
    if key == "vectara_open_ragbench":
        for base in VECTARA_META:
            p = pick_path(files, base, ("official/pdf/arxiv/", "pdf/arxiv/"))
            if not p:
                raise FileNotFoundError(f"Vectara required metadata file missing: {base}")
            selected.append(p)
    elif key == "memoryagentbench":
        for comp in COMPETENCIES:
            matches = [p for p in paths if p.lower().endswith(".parquet") and comp.lower() in PurePosixPath(p).name.lower()]
            if not matches:
                raise FileNotFoundError(f"MemoryAgentBench split missing: {comp}")
            selected.extend(sorted(matches))
    elif key == "longmemeval":
        for base in LONGMEM_FILES:
            p = pick_path(files, base)
            if not p:
                raise FileNotFoundError(f"LongMemEval file missing: {base}")
            selected.append(p)
    elif key == "agent_memory_benchmark":
        for base in ("conversation.json", "questions.json"):
            p = pick_path(files, base)
            if not p:
                raise FileNotFoundError(f"Agent Memory Benchmark file missing: {base}")
            selected.append(p)
    elif key == "omnidocbench":
        p = pick_path(files, "OmniDocBench.json")
        if not p:
            raise FileNotFoundError("OmniDocBench.json missing")
        selected.append(p)
    return sorted(set(selected))


def download_hf_file(root: Path, m: dict[str, Any], key: str, repo: str,
                     revision: str, remote: str) -> dict[str, Any]:
    _, hf_download = import_hf(root)
    cached = Path(hf_download(repo_id=repo, filename=remote, repo_type="dataset", revision=revision,
                              token=os.environ.get("HF_TOKEN") or None))
    target = root / "data/raw" / key / f"revision_{revision[:12]}" / safe_rel(remote)
    record = install_immutable(cached, target, root, remote, revision,
                               f"https://huggingface.co/datasets/{repo}/blob/{revision}/{remote}")
    add_file_record(entry_for(m, key), record)
    save_manifest(root, m)
    return record


def download_github_file(root: Path, m: dict[str, Any], key: str, repo: str,
                         revision: str, remote: str) -> dict[str, Any]:
    owner, name = repo.split("/", 1)
    remote = safe_rel(remote).as_posix()
    url = f"https://raw.githubusercontent.com/{owner}/{name}/{revision}/{urllib.parse.quote(remote, safe='/')}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    target = root / "data/raw" / key / f"revision_{revision[:12]}" / safe_rel(remote)
    target.parent.mkdir(parents=True, exist_ok=True)
    existing = next((r for r in entry_for(m, key).get("files_downloaded", [])
                     if r.get("remote_path") == remote and r.get("source_revision") == revision
                     and r.get("local_path") == rel(target, root)), None)
    if target.is_file() and existing:
        if target.stat().st_size == existing.get("bytes") and sha256(target) == existing.get("sha256"):
            record = dict(existing)
            record["status"] = "reused_verified"
            return record
        raise RuntimeError(f"Existing immutable GitHub file differs from its recorded hash: {target}")
    part = target.with_name(target.name + ".download.part")
    try:
        with urllib.request.urlopen(req, timeout=90) as response, part.open("wb") as out:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        if part.stat().st_size == 0:
            raise IOError("Downloaded zero-byte file")
        # Immutable install compares the freshly downloaded bytes with any existing file.
        rec = install_immutable(part, target, root, remote, revision, url)
        part.unlink(missing_ok=True)
        add_file_record(entry_for(m, key), rec)
        save_manifest(root, m)
        return rec
    except Exception:
        part.unlink(missing_ok=True)
        raise


def preflight_space(root: Path, files: list[dict[str, Any]], selected: list[str]) -> None:
    size_map = {x["path"]: x.get("size_bytes") for x in files}
    expected = sum(int(size_map[p]) for p in selected if size_map.get(p) is not None)
    free = shutil.disk_usage(root).free
    reserve = max(256 * 1024 * 1024, int(expected * 0.15))
    if free < expected + reserve:
        raise RuntimeError(f"Insufficient disk space: estimated {expected:,} bytes + {reserve:,} reserve; free {free:,} bytes")


def download_sources(root: Path, m: dict[str, Any], inspected_hf: dict[str, tuple[str, list[dict[str, Any]]]] | None = None,
                     inspected_gh: dict[str, tuple[str, list[dict[str, Any]]]] | None = None) -> None:
    inspected_hf = inspected_hf or {}
    inspected_gh = inspected_gh or {}
    for key, repo in HF_SOURCES.items():
        revision, files = inspected_hf.get(key, (None, None))
        if not revision:
            e = entry_for(m, key)
            revision = e.get("source_revision")
            files = e.get("remote_files_inspected")
        if not revision or revision == "unknown" or not files:
            raise RuntimeError(f"{key}: run inspect first; no pinned revision/file tree")
        remote_files = expected_hf_files(key, files)
        preflight_space(root, files, remote_files)
        for remote in remote_files:
            log(f"Downloading {key}: {remote}")
            download_hf_file(root, m, key, repo, revision, remote)
        entry_for(m, key)["downloaded_at_utc"] = now()
        save_manifest(root, m)

    # LoCoMo: only README, a licence file if present, and the original data file.
    key, repo = "locomo", GITHUB_SOURCES["locomo"]
    revision, files = inspected_gh.get(key, (None, None))
    if not revision:
        e = entry_for(m, key)
        revision, files = e.get("source_revision"), e.get("remote_files_inspected")
    if not revision or revision == "unknown" or not files:
        raise RuntimeError("LoCoMo: run inspect first; no pinned GitHub revision/file tree")
    paths = [x["path"] for x in files]
    readme = next((p for p in paths if PurePosixPath(p).name.lower() == "readme.md"), None)
    license_file = next((p for p in paths if PurePosixPath(p).name.lower() in {"license", "license.txt", "licence", "licence.txt"}), None)
    data_file = next((p for p in paths if PurePosixPath(p).name.lower() == "locomo10.json"), None)
    if not data_file:
        raise FileNotFoundError("LoCoMo source tree does not contain locomo10.json")
    allow = [p for p in (readme, license_file, data_file) if p]
    size_map = {x["path"]: x.get("size_bytes") for x in files}
    expected = sum(int(size_map[p] or 0) for p in allow)
    if shutil.disk_usage(root).free < expected + max(64 * 1024 * 1024, int(expected * .1)):
        raise RuntimeError("Insufficient disk space for LoCoMo allow-list")
    for remote in allow:
        log(f"Downloading locomo: {remote}")
        download_github_file(root, m, key, repo, revision, remote)
    # Extract licence only from an actual licence file; otherwise unknown.
    e = entry_for(m, key)
    e["license"] = "unknown"
    if license_file:
        lic_path = root / "data/raw/locomo" / f"revision_{revision[:12]}" / safe_rel(license_file)
        e["license_file_path"] = rel(lic_path, root)
        lic_text = lic_path.read_text(encoding="utf-8", errors="replace")
        first = lic_text[:1000].upper()
        if "ATTRIBUTION-NONCOMMERCIAL 4.0" in first or "CC BY-NC" in first:
            e["license"] = "CC-BY-NC-4.0 (verify data-specific terms)"
        elif "MIT LICENSE" in first:
            e["license"] = "MIT"
        elif "APACHE LICENSE" in first and "VERSION 2.0" in first:
            e["license"] = "Apache-2.0"
    e["downloaded_at_utc"] = now()
    save_manifest(root, m)


def locate_raw(root: Path, dataset: str, basename: str) -> Path:
    matches = list((root / "data/raw" / dataset).rglob(basename))
    matches = [p for p in matches if p.is_file() and ".cache" not in p.parts and ".staging" not in p.parts]
    if not matches:
        raise FileNotFoundError(f"Missing raw file {basename} under data/raw/{dataset}")
    # Prefer the currently pinned revision. If several revisions remain and the
    # manifest cannot disambiguate them, fail instead of mixing source versions.
    try:
        current = load_manifest(root).get("datasets", {}).get(dataset, {}).get("source_revision", "unknown")
    except Exception:
        current = "unknown"
    if current and current != "unknown":
        preferred = [p for p in matches if f"revision_{current[:12]}" in p.parts]
        if preferred:
            return sorted(preferred, key=lambda p: p.as_posix())[0]
    if len(matches) > 1:
        raise RuntimeError(f"Multiple source revisions contain {basename} for {dataset}; pin one in data/manifest.json")
    return matches[0]


def qrel_docs(value: Any) -> list[dict[str, Any]]:
    out = []
    if isinstance(value, dict) and "doc_id" in value:
        out.append({"doc_id": str(value["doc_id"]), "section_id": value.get("section_id"),
                    "relevance": value.get("relevance", value.get("score", 1)), "raw": value})
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and "doc_id" in item:
                out.append({"doc_id": str(item["doc_id"]), "section_id": item.get("section_id"),
                            "relevance": item.get("relevance", item.get("score", 1)), "raw": item})
    elif isinstance(value, dict):
        for did, relval in value.items():
            if isinstance(relval, dict) and "doc_id" in relval:
                out.append({"doc_id": str(relval["doc_id"]), "section_id": relval.get("section_id"),
                            "relevance": relval.get("relevance", relval.get("score", 1)), "raw": relval})
            elif isinstance(relval, (int, float)):
                out.append({"doc_id": str(did), "section_id": None, "relevance": relval, "raw": relval})
    return [r for r in out if r["relevance"] is None or float(r["relevance"]) > 0]


def query_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for k in ("query", "question", "text"):
            if isinstance(value.get(k), str):
                return value[k]
    return None


def corpus_remote(files: list[dict[str, Any]], doc_id: str) -> str | None:
    corpus = [r["path"] for r in files if "/corpus/" in ("/" + r["path"].lower()) and r["path"].lower().endswith(".json")]
    exact = [p for p in corpus if PurePosixPath(p).stem == doc_id]
    if exact:
        return sorted(exact)[0]
    normalized = re.sub(r"[^A-Za-z0-9._-]", "_", doc_id)
    relaxed = [p for p in corpus if PurePosixPath(p).stem == normalized]
    return sorted(relaxed)[0] if len(relaxed) == 1 else None


def components(query_docs: dict[str, list[str]]) -> list[dict[str, Any]]:
    parent: dict[str, str] = {}
    def find(x: str) -> str:
        parent.setdefault(x, x)
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]
    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    for docs in query_docs.values():
        for d in docs:
            find(d)
        for d in docs[1:]:
            union(docs[0], d)
    groups: dict[str, set[str]] = defaultdict(set)
    for d in parent:
        groups[find(d)].add(d)
    result = []
    for ds in groups.values():
        qids = sorted(q for q, docs in query_docs.items() if docs and set(docs).issubset(ds))
        result.append({"component_id": min(ds), "doc_ids": sorted(ds), "query_ids": qids})
    return result


def split_components(comps: list[dict[str, Any]], seed: int, fraction: float = .2):
    if len(comps) < 2:
        return comps, []
    target = max(1, round(sum(len(c["doc_ids"]) for c in comps) * fraction))
    ordered = sorted(comps, key=lambda c: stable_key(f"{seed}:{c['component_id']}"))
    test, count = [], 0
    for c in ordered:
        n = len(c["doc_ids"])
        if count < target and abs(target - (count + n)) <= abs(target - count):
            test.append(c); count += n
    if not test:
        test = [ordered[-1]]
    if len(test) == len(comps):
        test.pop()
    test_ids = {c["component_id"] for c in test}
    return [c for c in comps if c["component_id"] not in test_ids], test


class HostRefused(RuntimeError):
    """The PDF host keeps refusing; stop instead of hammering it."""


def download_pdf(url: str, target: Path, delay: float, last_request: list[float], attempts: int = 3) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
        raise ValueError("PDF URL host is not an allowed arXiv host")
    if target.exists():
        with target.open("rb") as f:
            if f.read(5) == b"%PDF-":
                return {"local_path": target, "bytes": target.stat().st_size, "sha256": sha256(target), "status": "reused_verified"}
        raise RuntimeError(f"Existing PDF target is invalid; refusing overwrite: {target.name}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf"})
    part = target.with_name(target.name + ".part")
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(attempts):
        # Every request counts towards the delay, including failed ones.
        wait = delay * 2 ** attempt - (time.monotonic() - last_request[0])
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=90) as response, part.open("wb") as out:
                shutil.copyfileobj(response, out, 1024 * 1024)
                expected = response.headers.get("Content-Length")
            if expected and part.stat().st_size != int(expected):
                raise IOError("Truncated PDF")
            with part.open("rb") as f:
                if f.read(5) != b"%PDF-":
                    raise ValueError("Response did not have a PDF signature")
            digest = sha256(part)
            os.replace(part, target)
            return {"local_path": target, "bytes": target.stat().st_size, "sha256": digest, "status": "downloaded_verified"}
        except urllib.error.HTTPError as ex:
            if ex.code in {403, 429}:
                raise HostRefused(f"HTTP {ex.code}") from ex
            if ex.code < 500 or attempt == attempts - 1:
                raise
        except (OSError, urllib.error.URLError):
            if attempt == attempts - 1:
                raise
        finally:
            last_request[0] = time.monotonic()
            part.unlink(missing_ok=True)
    raise RuntimeError("unreachable")


def build_vectara(root: Path, m: dict[str, Any], max_papers: int, min_questions: int,
                  distractors: int, pdfs: bool, arxiv_delay: float, withheld: int = 100) -> dict[str, Any]:
    key = "vectara_open_ragbench"
    e = entry_for(m, key)
    revision = e.get("source_revision", "unknown")
    if revision == "unknown":
        raise RuntimeError("Vectara source revision is missing; run inspect")
    files = e.get("remote_files_inspected", [])
    root_raw = root / "data/raw" / key / f"revision_{revision[:12]}"
    def metadata(name: str) -> Path:
        remote = pick_path(files, name, ("official/pdf/arxiv/", "pdf/arxiv/"))
        if not remote:
            raise FileNotFoundError(f"Missing remote Vectara metadata: {name}")
        local = root_raw / safe_rel(remote)
        if not local.exists():
            download_hf_file(root, m, key, HF_SOURCES[key], revision, remote)
        return local
    qpath, rpath, apath, upath = (metadata(n) for n in VECTARA_META)
    queries, qrels, answers, urls = map(read_json, (qpath, rpath, apath, upath))
    if not all(isinstance(x, dict) for x in (queries, qrels, answers, urls)):
        raise ValueError("Vectara metadata mappings must be JSON objects; inspect schema before proceeding")
    corpus_paths = [x["path"] for x in files if "/corpus/" in ("/" + x["path"].lower()) and x["path"].lower().endswith(".json")]
    valid: dict[str, list[str]] = {}
    corpus_map: dict[str, str] = {}
    unresolved: list[dict[str, Any]] = []
    all_positive: set[str] = set()
    for qid, raw in qrels.items():
        positives = qrel_docs(raw)
        all_positive.update(x["doc_id"] for x in positives)
        if not positives:
            continue
        if qid not in queries or query_text(queries[qid]) is None:
            unresolved.append({"query_id": str(qid), "reason": "query text missing"}); continue
        if qid not in answers:
            unresolved.append({"query_id": str(qid), "reason": "answer record missing"}); continue
        docs, ok = [], True
        for row in positives:
            did = row["doc_id"]
            rp = corpus_remote(files, did)
            if did not in urls or not rp:
                unresolved.append({"query_id": str(qid), "doc_id": did, "reason": "missing URL or corpus JSON mapping"})
                ok = False
            else:
                docs.append(did); corpus_map[did] = rp
        if ok and docs:
            valid[str(qid)] = sorted(set(docs))
    # Greedy positive-paper coverage, stable seeded tie-break.
    candidates = sorted(valid, key=lambda q: stable_key(f"{SEED}:{q}"))
    selected_q, selected_docs = [], set()
    while len(selected_docs) < max_papers:
        possible = [q for q in candidates if q not in selected_q and (set(valid[q]) - selected_docs)]
        possible.sort(key=lambda q: (-len(set(valid[q]) - selected_docs), stable_key(f"{SEED}:{q}")))
        chosen = next((q for q in possible if len(selected_docs | set(valid[q])) <= max_papers), None)
        if chosen is None: break
        selected_q.append(chosen); selected_docs.update(valid[chosen])
    # Keep every valid question about the selected papers: a larger test set gives tighter intervals.
    selected_q = sorted(q for q in valid if set(valid[q]) <= selected_docs)
    if len(selected_q) < min_questions:
        log(f"WARNING: only {len(selected_q)} questions; target was {min_questions}")
    selected_docs = sorted(selected_docs)
    qdocs = {q: valid[q] for q in selected_q}
    comps = components(qdocs)
    dev_comps, test_comps = split_components(comps, SEED)
    dev_docs = sorted({d for c in dev_comps for d in c["doc_ids"]})
    test_docs = sorted({d for c in test_comps for d in c["doc_ids"]})
    dev_q = sorted({q for c in dev_comps for q in c["query_ids"]})
    test_q = sorted({q for c in test_comps for q in c["query_ids"]})
    if set(dev_docs) & set(test_docs) or set(dev_q) & set(test_q):
        raise RuntimeError("Vectara split leakage detected")

    # Download only selected corpus JSON; preserve raw immutable source files.
    local_corpus = {}
    for did in selected_docs:
        remote = corpus_map[did]
        local = root_raw / safe_rel(remote)
        if not local.exists():
            download_hf_file(root, m, key, HF_SOURCES[key], revision, remote)
        local_corpus[did] = rel(local, root)

    positive_global = all_positive
    global_distractors = sorted(set(str(k) for k in urls) - positive_global,
                                key=lambda x: stable_key(f"{SEED}:global:{x}"))[:distractors]
    for did in global_distractors:
        remote = corpus_remote(files, did)
        if remote:
            if not (root_raw / safe_rel(remote)).exists():
                download_hf_file(root, m, key, HF_SOURCES[key], revision, remote)
            local_corpus[did] = rel(root_raw / safe_rel(remote), root)
        else:
            unresolved.append({"doc_id": did, "reason": "distractor has no corpus JSON"})
    # Source-withheld questions: one per paper outside the corpus, so no gold evidence is indexed.
    withheld_q: dict[str, str] = {}
    for q in candidates:
        if len(withheld_q) >= withheld: break
        if len(valid[q]) == 1 and valid[q][0] not in selected_docs and valid[q][0] not in withheld_q.values():
            withheld_q[q] = valid[q][0]
    withheld_order = sorted(withheld_q, key=lambda q: stable_key(f"{SEED}:withheld:{withheld_q[q]}"))
    withheld_split = {"dev": withheld_order[::2], "test": withheld_order[1::2]}
    pdf_records: dict[str, dict[str, Any]] = {}
    pdf_root = root_raw / "pdfs"
    for did in selected_docs + global_distractors:
        p = pdf_root / f"{did}.pdf"
        if p.exists():
            with p.open("rb") as f:
                if f.read(5) == b"%PDF-":
                    pdf_records[did] = {"local_path": rel(p, root), "bytes": p.stat().st_size,
                                        "sha256": sha256(p), "status": "reused_verified"}
    if pdfs:
        free = shutil.disk_usage(root).free
        if free < 512 * 1024 * 1024:
            raise RuntimeError(f"Less than 512 MiB free before PDF acquisition; free={free:,}")
        last = [time.monotonic() - arxiv_delay]
        for did in selected_docs + global_distractors:
            if did in pdf_records: continue
            url = urls.get(did)
            if not isinstance(url, str):
                unresolved.append({"doc_id": did, "reason": "PDF URL is not a string"}); continue
            try:
                rec = download_pdf(url, pdf_root / f"{did}.pdf", arxiv_delay, last)
                pdf_records[did] = {**rec, "local_path": rel(rec["local_path"], root),
                                    "doc_id": did, "source_url": url, "source_revision": "external-url"}
                file_rec = {"remote_path": f"arxiv_pdf:{did}", "local_path": pdf_records[did]["local_path"],
                            "bytes": rec["bytes"], "sha256": rec["sha256"], "hash_source": "locally_computed",
                            "status": rec["status"], "source_revision": "external-url", "source_url": url}
                add_file_record(e, file_rec); save_manifest(root, m)
            except HostRefused as ex:
                unresolved.append({"doc_id": did, "reason": f"PDF host refused ({ex}); stopped, rerun later"})
                log(f"WARNING: arXiv refused {did} ({ex}); stopping PDF downloads. Rerun later to resume.")
                break
            except Exception as ex:
                unresolved.append({"doc_id": did, "reason": f"PDF download failed: {type(ex).__name__}: {ex}"})
                log(f"WARNING: PDF download failed for {did}: {ex}")

    selected_root = root / "data/selected/vectara_subset"
    eval_root = root / "data/evaluation_only/rag/vectara"
    for split, docs, qids in (("dev", dev_docs, dev_q), ("test", test_docs, test_q)):
        write_json(selected_root / split / "corpus_manifest.json", {
            "split": split, "document_ids": docs,
            "documents": [{"doc_id": d, "corpus_json": local_corpus.get(d),
                           "pdf": pdf_records.get(d, {}).get("local_path"),
                           "label_semantics": "positive/source paper from positive qrels"} for d in docs]})
        write_json(selected_root / split / "question_ids.json", qids)
        write_json(eval_root / f"{split}_queries.json", {q: queries[q] for q in qids})
        write_json(eval_root / f"{split}_answers.json", {q: answers[q] for q in qids if q in answers})
        write_json(eval_root / f"{split}_qrels.json", {q: qrels[q] for q in qids if q in qrels})
        write_json(eval_root / f"{split}_source_mapping.json", {q: {"positive_doc_ids": qdocs[q]} for q in qids})
        write_json(eval_root / f"{split}_source_withheld_queries.json", {
            "label_semantics": "Source paper withheld from the corpus. Expected behaviour: abstain. Not proven unanswerable.",
            "queries": {q: {**queries[q], "withheld_doc_id": withheld_q[q]} for q in withheld_split[split]}})
    write_json(selected_root / "global_distractors_manifest.json", {
        "label_semantics": "Paper with a URL but no positive qrel. The card describes 600 documents irrelevant to all queries; membership of that list is not published per document, so treat as unjudged.",
        "document_ids": global_distractors,
        "documents": [{"doc_id": d, "corpus_json": local_corpus.get(d), "pdf": pdf_records.get(d, {}).get("local_path")} for d in global_distractors]})
    result = {
        "dataset_id": key, "source_repository": HF_SOURCES[key], "source_revision": revision,
        "algorithm": "positive-qrel coverage greedy selection; query-document connected-component split",
        "algorithm_version": VERSION, "seed": SEED,
        "targets": {"positive_papers": max_papers, "questions": min_questions, "global_distractors": distractors},
        "counts": {"selected_positive_papers": len(selected_docs), "selected_questions": len(selected_q),
                   "dev_documents": len(dev_docs), "test_documents": len(test_docs),
                   "dev_questions": len(dev_q), "test_questions": len(test_q),
                   "global_distractors": len(global_distractors),
                   "source_withheld_dev": len(withheld_split["dev"]), "source_withheld_test": len(withheld_split["test"]),
                   "pdfs_available": len(pdf_records), "pdfs_downloaded_or_reused": len(pdf_records)},
        "dev_document_ids": dev_docs, "test_document_ids": test_docs,
        "dev_question_ids": dev_q, "test_question_ids": test_q,
        "unresolved_mappings_or_downloads": unresolved,
        "label_semantics": ["Positive qrels retain source relevance mappings.",
                            "Qrel absence remains unjudged, not negative.",
                            "Global distractors are not query-specific negatives."],
        "pdf_downloads_enabled": pdfs,
    }
    write_json(selected_root / "manifest.json", result)
    e["subset_algorithm"] = result["algorithm"]
    e["subset_seed"] = SEED
    e["counts"] = result["counts"]
    e["label_semantics"] = result["label_semantics"]
    e["validation_warnings"] = []
    if not pdfs:
        e["validation_warnings"].append("Original arXiv PDFs were not requested; JSON corpus and metadata subset only.")
    save_manifest(root, m)
    log(f"Vectara subset: {len(selected_docs)} papers, {len(selected_q)} questions; dev={len(dev_docs)} docs, test={len(test_docs)} docs.")
    return result


def split_rows_by_group(rows: list[dict[str, Any]], group_field: str, seed: int = SEED,
                        test_fraction: float = .2) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[str(row.get(group_field) or row.get("_id"))].append(row)
    names = sorted(groups, key=lambda x: stable_key(f"{seed}:{x}"))
    if len(names) < 2:
        return rows, []
    target = max(1, round(len(rows) * test_fraction))
    test_names, count = set(), 0
    for name in names:
        n = len(groups[name])
        if count < target and abs(target - (count + n)) <= abs(target - count):
            test_names.add(name); count += n
    if not test_names: test_names.add(names[-1])
    if len(test_names) == len(names): test_names.remove(names[-1])
    dev = [r for r in rows if str(r.get(group_field) or r.get("_id")) not in test_names]
    test = [r for r in rows if str(r.get(group_field) or r.get("_id")) in test_names]
    return dev, test


def record_id(row: dict[str, Any], prefix: str, i: int) -> str:
    for k in ("question_id", "task_id", "example_id", "sample_id", "id"):
        if row.get(k) is not None:
            return str(row[k])
    return f"{prefix}-{i:05d}-{stable_key(json.dumps(row, sort_keys=True, ensure_ascii=False, default=str))[:10]}"


def opaque_id(prefix: str, value: str) -> str:
    """Source IDs can reveal labels (e.g. '_abs', 'answer_'), so agent inputs use hashes."""
    return f"{prefix}-{stable_key(f'{SEED}:{value}')[:12]}"


def longmem_groups(rows: list[dict[str, Any]]) -> dict[str, str]:
    """Group questions that share evidence sessions or a base question."""
    links = {str(r["question_id"]): [f"q:{str(r['question_id']).removesuffix('_abs')}"]
             + [f"s:{x}" for x in r.get("answer_session_ids", [])] for r in rows}
    return {q: c["component_id"] for c in components(links) for q in c["query_ids"]}


def make_longmem(root: Path, oracle: Path, s_file: Path) -> dict[str, Any]:
    sources = {"oracle": json_rows(oracle), "s": json_rows(s_file)}
    # One split for both conditions, so a question is never dev in one and test in the other.
    unique = {str(r["question_id"]): r for rows in sources.values() for r in rows}
    groups = longmem_groups(list(unique.values()))
    _, test = split_rows_by_group([{"_id": q, "_group": groups[q]} for q in sorted(unique)], "_group")
    test_ids = {r["_id"] for r in test}
    summary: dict[str, Any] = {}
    sessions_by_split: dict[str, set[str]] = {"dev": set(), "test": set()}
    for condition, source in (("oracle", oracle), ("s", s_file)):
        inputs: dict[str, list] = {"dev": [], "test": []}
        golds: dict[str, list] = {"dev": [], "test": []}
        for row in sources[condition]:
            qid = str(row["question_id"])
            split = "test" if qid in test_ids else "dev"
            ids, dates, sessions = row["haystack_session_ids"], row["haystack_dates"], row["haystack_sessions"]
            if not len(ids) == len(dates) == len(sessions):
                raise ValueError(f"LongMemEval {condition}: session fields differ in length for one record")
            neutral = [f"s{n:04d}" for n in range(len(ids))]
            hid = opaque_id("lme", qid)
            inputs[split].append({"source_id": hid, "sessions": [
                {"session_id": n, "date": d, "turns": [{"role": t["role"], "content": t["content"]} for t in turns]}
                for n, d, turns in zip(neutral, dates, sessions)]})
            gold = {k: v for k, v in row.items() if k not in {"haystack_sessions", "haystack_dates", "haystack_session_ids"}}
            evidence = set(row.get("answer_session_ids", []))
            gold["evidence_session_ids"] = [n for n, x in zip(neutral, ids) if x in evidence]
            gold["evidence_turns"] = [[n, i] for n, turns in zip(neutral, sessions)
                                      for i, t in enumerate(turns) if t.get("has_answer")]
            gold["session_id_map"] = dict(zip(neutral, ids))
            golds[split].append({"source_id": hid, "evaluation": gold})
            sessions_by_split[split].update(ids)
        sel = root / "data/selected/memory_subsets/longmemeval" / condition / "agent_inputs"
        ev = root / "data/evaluation_only/memory/longmemeval" / condition
        for split in ("dev", "test"):
            write_jsonl(sel / f"{split}.jsonl", inputs[split])
            write_jsonl(ev / f"{split}.jsonl", golds[split])
        summary[condition] = {
            "condition": condition, "source_file": rel(source, root), "seed": SEED,
            "split_unit": "questions linked by shared evidence sessions or base question; same split in both conditions",
            "counts": {"records": len(sources[condition]), "dev": len(inputs["dev"]), "test": len(inputs["test"]),
                       "abstention": sum(str(r["question_id"]).endswith("_abs") for r in sources[condition])},
            "excluded_from_agent_inputs": ["question fields", "answer", "has_answer", "original session and question IDs"],
        }
    summary["sessions_shared_by_dev_and_test"] = len(sessions_by_split["dev"] & sessions_by_split["test"])
    write_json(root / "data/selected/memory_subsets/longmemeval/manifest.json", summary)
    return summary


def make_locomo(root: Path, source: Path) -> dict[str, Any]:
    rows = json_rows(source)
    prepared = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict): continue
        sid = str(row.get("sample_id") or row.get("id") or f"locomo-{i:02d}")
        conv = row.get("conversation")
        if conv is None:
            # Do not expose a complete row if the conversation field is unknown.
            evaluation = row
            conv = None
        else:
            evaluation = {k: v for k, v in row.items() if k != "conversation"}
        prepared.append({"_id": sid, "_group": sid, "conversation": conv, "evaluation": evaluation})
    dev, test = split_rows_by_group(prepared, "_group")
    sel = root / "data/selected/memory_subsets/locomo"
    ev = root / "data/evaluation_only/memory/locomo"
    write_jsonl(sel / "agent_inputs/dev.jsonl", [{"sample_id": r["_id"], "conversation": r["conversation"]}
                                                  for r in dev if r["conversation"] is not None])
    write_jsonl(sel / "agent_inputs/test.jsonl", [{"sample_id": r["_id"], "conversation": r["conversation"]}
                                                   for r in test if r["conversation"] is not None])
    write_jsonl(ev / "dev.jsonl", [{"sample_id": r["_id"], **r["evaluation"]} for r in dev])
    write_jsonl(ev / "test.jsonl", [{"sample_id": r["_id"], **r["evaluation"]} for r in test])
    result = {"source_file": rel(source, root), "seed": SEED, "split_unit": "complete conversation/sample ID",
              "counts": {"conversations": len(prepared), "dev": len(dev), "test": len(test)},
              "dev_sample_ids": [r["_id"] for r in dev], "test_sample_ids": [r["_id"] for r in test],
              "agent_input_files": [rel(sel / "agent_inputs/dev.jsonl", root), rel(sel / "agent_inputs/test.jsonl", root)],
              "evaluation_only_files": [rel(ev / "dev.jsonl", root), rel(ev / "test.jsonl", root)]}
    write_json(sel / "manifest.json", result)
    return result


def make_agent_memory_benchmark(root: Path) -> dict[str, Any]:
    conv = locate_raw(root, "agent_memory_benchmark", "conversation.json")
    questions = locate_raw(root, "agent_memory_benchmark", "questions.json")
    sel = root / "data/selected/memory_subsets/agent_memory_benchmark/agent_inputs"
    ev = root / "data/evaluation_only/memory/agent_memory_benchmark"
    # The source stores labels (hidden_facts) beside the turns, so only known-safe fields pass.
    target = sel / "conversation.json"
    turns = json_rows(conv)
    write_json(target, [{k: t[k] for k in ("turn", "role", "content")} for t in turns])
    gold_target = ev / "conversation_labels.json"
    write_json(gold_target, [{k: v for k, v in t.items() if k not in {"role", "content"}} for t in turns])
    qtarget = ev / "questions.json"
    if not qtarget.exists() or sha256(qtarget) != sha256(questions):
        qtarget.parent.mkdir(parents=True, exist_ok=True)
        tmp = qtarget.with_name(qtarget.name + ".tmp")
        shutil.copyfile(questions, tmp); os.replace(tmp, qtarget)
    result = {"classification": "small smoke-test benchmark", "source_conversation": rel(conv, root),
              "source_questions": rel(questions, root), "conversation_agent_input": rel(target, root),
              "questions_evaluation_only": rel(qtarget, root),
              "counts": {"turns": len(turns), "question_records": len(json_rows(questions))},
              "agent_input_files": [rel(target, root)], "evaluation_only_files": [rel(qtarget, root), rel(gold_target, root)]}
    write_json(root / "data/selected/memory_subsets/agent_memory_benchmark/manifest.json", result)
    return result


def link_overlapping_contexts(records: list[dict[str, Any]], size: int = 300) -> None:
    """Put records whose contexts share a long passage in one group; exact hashes miss longer variants."""
    texts = [str(r["input"].get("context", "")) for r in records]
    links = {str(i): [str(i)] for i in range(len(texts))}
    for i, a in enumerate(texts):
        # Skip the start of the text: contexts often open with the same instructions.
        probes = [a[int(len(a) * f):][:size] for f in (.25, .5, .75)]
        for j, b in enumerate(texts):
            if i != j and any(len(p) == size and p in b for p in probes):
                links[str(i)].append(str(j))
    for c in components(links):
        for q in c["query_ids"]:
            records[int(q)]["_group"] = f"ctx-{c['component_id']}"


def make_memoryagentbench(root: Path, reserved: frozenset[str] = frozenset()) -> dict[str, Any]:
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        raise RuntimeError("pyarrow is required for MemoryAgentBench subset generation. Run: uv sync") from e
    revision = entry_for(load_manifest(root), "memoryagentbench").get("source_revision", "unknown")
    raw_files = sorted((root / "data/raw/memoryagentbench" / f"revision_{revision[:12]}").rglob("*.parquet"))
    if not raw_files:
        raise FileNotFoundError("No MemoryAgentBench Parquet files found")
    input_keys = {"context", "history", "conversation", "sessions", "session", "haystack_sessions",
                  "dialogue", "dialogues", "dialogue_history", "messages", "memory", "memories",
                  "observations", "facts", "documents", "memory_stream", "prior_interactions"}
    eval_keys = {"question", "query", "answer", "ground_truth", "expected_answer", "target", "label",
                 "evidence", "evidence_ids", "answer_session_ids", "evidence_session_ids", "question_type",
                 "rationale", "explanation", "reference_answer"}
    id_keys = {"id", "task_id", "example_id", "question_id", "sample_id", "conversation_id"}
    result = {"seed": SEED, "competencies": {}}
    for src in raw_files:
        comp = next((c for c in COMPETENCIES if c.lower() in src.name.lower()), "unknown")
        table = pq.ParquetFile(src)
        records = []
        unknown_names = set()
        for i, raw in enumerate(r for b in table.iter_batches(batch_size=16) for r in b.to_pylist()):
            row = dict(raw)
            inp, gold = {}, {}
            for k, value in row.items():
                low = str(k).lower()
                if low in input_keys:
                    inp[k] = value
                else:
                    gold[k] = value
                    if low not in eval_keys | id_keys:
                        unknown_names.add(str(k))
            sid = opaque_id("mab", record_id(row, comp, i))
            # Group identical agent-visible context together even when question IDs differ.
            # Fall back to explicit conversation/history identifiers, then the row ID.
            group = (stable_key(json.dumps(inp, sort_keys=True, ensure_ascii=False, default=str))
                     if inp else str(row.get("conversation_id") or row.get("history_id") or sid))
            records.append({"_id": sid, "_group": group, "input": inp, "gold": gold})
        link_overlapping_contexts(records)
        # Rows built from LongMemEval test questions must not be used for tuning.
        held = {r["_group"] for r in records
                if reserved & set((r["gold"].get("metadata") or {}).get("question_ids") or [])}
        dev, test = split_rows_by_group([r for r in records if r["_group"] not in held], "_group")
        test += [r for r in records if r["_group"] in held]
        sel = root / "data/selected/memory_subsets/memoryagentbench" / comp / "agent_inputs"
        ev = root / "data/evaluation_only/memory/memoryagentbench" / comp
        write_jsonl(sel / "dev.jsonl", [{"source_id": r["_id"], **r["input"]} for r in dev if r["input"]])
        write_jsonl(sel / "test.jsonl", [{"source_id": r["_id"], **r["input"]} for r in test if r["input"]])
        write_jsonl(ev / "dev.jsonl", [{"source_id": r["_id"], "fields": r["gold"]} for r in dev])
        write_jsonl(ev / "test.jsonl", [{"source_id": r["_id"], "fields": r["gold"]} for r in test])
        result["competencies"][comp] = {
            "source_file": rel(src, root), "rows": len(records), "independent_context_groups": len({r["_group"] for r in records}),
            "rows_moved_to_test_for_longmemeval": sum(r["_group"] in held for r in records),
            "diagnostic_only": not test or len({r["_group"] for r in records}) < 10, "dev_rows": len(dev), "test_rows": len(test),
            "dev_agent_input_rows": sum(bool(r["input"]) for r in dev),
            "test_agent_input_rows": sum(bool(r["input"]) for r in test),
            "source_schema_fields": table.schema.names,
            "unknown_fields_routed_to_evaluation_only": sorted(unknown_names),
            "agent_input_files": [rel(sel / "dev.jsonl", root), rel(sel / "test.jsonl", root)],
            "evaluation_only_files": [rel(ev / "dev.jsonl", root), rel(ev / "test.jsonl", root)],
        }
    write_json(root / "data/selected/memory_subsets/memoryagentbench/manifest.json", result)
    return result


def build_omnidoc(root: Path, m: dict[str, Any], pages: int) -> dict[str, Any]:
    """Pick a small page sample, spread evenly over document types."""
    key = "omnidocbench"
    e = entry_for(m, key)
    revision = e["source_revision"]
    remote = {PurePosixPath(f["path"]).name: f["path"] for f in e["remote_files_inspected"] if f["path"].startswith("images/")}
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in read_json(locate_raw(root, key, "OmniDocBench.json")):
        name = PurePosixPath(row["page_info"]["image_path"]).name
        if name in remote:
            by_type[str(row["page_info"].get("page_attribute", {}).get("data_source", "unknown"))].append(row)
    for rows in by_type.values():
        rows.sort(key=lambda r: stable_key(f"{SEED}:{r['page_info']['image_path']}"))
    chosen: list[tuple[str, str, dict[str, Any]]] = []
    depth = 0
    while len(chosen) < pages and any(len(r) > depth for r in by_type.values()):
        # Alternate inside each type, so every type reaches both splits.
        chosen += [(t, ("dev", "test")[(i + depth) % 2], by_type[t][depth])
                   for i, t in enumerate(sorted(by_type)) if len(by_type[t]) > depth]
        depth += 1
    chosen = chosen[:pages]
    index, gold = [], {"dev": [], "test": []}
    for kind, split, row in chosen:
        name = PurePosixPath(row["page_info"]["image_path"]).name
        rec = download_hf_file(root, m, key, HF_SOURCES[key], revision, remote[name])
        index.append({"page_id": name, "split": split, "image": rec["local_path"]})
        gold[split].append({"page_id": name, "document_type": kind, "annotation": row})
    for split, rows in gold.items():
        write_jsonl(root / "data/evaluation_only/docs/omnidocbench" / f"{split}.jsonl", rows)
    result = {"source_revision": revision, "seed": SEED, "algorithm_version": VERSION, "pages": index,
              "counts": {"pages": len(index), "dev": len(gold["dev"]), "test": len(gold["test"]), "document_types": len(by_type)},
              "known_limitations": ["Diagnostic sample; not comparable with published OmniDocBench scores."]}
    write_json(root / "data/selected/omnidocbench/manifest.json", result)
    e["counts"] = result["counts"]
    save_manifest(root, m)
    return result


def build_memory_subsets(root: Path, m: dict[str, Any]) -> None:
    summaries = {}
    make_longmem(root, *(locate_raw(root, "longmemeval", n) for n in LONGMEM_FILES))
    summaries["agent_memory_benchmark"] = make_agent_memory_benchmark(root)
    summaries["memoryagentbench"] = make_memoryagentbench(root, frozenset(
        r["evaluation"]["question_id"]
        for r in json_rows(root / "data/evaluation_only/memory/longmemeval/s/test.jsonl")))
    source = locate_raw(root, "locomo", "locomo10.json")
    summaries["locomo"] = make_locomo(root, source)
    save_manifest(root, m)


def scan_artifacts(root: Path, m: dict[str, Any]) -> None:
    """Rebuild artifact path lists from the filesystem, never trust stale report lists."""
    for key in m.get("datasets", {}):
        e = m["datasets"][key]
        e["agent_input_files"] = []
        e["evaluation_only_files"] = []
    mapping = {
        "vectara_open_ragbench": ("data/selected/vectara_subset", "data/evaluation_only/rag/vectara"),
        "memoryagentbench": ("data/selected/memory_subsets/memoryagentbench", "data/evaluation_only/memory/memoryagentbench"),
        "longmemeval": ("data/selected/memory_subsets/longmemeval", "data/evaluation_only/memory/longmemeval"),
        "agent_memory_benchmark": ("data/selected/memory_subsets/agent_memory_benchmark", "data/evaluation_only/memory/agent_memory_benchmark"),
        "locomo": ("data/selected/memory_subsets/locomo", "data/evaluation_only/memory/locomo"),
        "omnidocbench": ("data/selected/omnidocbench", "data/evaluation_only/docs/omnidocbench"),
    }
    for key, (selected, evaluation) in mapping.items():
        e = entry_for(m, key)
        sp, ep = root / selected, root / evaluation
        e["agent_input_files"] = [rel(p, root) for p in sorted(sp.rglob("*")) if p.is_file() and p.suffix.lower() in {".json", ".jsonl"} and "manifest" not in p.name]
        e["evaluation_only_files"] = [rel(p, root) for p in sorted(ep.rglob("*")) if p.is_file() and p.suffix.lower() in {".json", ".jsonl"}]


def git_ignore_check(root: Path) -> tuple[bool, str]:
    git = shutil.which("git")
    if not git:
        return False, "git executable unavailable"
    probe = subprocess.run([git, "rev-parse", "--is-inside-work-tree"], cwd=root,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if probe.returncode != 0:
        return True, "SKIPPED (project root is not inside a Git worktree)"
    checks = ["data/raw/__ignore_probe__", "data/selected/__ignore_probe__",
              "data/normalized/__ignore_probe__", "data/evaluation_only/__ignore_probe__"]
    failures = []
    for item in checks:
        proc = subprocess.run([git, "check-ignore", "-q", item], cwd=root,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if proc.returncode != 0:
            failures.append(item)
    return not failures, ("all generated-data directories are ignored" if not failures else "not ignored: " + ", ".join(failures))


def find_gold(value: Any) -> set[str]:
    """Return gold keys and label-revealing IDs found at any depth."""
    found: set[str] = set()
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            for k, v in item.items():
                if str(k).lower() in GOLD_KEYS:
                    found.add(str(k))
                if str(k).endswith("_id") and isinstance(v, str) and (v.startswith("answer_") or v.endswith("_abs")):
                    found.add(f"{k}=<label-revealing id>")
                stack.append(v)
        elif isinstance(item, list):
            stack.extend(item)
    return found


def validate(root: Path, m: dict[str, Any]) -> list[str]:
    errors = []
    # Verify every manifest-recorded download.
    for key, e in m.get("datasets", {}).items():
        for r in e.get("files_downloaded", []):
            local = r.get("local_path")
            if not local:
                errors.append(f"{key}: download entry has no local_path"); continue
            p = root / safe_rel(local)
            if not p.is_file():
                errors.append(f"{key}: missing file {local}"); continue
            if p.stat().st_size != r.get("bytes"):
                errors.append(f"{key}: byte size mismatch {local}")
            if sha256(p) != r.get("sha256"):
                errors.append(f"{key}: SHA-256 mismatch {local}")
    # No unfinished temp file can be treated as completed.
    for pattern in ("*.part", "*.tmp"):
        for p in (root / "data").rglob(pattern):
            errors.append(f"Temporary file remains: {rel(p, root)}")
    # JSON/JSONL artifacts parse in raw, selected and evaluation-only stores.
    for base in (root / "data/raw", root / "data/selected", root / "data/evaluation_only"):
        if not base.exists(): continue
        for p in base.rglob("*.json"):
            if ".cache" in p.parts or ".staging" in p.parts: continue
            try: read_json(p)
            except Exception as ex: errors.append(f"Invalid JSON {rel(p, root)}: {ex}")
        for p in base.rglob("*.jsonl"):
            try: json_rows(p)
            except Exception as ex: errors.append(f"Invalid JSONL {rel(p, root)}: {ex}")
    # Vectara split overlap and qrel/question consistency.
    vm = root / "data/selected/vectara_subset/manifest.json"
    if vm.exists():
        v = read_json(vm)
        if set(v.get("dev_document_ids", [])) & set(v.get("test_document_ids", [])):
            errors.append("Vectara dev/test document overlap")
        if set(v.get("dev_question_ids", [])) & set(v.get("test_question_ids", [])):
            errors.append("Vectara dev/test question overlap")
        if v.get("counts", {}).get("selected_questions", 0) < 1:
            errors.append("Vectara subset has no selected questions")
        if not v.get("dev_document_ids") or not v.get("test_document_ids"):
            errors.append("Vectara subset has an empty dev or test document split")
        if not v.get("dev_question_ids") or not v.get("test_question_ids"):
            errors.append("Vectara subset has an empty dev or test question split")
    # Ensure no eval-only path listed as agent input (derived from actual tree).
    for key, e in m.get("datasets", {}).items():
        for p in e.get("agent_input_files", []):
            if "evaluation_only" in p.replace("\\", "/"):
                errors.append(f"{key}: evaluation-only path exposed as agent input: {p}")
    # Required memory split artifacts must exist in both stores.
    required = [
        "data/selected/omnidocbench/manifest.json",
        "data/evaluation_only/docs/omnidocbench/dev.jsonl",
        "data/evaluation_only/docs/omnidocbench/test.jsonl",
        "data/selected/memory_subsets/longmemeval/oracle/agent_inputs/dev.jsonl",
        "data/selected/memory_subsets/longmemeval/oracle/agent_inputs/test.jsonl",
        "data/selected/memory_subsets/longmemeval/s/agent_inputs/dev.jsonl",
        "data/selected/memory_subsets/longmemeval/s/agent_inputs/test.jsonl",
        "data/evaluation_only/memory/longmemeval/oracle/dev.jsonl",
        "data/evaluation_only/memory/longmemeval/oracle/test.jsonl",
        "data/evaluation_only/memory/longmemeval/s/dev.jsonl",
        "data/evaluation_only/memory/longmemeval/s/test.jsonl",
        "data/selected/memory_subsets/locomo/agent_inputs/dev.jsonl",
        "data/selected/memory_subsets/locomo/agent_inputs/test.jsonl",
        "data/evaluation_only/memory/locomo/dev.jsonl",
        "data/evaluation_only/memory/locomo/test.jsonl",
        "data/selected/memory_subsets/agent_memory_benchmark/agent_inputs/conversation.json",
        "data/evaluation_only/memory/agent_memory_benchmark/questions.json",
    ]
    for comp in COMPETENCIES:
        required.extend([
            f"data/selected/memory_subsets/memoryagentbench/{comp}/agent_inputs/dev.jsonl",
            f"data/selected/memory_subsets/memoryagentbench/{comp}/agent_inputs/test.jsonl",
            f"data/evaluation_only/memory/memoryagentbench/{comp}/dev.jsonl",
            f"data/evaluation_only/memory/memoryagentbench/{comp}/test.jsonl",
        ])
    for item in required:
        if not (root / item).is_file():
            errors.append(f"Required subset artifact is missing: {item}")
    for p in sorted((root / "data/selected/memory_subsets").rglob("agent_inputs/*.json*")):
        rows = json_rows(p)
        if not rows:
            errors.append(f"Agent-input file is empty: {rel(p, root)}")
        leaked = sorted(find_gold(rows))
        if leaked:
            errors.append(f"Gold leakage in {rel(p, root)}: {leaked}")
    # Git ignore.
    ok, message = git_ignore_check(root)
    if not ok:
        errors.append("Git ignore check failed: " + message)
    return errors


def git_status(root: Path) -> str:
    git = shutil.which("git")
    if not git: return "unavailable"
    try:
        p = subprocess.run([git, "status", "--short"], cwd=root, capture_output=True, text=True, timeout=15)
        return p.stdout.strip() or "clean"
    except Exception as e:
        return f"error: {type(e).__name__}"


def file_inventory(root: Path, base: Path) -> list[dict[str, Any]]:
    out = []
    if not base.exists(): return out
    for p in sorted(base.rglob("*")):
        if p.is_file() and ".cache" not in p.parts and p.suffix not in {".part", ".tmp"}:
            out.append({"path": rel(p, root), "bytes": p.stat().st_size, "sha256": sha256(p)})
    return out


def count_jsonl(path: Path) -> int:
    if not path.exists(): return 0
    with path.open("r", encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


def reconcile_manifest(root: Path, m: dict[str, Any]) -> None:
    scan_artifacts(root, m)
    for key in list(m.get("datasets", {})):
        e = m["datasets"][key]
        # Never rewrite recorded hashes here: validation must compare current
        # bytes against the immutable values captured at acquisition time.
        e["validation_status"] = "not_run"
    m["artifacts"] = {
        "raw_files": file_inventory(root, root / "data/raw"),
        "selected_files": file_inventory(root, root / "data/selected"),
        "evaluation_only_files": file_inventory(root, root / "data/evaluation_only"),
    }
    save_manifest(root, m)


def summarize_memory(root: Path, key: str) -> dict[str, Any]:
    base = root / "data/selected/memory_subsets" / key
    evalbase = root / "data/evaluation_only/memory" / key
    return {
        "agent_input_files": [rel(p, root) for p in sorted(base.rglob("*")) if p.is_file() and "manifest" not in p.name],
        "evaluation_only_files": [rel(p, root) for p in sorted(evalbase.rglob("*")) if p.is_file()],
    }


def generate_report(root: Path, m: dict[str, Any], errors: list[str]) -> Path:
    # Report facts are computed from current files, not copied from stale lists.
    scan_artifacts(root, m)
    disk = shutil.disk_usage(root)
    git_ignore_ok, git_ignore_msg = git_ignore_check(root)
    datasets = m.get("datasets", {})
    vpath = root / "data/selected/vectara_subset/manifest.json"
    v = read_json(vpath) if vpath.exists() else {}
    loc_manifest = root / "data/selected/memory_subsets/locomo/manifest.json"
    loc = read_json(loc_manifest) if loc_manifest.exists() else {}
    long_manifest = root / "data/selected/memory_subsets/longmemeval/manifest.json"
    long_summary = read_json(long_manifest) if long_manifest.exists() else {}
    mab_manifest = root / "data/selected/memory_subsets/memoryagentbench/manifest.json"
    mab_summary = read_json(mab_manifest) if mab_manifest.exists() else {}
    amb_manifest = root / "data/selected/memory_subsets/agent_memory_benchmark/manifest.json"
    amb_summary = read_json(amb_manifest) if amb_manifest.exists() else {}
    limitations_pre = []
    if not v:
        limitations_pre.append("Vectara subset manifest is missing.")
    elif not v.get("pdf_downloads_enabled"):
        limitations_pre.append("Original Vectara PDFs were not requested.")
    elif v.get("counts", {}).get("pdfs_downloaded_or_reused", 0) < (v.get("counts", {}).get("selected_positive_papers", 0) + v.get("counts", {}).get("global_distractors", 0)):
        limitations_pre.append("Some selected Vectara PDFs are missing or failed to download.")
    if not loc:
        limitations_pre.append("LoCoMo subset manifest is missing.")
    if not long_summary:
        limitations_pre.append("LongMemEval subset manifest is missing.")
    if not mab_summary:
        limitations_pre.append("MemoryAgentBench subset manifest is missing.")
    if not amb_summary:
        limitations_pre.append("Agent Memory Benchmark subset manifest is missing.")
    for key, dataset_entry_data in datasets.items():
        limitations_pre.extend(f"{key}: {warning}" for warning in dataset_entry_data.get("validation_warnings", []))
    if loc and loc.get("counts", {}).get("dev", 0) + loc.get("counts", {}).get("test", 0) < 10:
        limitations_pre.append("LoCoMo split does not include all ten expected conversations; inspect the source schema.")
    if "agent_memory_companion" in datasets:
        limitations_pre.append("Legacy agent_memory_companion metadata exists from an earlier run; it is outside the five-source v2 scope and was left untouched.")
    if long_summary:
        limitations_pre.append(f"LongMemEval: {long_summary['sessions_shared_by_dev_and_test']} filler sessions appear in both dev and test. Evidence sessions do not.")
    small = [c for c, d in mab_summary.get("competencies", {}).items() if d["diagnostic_only"]]
    if small:
        limitations_pre.append("MemoryAgentBench: fewer than 10 independent contexts, so diagnostic only: " + ", ".join(small) + ". Rows that reuse LongMemEval test questions are kept in test.")
    if loc:
        limitations_pre.append("LoCoMo: ten conversations, so only two in test. Results cannot support strong claims.")
    if v:
        limitations_pre.append(f"Vectara: the test split has {v['counts']['test_documents']} papers. Withheld-source questions are not proven unanswerable.")
    limitations_pre += [f"{k}: {n}" for k, e in datasets.items() for n in e.get("license_notes", [])]
    status = "BLOCKED" if errors else ("PASS WITH LIMITATIONS" if limitations_pre else "PASS")
    lines = [
        "# Dataset Acquisition Report", "",
        "**Project:** AI Knowledge & Memory Engine  ", f"**Run date:** {datetime.now().date().isoformat()}  ",
        f"**Tooling version:** {VERSION}  ",
        f"**Status:** {status}  ",
        "", "## 1. Executive summary", "",
        f"- Sources registered: {len(datasets)}.",
        f"- Raw files currently present: {len(m.get('artifacts', {}).get('raw_files', []))}.",
        f"- Selected artifacts currently present: {len(m.get('artifacts', {}).get('selected_files', []))}.",
        f"- Evaluation-only artifacts currently present: {len(m.get('artifacts', {}).get('evaluation_only_files', []))}.",
        f"- Validation errors: {len(errors)}.",
        "- This utility did not run model evaluation or implement any AI engine.",
        "", "## 2. Environment", "",
        f"- OS: {platform.platform()}.", f"- Python: {platform.python_version()}.",
        f"- huggingface_hub: {package_version('huggingface_hub')}.",
        f"- pyarrow: {package_version('pyarrow')}.",
        f"- Free disk at report time: {disk.free:,} bytes.",
        f"- HF authentication: {'configured (token value not recorded)' if os.environ.get('HF_TOKEN') else 'public/unauthenticated'}.",
        f"- Changed files in Git: {len([x for x in git_status(root).splitlines() if x != 'clean'])}.", f"- Git ignore: {'PASS' if git_ignore_ok and not git_ignore_msg.startswith('SKIPPED') else 'SKIPPED' if git_ignore_ok else 'FAIL'} — {git_ignore_msg}.",
        "", "## 3. Source inspection", "",
        "| Dataset | Repository / revision | Licence | Files inspected | Notes |",
        "|---|---|---|---:|---|",
    ]
    for key in sorted(datasets):
        e = datasets[key]
        repo_rev = f"{e.get('repository', 'unknown')} / {e.get('source_revision', 'unknown')}"
        notes = "; ".join(e.get("validation_warnings", [])) or "—"
        lines.append(f"| {key} | `{repo_rev}` | `{e.get('license', 'unknown')}` | {len(e.get('remote_files_inspected', []))} | {notes.replace('|', '/')} |")
    lines += ["", "## 4. Downloads", "", "| Dataset | File | Bytes | SHA-256 | Status |", "|---|---|---:|---|---|"]
    any_download = False
    for key in sorted(datasets):
        for r in datasets[key].get("files_downloaded", []):
            any_download = True
            lines.append(f"| {key} | `{r.get('local_path','unknown')}` | {r.get('bytes','?')} | `{r.get('sha256','unknown')}` | {r.get('status','unknown')} |")
    if not any_download: lines.append("| — | No recorded downloads | — | — | — |")
    lines += ["", "## 5. Vectara subset", ""]
    if v:
        counts = v.get("counts", {})
        for label, key in [("Selected positive/source papers", "selected_positive_papers"),
                           ("Selected questions", "selected_questions"), ("Dev documents", "dev_documents"),
                           ("Test documents", "test_documents"), ("Dev questions", "dev_questions"),
                           ("Test questions", "test_questions"), ("Global distractors", "global_distractors"),
                           ("PDFs available locally", "pdfs_downloaded_or_reused")]:
            lines.append(f"- {label}: {counts.get(key, 0)}")
        lines.append(f"- Seed: {v.get('seed', 'unknown')}")
        lines.append(f"- Algorithm: {v.get('algorithm', 'unknown')}")
        lines.append(f"- PDF downloads enabled: {v.get('pdf_downloads_enabled', False)}")
        lines.append(f"- Unresolved mappings/downloads: {len(v.get('unresolved_mappings_or_downloads', []))}")
    else:
        lines.append("- Vectara subset manifest not present.")
    omni = root / "data/selected/omnidocbench/manifest.json"
    if omni.exists():
        lines += ["", "### OmniDocBench page sample", "", f"- Counts: {json.dumps(read_json(omni)['counts'])}"]
    lines += ["", "## 6. Memory datasets", ""]
    for key in ("memoryagentbench", "longmemeval", "agent_memory_benchmark", "locomo"):
        files = summarize_memory(root, key)
        lines.append(f"### {key}")
        if key == "locomo" and loc:
            lines.append(f"- Counts: {json.dumps(loc.get('counts', {}), ensure_ascii=False)}")
        elif key == "longmemeval" and long_summary:
            for condition in ("oracle", "s"):
                if condition in long_summary:
                    lines.append(f"- {condition} counts: {json.dumps(long_summary[condition].get('counts', {}), ensure_ascii=False)}")
        elif key == "memoryagentbench" and mab_summary:
            for competency, detail in mab_summary.get("competencies", {}).items():
                lines.append(f"- {competency}: rows={detail.get('rows')}, dev={detail.get('dev_rows')}, test={detail.get('test_rows')}, agent-input rows={detail.get('dev_agent_input_rows', 0) + detail.get('test_agent_input_rows', 0)}")
        elif key == "agent_memory_benchmark" and amb_summary:
            lines.append(f"- Counts: {json.dumps(amb_summary.get('counts', {}), ensure_ascii=False)}")
        lines.append(f"- Agent-input artifacts present: {len(files['agent_input_files'])}")
        for p in files["agent_input_files"]: lines.append(f"  - `{p}`")
        lines.append(f"- Evaluation-only artifacts present: {len(files['evaluation_only_files'])}")
        for p in files["evaluation_only_files"]: lines.append(f"  - `{p}`")
        if key == "locomo" and loc:
            lines.append(f"- Conversation counts: {json.dumps(loc.get('counts', {}), ensure_ascii=False)}")
        lines.append("")
    lines += ["## 7. Validation results", "", "| Check | Result | Details |", "|---|---|---|"]
    lines.append(f"| Download integrity and artifact parsing | {'FAIL' if errors else 'PASS'} | {len(errors)} error(s) |")
    lines.append(f"| Dev/test split checks | {'CHECKED' if not errors else 'REVIEW'} | See validation details below |")
    lines.append(f"| Git ignore | {'PASS' if git_ignore_ok else 'FAIL'} | {git_ignore_msg} |")
    if errors:
        lines += ["", "### Validation errors", ""] + [f"- {e}" for e in errors]
    lines += ["", "## 8. Deferred datasets", "",
              "Not downloaded: Galileo RAGBench, FRAMES, the Hugging Face documentation corpus and the LongMemEval M variant. OmniDocBench was deferred by the runbook; a small page sample is now included (docs/DECISIONS.md, row 10).",
              "", "## 9. Known issues and limitations", ""]
    limitations = list(limitations_pre)
    if not v or not v.get("pdf_downloads_enabled"):
        limitations.append("The metadata/corpus JSON subset is not a substitute for original PDF parser benchmarking.")
    if not limitations: limitations.append("None recorded by the current local audit.")
    lines.extend(f"- {x}" for x in sorted(set(limitations)))
    lines += ["", "## 10. Reproduction commands", "", "```powershell",
              "uv run python scripts/acquire_datasets.py init", "uv run python scripts/acquire_datasets.py inspect",
              "uv run python scripts/acquire_datasets.py download", "uv run python scripts/acquire_datasets.py subset",
              "uv run python scripts/acquire_datasets.py validate", "uv run python scripts/acquire_datasets.py report",
              "uv run python scripts/acquire_datasets.py all --download-pdfs", "uv run python scripts/acquire_datasets.py audit",
              "```", "", "## 11. Final acceptance decision", ""]
    lines += [f"- **{status}**", "- A clean download-integrity check does not by itself prove parser readiness.",
              "- Review licences, source revisions, split counts, and gold-data separation before closing Phase 0.", ""]
    report = root / "docs/DATA_ACQUISITION_REPORT.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines), encoding="utf-8")
    # Report path is based on current state, then refresh manifest artifact inventory.
    m.setdefault("artifacts", {})["report"] = {"path": rel(report, root), "sha256": sha256(report), "bytes": report.stat().st_size}
    m["acquisition_run"]["completed_at_utc"] = now()
    save_manifest(root, m)
    log(f"Wrote {report}")
    return report


def package_version(name: str) -> str:
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return "not-installed"


def reconcile_and_report(root: Path, m: dict[str, Any]) -> list[str]:
    reconcile_manifest(root, m)
    errors = validate(root, m)
    for key, e in m.get("datasets", {}).items():
        e["validation_status"] = "failed" if errors else "checked"
        e["validation_errors"] = [x for x in errors if x.startswith(key + ":")]
    save_manifest(root, m)
    generate_report(root, m, errors)
    return errors


def run_inspect(root: Path, m: dict[str, Any], repin: bool = False) -> tuple[dict[str, tuple[str, list[dict[str, Any]]]], dict[str, tuple[str, list[dict[str, Any]]]]]:
    hf = inspect_hf(root, m, repin)
    gh = inspect_github(root, m, repin)
    return hf, gh


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Knowledge & Memory Engine Phase 0 dataset acquisition — clean rebuild")
    parser.add_argument("command", choices=["init", "inspect", "download", "subset", "validate", "report", "audit", "all"])
    parser.add_argument("--root", default=".", help="Project root (default: current directory)")
    parser.add_argument("--download-pdfs", action="store_true", help="Download selected arXiv PDFs (opt-in; rate-limited)")
    parser.add_argument("--max-papers", type=int, default=100)
    parser.add_argument("--min-questions", type=int, default=150)
    parser.add_argument("--distractors", type=int, default=10)
    parser.add_argument("--arxiv-delay", type=float, default=3.0)
    parser.add_argument("--withheld", type=int, default=100, help="Questions whose source paper is left out of the corpus")
    parser.add_argument("--omnidoc-pages", type=int, default=30)
    parser.add_argument("--repin", action="store_true", help="Move to the newest upstream revisions")
    args = parser.parse_args()
    if args.max_papers < 1 or args.min_questions < 1 or args.distractors < 0 or args.arxiv_delay < 0:
        parser.error("Invalid numeric argument")
    root = Path(args.root).expanduser().resolve()
    ensure_layout(root)
    m = load_manifest(root)
    try:
        if args.command == "init":
            return 0
        if args.command == "audit":
            errors = reconcile_and_report(root, m)
            for e in errors: log("VALIDATION ERROR: " + e)
            log("Local audit completed; no network downloads attempted.")
            return 1 if errors else 0
        if args.command == "inspect":
            run_inspect(root, m, args.repin)
            return 0
        if args.command == "download":
            if any(entry_for(m, k).get("source_revision", "unknown") == "unknown" for k in HF_SOURCES) or entry_for(m, "locomo").get("source_revision", "unknown") == "unknown":
                run_inspect(root, m)
            download_sources(root, m)
            return 0
        if args.command == "subset":
            build_vectara(root, m, args.max_papers, args.min_questions, args.distractors,
                          args.download_pdfs, args.arxiv_delay, args.withheld)
            build_memory_subsets(root, m)
            build_omnidoc(root, m, args.omnidoc_pages)
            reconcile_manifest(root, m)
            save_manifest(root, m)
            return 0
        if args.command == "validate":
            reconcile_manifest(root, m)
            errors = validate(root, m)
            for e in errors: log("VALIDATION ERROR: " + e)
            if not errors: log("Validation passed.")
            save_manifest(root, m)
            return 1 if errors else 0
        if args.command == "report":
            errors = reconcile_and_report(root, m)
            return 1 if errors else 0
        if args.command == "all":
            hf, gh = run_inspect(root, m, args.repin)
            download_sources(root, m, hf, gh)
            build_vectara(root, m, args.max_papers, args.min_questions, args.distractors,
                          args.download_pdfs, args.arxiv_delay, args.withheld)
            build_memory_subsets(root, m)
            build_omnidoc(root, m, args.omnidoc_pages)
            errors = reconcile_and_report(root, m)
            for e in errors: log("VALIDATION ERROR: " + e)
            log(f"Finished. Report: {root / 'docs/DATA_ACQUISITION_REPORT.md'}")
            return 1 if errors else 0
    except KeyboardInterrupt:
        log("Interrupted. Completed files are retained; rerun the same command to resume.")
        return 130
    except Exception as ex:
        log(f"ERROR: {type(ex).__name__}: {ex}")
        # The manifest is public: record the error class only, never local paths.
        m.setdefault("warnings", []).append(f"{now()}: {type(ex).__name__}")
        save_manifest(root, m)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
