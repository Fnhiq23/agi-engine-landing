# 贡献指南（CONTRIBUTING）

## 可以贡献什么

- 协议规范修订（走 `GOVERNANCE.md` 的 RFC 流程）
- 公开协议与落地产物修复（`conformance/`、`sdk/`、公开文档）
- 私有端侧核心与控制面修复请在 [`Fnhiq23/agi-engine-src`](https://github.com/Fnhiq23/agi-engine-src) 提交
- 文档、威胁模型、运维手册改进
- 第三方实现与互操作报告（请附一致性套件输出，勿附任何真实用户数据）

## 开发环境

```bash
# 一致性套件与 SDK（零依赖）
node conformance/runner.mjs --self-test
node sdk/node/agi-memory.mjs --selftest
```

## 提交前必须通过

```bash
node conformance/runner.mjs --self-test
node sdk/node/agi-memory.mjs --selftest
python3 .github/security/secret_gate.py --path . --patterns-only
```

涉及网络面的改动还需对本地运行时跑 `node conformance/runner.mjs --base http://127.0.0.1:3000 --level L2`。

## 硬性规则

1. **不得**提交真实凭据、密钥、令牌、用户数据、模型权重、内部报告或服务端部署目录。
2. 新增公开文件必须同步登记到发布白名单（由维护者确权）；默认拒绝。
3. 变更协议行为必须同步 `spec/` 与 `conformance/`；不得只改实现不改规范。
4. 错误响应的错误码必须先在 `spec/errors.json` 登记。
5. 不得在公开面引入部署绝对路径、内部文件名或未验证的能力声明。
6. 提交信息建议 `type(scope): 摘要`（如 `fix(sync): reject unknown envelope field`）。

## 报告问题

- 安全漏洞：**不要**开公开 issue，按 `SECURITY.md` 私下披露。
- 普通缺陷/规范问题：开 issue 并附复现步骤、期望行为、实际行为；协议问题请标注对应条款（如 `MEM-1 §4.2`）。

## 许可

贡献即表示你同意以 MIT 许可（见 `LICENSE`）授权代码贡献；文档与规范文本同样以 MIT 许可发布，项目名称与标识不随许可授权（见 `NOTICE`）。
