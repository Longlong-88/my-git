# Scheduler — 定时任务

基于 APScheduler 的后台定时任务，支持 Cron 表达式调度。

## 功能

- **定时报告** — 按 Cron 调度自动生成并推送报告
- **数据库备份** — 每日 03:00 UTC 自动备份
- **通知分发** — 通过 Slack / Email 推送报告结果

## 使用

```python
from src.scheduler import start_scheduler, stop_scheduler, get_scheduler_status

scheduler = start_scheduler(db)
status = get_scheduler_status()
stop_scheduler()
```
