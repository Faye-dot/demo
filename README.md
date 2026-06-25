# 资源集 + 功能库 云端部署

## 架构
两个 FastAPI 应用合并为一个服务，通过路径前缀区分：
- `/` → 资源集 (原端口 8767)
- `/features` → 功能库 (原端口 8768)

## 一键部署到 Railway

1. 将此仓库推送到 GitHub
2. 打开 [railway.app](https://railway.app) → New Project → Deploy from GitHub repo
3. Railway 自动检测 Python 项目并部署
4. 免费额度：每月 $5 或 500 小时

## 本地测试
```bash
pip install fastapi uvicorn
python main.py
# 打开 http://localhost:8000
```
