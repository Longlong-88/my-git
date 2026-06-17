# Pull Request

<!--
  Google 10 项 Review Checklist — 请 Reviewer 逐项确认。
  参考: google-standard/003代码评审阶段
-->

## 📝 变更描述

<!-- 一句话描述这个 PR 做了什么 -->

## 🔗 关联

- 关联 Issue: #
- Design Doc: <!-- 如有，链接到 .omc/plans/ -->

---

## 🔍 Reviewer Checklist（请逐项标记）

> 输出分类: 🔴 **Blocking**（必须修）/ 🟡 **Suggestion**（建议）/ 🟢 **Praise**（好做法）

### 1. 设计合理吗？
- [ ] 整体方案是否合理？有没有更简单的替代方案？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 2. 功能正确吗？
- [ ] 逻辑正确无 Bug？边界条件覆盖了吗？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 3. 测试充分吗？
- [ ] Small Tests（单进程、无 I/O）覆盖核心逻辑 ≥ 90%？
- [ ] Medium Tests 覆盖关键路径？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 4. 复杂度合理吗？
- [ ] KISS 原则：代码是否过度设计？是否可维护？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 5. 命名清晰吗？
- [ ] 函数/变量/类命名符合 Google Style（snake_case / PascalCase）？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 6. 有注释吗？
- [ ] 注释解释"为什么"而非"是什么"？
- [ ] 公共 API 有 docstring？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 7. 风格规范吗？
- [ ] Linter 通过（ruff check + ruff format）？CI 中已自动检查。
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 8. 有安全/隐私问题吗？
- [ ] 输入验证？参数化查询？无硬编码密钥？日志无敏感数据？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 9. 文档同步更新了吗？
- [ ] README / API 文档 / Design Doc 是否同步？
- 评审意见: <!-- 🔴/🟡/🟢 -->

### 10. 向后兼容吗？
- [ ] API 契约是否保持兼容？Breaking Change 是否有迁移指南？
- 评审意见: <!-- 🔴/🟡/🟢 -->

---

## 📋 作者自检

- [ ] 测试与代码同时提交（Small + Medium tests）
- [ ] `ruff check` + `ruff format` 通过
- [ ] `mypy src/` 无新增错误
- [ ] 新功能标记了 Feature Flag（默认关闭）
- [ ] CL < 400 行（超过需 TL 批准）
- [ ] 提交信息使用 OMC 结构化格式

---

## 🏷️ OMC 结构化 Commit Message

```
<type>(<scope>): <描述>

<正文>

Constraint: <约束条件>
Rejected: <被拒绝的方案>
Confidence: high | medium | low
Scope-risk: narrow | moderate | broad
Rollback-plan: <回滚方案>
```

---

<!--
  🤖 本模板基于 Google 工程规范自动生成。
  作者不能审批自己的 PR。至少需要 1 名 Owner + 1 名 Readability Holder 批准。
-->
