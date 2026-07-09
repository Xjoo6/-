# Windows 部署说明

简单部署可以直接使用 PowerShell 启动：

```powershell
scripts\start-backend.ps1
```

如果要长期运行，建议使用 NSSM 将后端注册为 Windows 服务：

```powershell
nssm install CampusScheduleBackend
```

配置：

- Application path: `python.exe`
- Arguments: `app.py`
- Startup directory: `D:\Aizl\检查软件\backend`

前端生产构建：

```powershell
scripts\build-frontend.ps1
```

构建产物在：

```text
frontend\dist
```

可以用 Nginx 或 IIS 托管该目录，并把 `/api` 代理到 Flask 后端。
