#!/usr/bin/env python3
"""把官方模块 Release 登记进 module-index.json。

由 .github/workflows/publish-module.yml 在 release: published 时调用。
只处理每模块独立 Tag（<module-id>-v<version>）的 Release；应用本体 Release 会直接跳过。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
import zipfile

OWNER_REPO = "LKSkyBound/ScriptEase-Modules"
DOWNLOAD_PREFIX = f"https://github.com/{OWNER_REPO}/releases/download/"
MODULE_TAG = re.compile(r"^(?P<id>[a-z0-9][a-z0-9._-]*)-v(?P<version>\d+(?:\.\d+){1,3})$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

ALLOWED_EXTENSIONS = {
    ".dll", ".pdb", ".json", ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".txt", ".md", ".xml", ".config", ".ico", ".ttf",
}
MAX_ENTRIES = 200
MAX_SINGLE_FILE = 20 * 1024 * 1024
MAX_TOTAL_SIZE = 100 * 1024 * 1024


def fail(message: str) -> None:
    print(f"  FAIL  {message}")
    sys.exit(1)


def version_key(value: str) -> tuple[int, int, int, int]:
    parts = [int(p) for p in str(value).split(".") if p.isdigit()]
    while len(parts) < 4:
        parts.append(0)
    return tuple(parts[:4])


def download(url: str, destination: str) -> None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ScriptEase-Module-Publisher/2.2"},
    )
    with urllib.request.urlopen(request, timeout=60) as response, open(destination, "wb") as out:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)


def read_manifest(zip_path: str) -> dict:
    with zipfile.ZipFile(zip_path) as archive:
        infos = [info for info in archive.infolist() if not info.is_dir()]
        if not infos:
            fail("模块包为空。")
        if len(infos) > MAX_ENTRIES:
            fail(f"模块包文件数量 {len(infos)} 超过上限 {MAX_ENTRIES}。")

        names_lower: dict[str, str] = {}
        total_size = 0
        for info in infos:
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ":" in name or ".." in [part for part in name.split("/") if part]:
                fail(f"模块包包含非法路径：{name}")
            ext = os.path.splitext(name)[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                fail(f"模块包包含不允许的文件类型：{name}")
            if info.file_size > MAX_SINGLE_FILE:
                fail(f"单个文件过大：{name}")
            total_size += info.file_size
            if total_size > MAX_TOTAL_SIZE:
                fail("模块包解压后总大小超过 100 MB。")
            names_lower[name.lower()] = name

        if "scriptease.sdk.dll" in names_lower:
            fail("模块包里不应该包含 ScriptEase.SDK.dll（运行时会使用宿主 SDK）。")
        if "manifest.json" not in names_lower:
            fail("模块包里缺少 manifest.json。")

        manifest_name = names_lower["manifest.json"]
        try:
            manifest = json.loads(archive.read(manifest_name).decode("utf-8-sig"))
        except Exception as ex:
            fail(f"manifest.json 解析失败：{ex}")

        name = str(manifest.get("name") or "").strip()
        if not name:
            fail("manifest.json 缺少 name。")
        main_dll = f"{name}.dll".lower()
        if main_dll not in names_lower:
            fail(f"模块包里缺少主程序集 {name}.dll。")

        return manifest


def main() -> int:
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    if not event_path or not os.path.exists(event_path):
        fail("缺少 GITHUB_EVENT_PATH，无法读取 Release 事件。")

    with open(event_path, "r", encoding="utf-8") as fh:
        event = json.load(fh)
    release = event.get("release") or {}
    tag = str(release.get("tag_name") or "").strip()
    match = MODULE_TAG.match(tag)
    if not match:
        # 应用本体的 v2.1.0 等 Release 不处理。
        print(f"  SKIP  {tag or '(no tag)'} 不是模块 Release（每模块独立 Tag 才是模块包）。")
        return 0

    tag_id = match.group("id")
    tag_version = match.group("version")

    assets = release.get("assets") or []
    zip_assets = [a for a in assets if str(a.get("name", "")).lower().endswith(".zip")]
    if len(zip_assets) != 1:
        fail(f"模块 Release 必须恰好有 1 个 zip 资产，实际 {len(zip_assets)} 个。")
    asset = zip_assets[0]
    asset_name = str(asset.get("name") or "")
    download_url = str(asset.get("browser_download_url") or "")
    if not download_url.startswith(DOWNLOAD_PREFIX):
        fail(f"资产下载地址不在官方 Release 前缀内：{download_url}")

    with tempfile.TemporaryDirectory() as tmp:
        local_zip = os.path.join(tmp, asset_name)
        print(f"  下载 {asset_name}")
        download(download_url, local_zip)

        manifest = read_manifest(local_zip)
        with open(local_zip, "rb") as fh:
            sha256 = hashlib.sha256(fh.read()).hexdigest()
        size = os.path.getsize(local_zip)

        name = str(manifest.get("name") or "").strip()
        version = str(manifest.get("version") or "").strip()
        module_id = name.lower()
        if not ID_RE.fullmatch(module_id):
            fail(f"模块名不符合 GitHub Tag 规则：{name}")
        if module_id != tag_id:
            fail(f"Tag 里的模块 id 是 {tag_id}，manifest.name 是 {name}。")
        if version != tag_version:
            fail(f"Tag 版本 {tag_version} 与 manifest.version {version} 不一致。")
        expected_asset = f"{name}_v{version}.zip".lower()
        if asset_name.lower() != expected_asset:
            fail(f"资产名应为 {name}_v{version}.zip，实际 {asset_name}。")

        index_path = os.path.join(os.getcwd(), "module-index.json")
        if not os.path.exists(index_path):
            fail("当前目录缺少 module-index.json。")
        with open(index_path, "r", encoding="utf-8-sig") as fh:
            index = json.load(fh)
        modules = index.get("modules")
        if not isinstance(modules, list):
            fail("module-index.json 缺少 modules 数组。")

        existing = next(
            (m for m in modules if isinstance(m, dict) and str(m.get("id", "")).lower() == module_id),
            None,
        )
        if existing is not None:
            old_version = str(existing.get("version") or "")
            if old_version:
                old_key = version_key(old_version)
                new_key = version_key(version)
                if new_key < old_key:
                    fail(f"线上版本 {old_version} 比本次 {version} 新，拒绝回退。")
                if new_key == old_key:
                    if (str(existing.get("sha256", "")).lower() == sha256
                            and str(existing.get("release_tag", "")) == tag):
                        print("  索引已经是这个版本，无需改动。")
                        return 0
                    fail(f"线上已有 {module_id} v{old_version}，本次同版本但内容不同。请提高版本号。")

        entry = dict(existing) if existing is not None else {}
        downloads = entry.get("downloads", 0)
        if not isinstance(downloads, int):
            downloads = 0
        entry.update({
            "id": module_id,
            "name": name,
            "author": str(manifest.get("author") or "开发者").strip() or "开发者",
            "description": str(manifest.get("description") or "无简介").strip() or "无简介",
            "version": version,
            "release_tag": tag,
            "download_url": download_url,
            "sha256": sha256,
            "module_type": str(manifest.get("module_type") or "passive").strip() or "passive",
            "official": bool(manifest.get("official") is True),
            "size_kb": max(1, int(size // 1024)),
            "downloads": downloads,
        })
        entry.pop("status", None)
        entry.pop("note", None)

        if existing is None:
            modules.append(entry)
        else:
            modules[modules.index(existing)] = entry

        index["modules"] = modules
        tmp_path = index_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(index, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, index_path)

        print(f"  OK    已登记 {module_id} v{version} / {tag} / {sha256[:12]}…")
        return 0


if __name__ == "__main__":
    sys.exit(main())
