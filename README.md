---
title: SMS Notify Site
emoji: "📨"
colorFrom: blue
colorTo: green
sdk: gradio
app_file: app.py
app_port: 7860
pinned: false
---

# SMS Notify Site

这是一个可部署到 Hugging Face Spaces 免费 CPU Basic 的 Gradio Web 应用。当前默认是 dry-run 演示模式，不会调用短信服务商。

## Space 设置

创建 Space 时选择：

- SDK: Gradio
- Visibility: Public
- Hardware: CPU Basic

在 Space 的 Settings -> Variables and secrets 添加：

```text
AUTH_USER=admin
AUTH_PASSWORD=设置强密码
PHONE_ALLOWLIST=经过同意的测试手机号
LAUNCH_ENABLED=0
RATE_LIMIT_SECONDS=60
```

部署完成后，打开 Space 的 App 页面，使用 Basic 登录认证访问。
