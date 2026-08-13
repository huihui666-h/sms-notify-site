# 网站上线

## Hugging Face Spaces

免费优先建议用 Hugging Face Spaces 的 Gradio SDK。仓库已经包含 `app.py`、`requirements.txt` 和根目录 `README.md` 元数据。

1. 打开 [Hugging Face Spaces](https://huggingface.co/spaces)。
2. 点击 **Create new Space**。
3. 填写 Space 名称，Visibility 选择 `Private` 或 `Public`。
4. SDK 选择 `Gradio`，Hardware 选择免费的 `CPU Basic`。如果要求付款，把 Visibility 改成 `Public`。
5. 创建后进入 **Files**，上传仓库中的 `README.md`、`app.py` 和 `requirements.txt`。
6. 进入 **Settings -> Variables and secrets**，添加：

```text
AUTH_USER=admin
AUTH_PASSWORD=换成强密码
PHONE_ALLOWLIST=只填经过同意的测试号码
LAUNCH_ENABLED=0
RATE_LIMIT_SECONDS=60
```

7. 等待 Space 构建完成，点击 **App** 打开网站。

仓库仍保留 Dockerfile，后续需要 Docker 部署时可以继续使用。

## 本地预览

在项目目录执行：

```powershell
$env:AUTH_PASSWORD = "change-this-password"
$env:PHONE_ALLOWLIST = "13800138000"
python site_app.py
```

浏览器打开 `http://127.0.0.1:8088/`，用户名默认是 `admin`。也可以设置 `AUTH_USER` 修改用户名。

默认 `LAUNCH_ENABLED=0`，点击发送只会写入 dry-run 日志，不会调用短信服务商。

## Docker 部署

```powershell
docker build -t sms-notify-site .
docker run --rm -p 8088:8080 `
  -e AUTH_USER=admin `
  -e AUTH_PASSWORD="换成强密码" `
  -e PHONE_ALLOWLIST="只填经过同意的测试号码" `
  sms-notify-site
```

生产环境把 HTTPS 放在云平台或 Nginx 反向代理层，并通过环境变量配置密码，不要把密码写进代码或提交到 Git。

## Render

仓库根目录已经放好 `render.yaml` 和 `Dockerfile`。在 Render 创建 Web Service 并连接仓库后，设置：

- `AUTH_USER`
- `AUTH_PASSWORD`
- `PHONE_ALLOWLIST`
- `LAUNCH_ENABLED=0`

## 后续接入短信服务商

上线版的适配点是 `site_app.py` 中的 `send_sms(phone)`。后续只能接入有授权、单条通知、可退订和可审计的短信服务商 API，并把密钥放在服务器环境变量中。不要把现有批量轰炸核心接到公网入口。

上线前至少保留：登录认证、HTTPS、手机号白名单、限速、发送日志、管理员审计和停止/撤销机制。
