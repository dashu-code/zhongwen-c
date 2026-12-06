# 发布到 Open VSX

Open VSX 是 Cursor、VSCodium 等编辑器使用的扩展市场，和 VS Code Marketplace 分开。发布同一个 `dist/zhc-<version>.vsix` 即可。

## 一次性准备（必须由账号本人完成）

1. 用 GitHub 账号登录 <https://open-vsx.org>。
2. 签署 Publisher Agreement。
3. 创建命名空间 `zhongwen-code`：
   ```bash
   ovsx create-namespace zhongwen-code -p <PAT>
   ```
4. 在 Open VSX 账号设置里生成 Personal Access Token。
5. 在 GitHub 仓库 `dashu-code/zhongwen-c` 的 **Settings → Secrets and variables → Actions** 添加：
   - Name：`OVSX_PAT`
   - Secret：上一步的 token

## 第一次发布

在 GitHub Actions 里手动运行 `openvsx` 工作流。它会：

- 打包扩展；
- 用 `OVSX_PAT` 执行 `ovsx publish`；
- 在 Open VSX 上创建第一个版本。

第一次必须用 PAT：Open VSX 的 Trusted Publishing 要求扩展已经有一个活动版本。

## 之后改成 Trusted Publishing（可选）

第一个版本发布成功后：

1. 在 Open VSX 的 **Settings → Trusted Publishers** 创建策略：
   - Owner：`dashu-code`
   - Repository：`zhongwen-c`
   - Workflow：`openvsx.yml`
2. 把 `openvsx.yml` 的权限改成：
   ```yaml
   permissions:
     contents: read
     id-token: write
   ```
3. 把发布命令改成：
   ```bash
   npx ovsx publish --trusted-publishing
   ```
4. 删除仓库里的 `OVSX_PAT` secret。

## 注意

- 命名空间必须和 `vscode-zhc/package.json` 的 `publisher` 一致：`zhongwen-code`。
- 第一次发布会把当前版本号（例如 `0.6.3`）发上去；之后每次发版先 bump 版本，再运行工作流。
- Open VSX 的 Trusted Publishing 目前只支持 GitHub Actions。
