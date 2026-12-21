# ScriptEase 官方模块发布指南

> 当前 2.2.0 阶段只开放**官方/团队模块**。社区自助上传暂缓；投票/自动下架在下一阶段再做。
> 发布流程是：App 里一键创建 Release → 仓库 Actions 自动校验并更新 `module-index.json`。
> 唯一还需要手改 `module-index.json` 的是“停更/下架”（第八节）。

---

## 一、一次性配置

### 1. 把仓库文件提交到 `ScriptEase-Modules`

需要这些文件在 `main` 分支：

- `.github/workflows/publish-module.yml`（新增）
- `.github/scripts/publish_module.py`（新增）
- `.github/scripts/validate_index.py`（替换旧文件）
- `.github/workflows/validate-modules.yml`（通常不变）
- `PUBLISH_GUIDE.md`（更新说明）

App 的“一键发布”会检查 `publish-module.yml` 和 `publish_module.py`；缺了会拒绝创建 Release。

### 2. 打开 Actions 写权限

GitHub 仓库 → Settings → Actions → General → Workflow permissions：

- 选择 **Read and write permissions**
- 保存

如果 `main` 有分支保护，允许 GitHub Actions 的 `github-actions[bot]` 推送；否则工作流能校验但提交不了 `module-index.json`。

### 3. 创建 GitHub 发布令牌

打开 <https://github.com/settings/personal-access-tokens/new>：

- Resource owner：`LKSkyBound`
- Repository access：**Only select repositories** → 只选 `ScriptEase-Modules`
- Permissions：**Contents → Read and write**（其他不需要；Metadata 会自动只读）
- 生成后复制 token

然后在 ScriptEase Hub：**设置 → GitHub 发布** → 粘贴 → 保存令牌。

令牌只存在本机 `%APPDATA%\ScriptEase`，用 Windows DPAPI 加密；不写日志、不入仓库、不入安装包。不要发给别人。

---

## 二、发布前自检（30 秒）

- [ ] 项目能在 VS 里**成功编译**，且有 `bin\Debug\net8.0-windows\<项目名>.dll`
- [ ] 模块 UI 至少跑通过一次（工作台「编译运行」或 VS F5）
- [ ] 版本号是 `x.y.z`（或 `x.y.z.w`），且**严格大于**上次发布版本
- [ ] 项目文件夹名 = 程序集名 = `manifest.name`
- [ ] 模块名只用英文字母、数字、`-`、`_`、`.`，且以字母或数字开头

---

## 三、发布模块（推荐：一键发布）

1. 打开工作台项目卡片 → 📦 发布。
2. 填写版本号、一句话简介、更新日志。
3. 点 **🚀 一键发布**。

App 会自动做：

1. 生成 `<模块名>_v<版本>.zip` 并校验包结构（manifest、主 DLL、路径、文件类型、大小）；
2. 用 GitHub 令牌检查仓库写权限、`publish-module.yml`、`publish_module.py`；
3. 检查线上索引：不能回退版本，也不能重复 `release_tag`；
4. 创建 **draft Release**，Tag 为 `<模块id>-v<版本>`（例如 `hellomodule-v1.0.1`）；
5. 上传 zip，再发布 Release；
6. 等仓库 Actions 的 `Publish module index` 把新条目写进 `module-index.json`；
7. 核对 Release 资产 SHA-256、索引条目和 `release_tag`，都通过后才把本地模块标为已发布。

用户端下一次打开模块列表即可看到新版本；不需要重新下载本体。

---

## 四、Tag 规则（重要）

- 新发布统一使用：`<模块id>-v<版本>`，示例：`hellomodule-v1.0.1`。
- 历史上 HelloModule 的 `v1.0.0` 保留；旧索引条目仍然有效。
- 不再使用全局 `v1.0.0`：不同模块都发 1.0.0 会撞 GitHub Tag，这是旧方案不能开放多模块的原因。
- 模块 id = 项目名/文件夹名小写；只允许英文字母、数字、`-`、`_`、`.`，且以字母或数字开头。
- 模块名、主程序集名、`manifest.name` 必须一致；zip 名为 `<模块名>_v<版本>.zip`。

---

## 五、仓库 Actions 会检查什么

`publish-module.yml` 只处理 `<id>-v<version>` 的 Release；应用本体的 `v2.2.0` 等 Release 会自动跳过。

它从 Release 的 zip 读取 `manifest.json`，检查：

- 包内必须有 `manifest.json`，且 JSON 合法；
- `manifest.name`、`manifest.version` 与 Tag、zip 文件名一致；
- 必须有 `<name>.dll`；
- 不允许 `ScriptEase.SDK.dll`；
- 不允许路径穿越/绝对路径/盘符；
- 文件类型只允许模块包常用的 DLL/PDB/JSON/图片/文本/配置/字体；
- 文件数量、单文件大小、解压总大小有限制；
- 计算 zip 的 SHA-256，写入索引；
- 保留原有 `downloads` 计数；同 id 条目替换，不追加；
- 新版本号必须大于线上版本；
- 索引自动加入 `release_tag`、`author`、`official` 等字段；
- 提交前再跑一遍 `validate_index.py --offline`，确保新索引不会把仓库 CI 弄红。

发布工作流完成会提交 `module-index.json`，由 `github-actions[bot]` 完成，不需要手粘贴 JSON。

---

## 六、手动兜底

没有配置令牌或一键发布出问题时，可以点 **📦 仅打包**，然后：

1. 打开 <https://github.com/LKSkyBound/ScriptEase-Modules/releases/new>；
2. Tag 填 `<模块id>-v<版本>`，Target 填 `main`；
3. 上传桌面生成的 `<模块名>_v<版本>.zip`；
4. 点 Publish release；
5. 回 App 点 **✅ 手动确认**。

仓库 Actions 会自动更新索引。**新版本发布时不要手改 `module-index.json`**，否则可能和 Actions 的提交冲突。

---

## 七、并发注意

**一次只发布一个模块。** 等 App 显示成功（或 Actions 的 `Publish module index` 跑完）再发下一个。
两个模块的 Release 同时触发 Actions 时，后一个提交可能遇到 `module-index.json` 的 Git 推送冲突而失败；
这不是版本号问题，重跑失败的工作流或重新点手动确认即可。

---

## 八、停更（下架但保留下载）

这是目前**唯一**需要手动改 `module-index.json` 的地方：

1. 工作台删除已发布项目 → 会两次确认；
2. App 在桌面生成 `<项目名>-archived.json`（保留原下载地址和哈希，只加 `"status": "archived"`）；
3. 用这个条目替换 `module-index.json` 里同 `id` 的整条；
4. **不要删除 `download_url` / `sha256`**——老用户和新用户都还能下载。

操作前先在 GitHub Desktop 里 **Pull**，确保本地克隆是最新的，避免覆盖 Actions 刚写的索引。
提交后等仓库的 `Validate module index` 变绿。客户端会在卡片上显示「已停更」标签。

> 如果 App 没找到发布记录，手动在对应条目里加一行 `"status": "archived"` 也可以；不要手动改其它字段。

---

## 九、索引字段速查

| 字段 | 说明 |
|---|---|
| `id` | 项目名小写，唯一；更新时用它匹配 |
| `name` | 显示名 |
| `author` | 作者，来自 `manifest.author` |
| `description` | 一句话简介 |
| `version` | 版本号 |
| `release_tag` | 新发布为 `<id>-v<版本>`；旧条目可没有 |
| `download_url` | `https://github.com/LKSkyBound/ScriptEase-Modules/releases/download/<release_tag>/<文件名>` |
| `sha256` | 64 位十六进制，必须与资产一致 |
| `module_type` | `active` / `passive` |
| `official` | 官方模块为 `true`；测试/社区模块为 `false` |
| `size_kb` | 资产字节数 / 1024，最小 1（Actions 自动写，别手改） |
| `downloads` | 下载计数 |
| `status` | 停更时填 `archived`（其余省略） |

---

## 十、现在的边界

- 社区作者上传、社区投票/踩、自动下架：**本版本不启用**，等下一阶段单独设计/上线。
- 一键发布只给拥有 `ScriptEase-Modules` 写权限的官方/团队使用。
- 模块代码仍在调度器进程内加载；本版本只做“官方/信任发布”，不等于社区任意代码安全。
- 发布前仍需确认模块能编译、UI 能运行；Actions 校验结构和完整性，不代替功能测试。

---

## 十一、排错

| 现象 | 最可能原因 | 处理 |
|---|---|---|
| 提示未配置 GitHub 发布令牌 | 设置里没保存 | 设置 → GitHub 发布 → 粘贴 fine-grained PAT |
| 一键发布提示没有写权限 | token 没选对仓库/Contents 读写 | 重新创建只授权 ScriptEase-Modules 的 token |
| 提示仓库没有 publish-module.yml | 仓库文件还没提交 | 按第一节提交，确保在 main |
| Release 已发布但索引 3 分钟没更新 | Actions 没跑/失败/分支保护 | 打开仓库 Actions 查看 `Publish module index` |
| Actions 报 push 失败 | main 分支保护或 Actions 权限只读 | 允许 Actions 写权限/允许机器人推送 |
| 提示索引里 `release_tag` 不一致 | 用旧版手动索引或版本重复 | 等 Actions 更新；新发布不要手写旧格式 |
| 模块名不合 Tag 规则 | 项目名含空格/中文等 | 改项目文件夹名和程序集名，仅用英文字母数字 `-_.` |
| 版本号必须大于已发布版本 | 填了旧版本 | 提高版本号；旧条目不能覆盖重发 |
| 找不到编译输出目录 / 主程序集 | 没在 VS 里生成，或项目名与文件夹不一致 | 重新编译并确认文件夹名=程序集名 |
| `sha256 不是 64 位十六进制` | 索引里是占位符/中文 | 用 App/动作写入的条目，不要手写 |
| 客户端「没有提供有效的 SHA-256」 | 索引条目缺哈希或旧版本 | 重新发布并等 Actions 写入 |
| 客户端「包内没有可加载的 DLL」 | 上传的是空包（常见 332 字节） | 解压确认，重新打包 |

---

## 十二、本地自检

```bash
# 静态检查（不需要联网）
python .github/scripts/validate_index.py --index module-index.json --offline

# 完整检查（会查 GitHub Release 资产与 digest）
python .github/scripts/validate_index.py --index module-index.json
```

两者都必须以退出码 `0` 结束，索引才算可发布。本地网络访问 GitHub 不稳定时，至少保证离线检查通过。

---

## 十三、发布后检查清单

- [ ] `version` = Release Tag 的版本部分
- [ ] `release_tag` = `<id>-v<version>`
- [ ] `download_url` 里的文件名 = 实际上传的文件名
- [ ] `sha256` 与 App 生成的一致（不要手写）
- [ ] 同 `id` 只有一条（更新就替换，不追加）
- [ ] `official` 按实际身份填写
- [ ] Actions 的 `Publish module index` 成功
- [ ] 仓库 CI 的 **Validate module index** 是绿色
