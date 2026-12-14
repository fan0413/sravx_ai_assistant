# 快速上线

本轮范围：独立 Python 服务与内置聊天页，暂不接账号、不搭建完整监控。现有网站为 Node/MySQL/Nginx，早期 CloudBase 文件不是当前发布入口。

## 当前实际部署（2026-11-12）

更新：负责人确认后官网入口已启用，公网地址 https://sravxpet.com/assistant/ ，以最新[验收记录](release-verification-2026-11-12.md)末节为准。以下候选阶段说明保留用于记录部署过程。

Agent已在PostgreSQL服务器以ubuntu账户部署，实际目录为`/home/ubuntu/sravx-assistant`，配置为`/home/ubuntu/.config/sravx/assistant.env`；采用`deploy/sravx-assistant-postgres.service`，连接同机PostgreSQL5432。官网通过专用SSH通道本机18000端口访问。`deploy/nginx-assistant.conf`已按通道端口更新，官网候选配置已通过语法检查但尚未启用。详细事实及测试边界见[验收记录](release-verification-2026-11-12.md)。下面的通用systemd及容器示例仅供其他部署环境参考。

## 配置

复制 `.env.example` 的变量到服务器受控文件 `/home/deploy/.config/sravx/assistant.env`，权限设为600。通过受控渠道填写密钥，禁止提交或放入网页目录。生产数据库地址必须从服务器实际验证，不能照搬开发机127.0.0.1:15432。已有检查点和knowledge_chunks表需保留；不得为了上线清空数据库。

## 推荐：现有服务器独立进程

1. 将发布包解压到 `/opt/sravx-assistant`，建立 Python 3.12 虚拟环境 `.venv`。
2. 执行 `.venv/bin/python -m pip install -r requirements-prod.txt`。
3. 安装 `deploy/sravx-assistant.service` 到 systemd，确认deploy用户有读取源码权限，启用服务。
4. 服务器内部访问 `http://127.0.0.1:8000/readyz`，应返回200。访问 `/assistant/` 检查页面。
5. 将 `deploy/nginx-assistant.conf` 的两个入口加入官网现有HTTPS server内。先执行nginx配置检查，再平滑重载。
6. 官网访问 `/assistant/`，完成首次提问、多轮、新对话、手机页面与失败重试检查；真实问答会产生模型和向量调用费用，执行前须确认调用预算。

## 容器备选

按官方FastAPI建议使用Python基础镜像：https://fastapi.tiangolo.com/deployment/docker/

`docker build -t sravx-assistant:release .`

Linux服务器如数据库在本机，可使用 `docker run -d --name sravx-assistant --restart unless-stopped --network host --env-file /home/deploy/.config/sravx/assistant.env sravx-assistant:release python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log`。

不要同时运行systemd和容器方案。Docker上下文只允许app源码和生产依赖，排除环境文件、私钥及缓存。不要将整个项目目录放入网站静态目录。

## 验收与回退

2026-11-12本地检查：4项模拟回归通过；覆盖首轮/多轮路由、分类指导注入、页面与静态资源、空输入、成功响应、错误信息隐藏和测试商品过滤。Python及JS语法检查通过，当前Python环境pip check通过。数据库检查PoolTimeout；未实际构建Linux容器、未做浏览器视觉验收、未调用付费模型或改动生产配置，不将这些项目记为通过。

运行 `python -m unittest discover -s tests -v`。这些测试使用模拟服务，不代表真实模型、数据库或浏览器已验收。生产验收还需：readyz、知识问答、真实商品查询、新会话与多轮。新接口只查询，不办理订单或售后。

保留旧Nginx配置和旧服务版本。页面或服务有问题时撤回新增location并停止AI服务，商城API和业务数据库不回退。该版本没有账号绑定与限流，请勿在会话中输入隐私或订单资料。
