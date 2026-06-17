## Post-Submit CI 规范 (Google Standard — Post-Submit & CI)

### 三层 CI 体系
1. **ToT CI** — 每次合入后：全量构建 + 全量 Small/Medium Tests（< 30 分钟）
2. **Nightly CI** — 每天凌晨：全量 Large Tests + 性能回归 + 安全扫描（< 8 小时）
3. **Pre-Build** — 持续：主干 HEAD 预编译（持续运行）

### 性能回归阈值
| 指标 | Warning 线 | Blocking 线 |
| P99 延迟 | > +5% | > +10% |
| P50 延迟 | > +10% | > +20% |
| QPS 吞吐量 | > -3% | > -5% |
| 内存占用 | > +5% | > +10% |
| CPU 使用率 | > +5% | > +15% |

### Fix It or Revert It
- CI 被破坏 → 5 分钟内通知作者
- 1 小时未响应 → 升级到 TL
- 24 小时未修复 → 自动 revert CL
- revert 后通知 team channel
- P0 级别回归 → 立即 revert（跳过 24h 窗口）

### Performance Sheriff
- 每个团队有 Performance Sheriff 轮值（1~2 周周期）
- Sheriff 有权要求作者修复性能问题
- 性能预算耗尽时 Sheriff 有否决权

### TAP 等效机制
- qa-tester 执行测试分片（并行）
- verifier 智能缓存未修改的测试结果
- tracer 区分 flaky / pre-existing failure / 新失败

### CI 代理职责
- tracer: CI 管道监控 + 状态追踪
- verifier: Nightly CI 结果验证（Large Tests + 性能回归）
- qa-tester: 测试执行 + flaky test 管理
- security-reviewer: Nightly 安全扫描