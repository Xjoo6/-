# 校园工作自动排班与巡检管理系统

用于学校日常工作安排、值班表生成、巡检任务、课表避冲突排班和异常汇总。

## 技术栈

- 前端：Vue 3、Element Plus、Axios、Vue Router、Pinia、Vite
- 后端：Flask、SQLAlchemy、PyMySQL
- 数据库：MySQL
- 导入导出：openpyxl、reportlab

## 目录结构

```text
backend/     Flask 后端
frontend/    Vue 前端
database/    MySQL 初始化 SQL
scripts/     Windows PowerShell 启动和备份脚本
deploy/      Nginx 和部署说明
```

## 初始化 MySQL

先在 MySQL 中执行：

```sql
CREATE DATABASE IF NOT EXISTS campus_schedule_system
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;
```

也可以使用：

```text
database/mysql_init.sql
```

## 后端配置

复制环境变量文件：

```powershell
cd backend
copy .env.example .env
```

修改 `backend/.env`：

```text
SECRET_KEY=请改成随机长字符串
DATABASE_URL=mysql+pymysql://root:你的密码@127.0.0.1:3306/campus_schedule_system?charset=utf8mb4
UPLOAD_FOLDER=uploads
JWT_EXPIRES_HOURS=8
```

初始化数据库：

```powershell
scripts\init-db.ps1
```

或手动执行：

```powershell
cd backend
python -m pip install -r requirements.txt
flask --app app init-db
```

生成演示数据：

```powershell
scripts\seed-demo.ps1
```

演示数据包含：

- 8 个演示人员
- 普通人员登录账号
- 二三教值班组
- 二教、三教演示地点
- 第20周课表记录
- 第20周二三教值班表示例模板
- 教室设备巡检演示模板

启动后端：

```powershell
scripts\start-backend.ps1
```

后端默认地址：

```text
http://127.0.0.1:5000
```

## 前端开发启动

```powershell
scripts\start-frontend-dev.ps1
```

前端开发地址：

```text
http://127.0.0.1:5173
```

## 前端生产构建

```powershell
scripts\build-frontend.ps1
```

构建产物：

```text
frontend/dist
```

## Nginx 部署

参考：

```text
deploy/nginx.conf.example
```

核心规则：

- 静态文件指向 `frontend/dist`
- `/api/` 代理到 `http://127.0.0.1:5000/api/`
- `/uploads/` 代理到 `http://127.0.0.1:5000/uploads/`

## Windows 服务部署

参考：

```text
deploy/windows-service-notes.md
```

可以使用 NSSM 把 Flask 后端注册为 Windows 服务。

## 数据库备份

```powershell
scripts\backup-mysql.ps1 -Database campus_schedule_system -User root -HostName 127.0.0.1
```

备份文件默认保存到：

```text
backups/
```

## 健康检查

后端启动后可执行：

```powershell
scripts\health-check.ps1
```

也可以指定地址：

```powershell
scripts\health-check.ps1 -BaseUrl http://127.0.0.1:5000
```

## 接口回归测试

先确保已经执行：

```powershell
scripts\init-db.ps1
scripts\seed-demo.ps1
scripts\start-backend.ps1
```

然后另开一个 PowerShell 窗口执行：

```powershell
scripts\api-smoke-test.ps1
```

该脚本会自动检查：

- 后端健康状态
- 管理员登录
- 用户信息接口
- 人员类别、人员、小组、模板接口
- 规则自动排班
- 排班结果
- 值班表矩阵
- 冲突检测
- 看板接口
- 普通人员登录
- 普通人员不能访问后台管理接口

## 默认账号

管理员：

```text
账号：admin
密码：admin123
```

普通人员账号由管理员在“人员信息”页面点击“开通账号”生成。

如果已执行演示数据脚本，可以直接使用：

```text
账号：20230001
密码：123456
```

默认规则：

- 账号优先使用学号
- 没有学号时使用手机号
- 默认密码：`123456`

## 账号安全

- 登录成功后后端返回 JWT
- 前端自动通过 `Authorization: Bearer <token>` 调用接口
- JWT 默认有效期由 `JWT_EXPIRES_HOURS` 控制
- 管理员和普通人员都可以在右上角点击“改密码”
- 管理员可以在人员信息页面重置普通人员密码

## 当前主要功能

- 管理员后台
- 普通人员端
- 人员类别、人员、小组管理
- 地点库管理
- 课表管理、Excel 导入导出、图片识别预留
- 工作安排模板、巡检模板、值班表模板
- 规则自动排班
- 有课不排班
- 人工调整排班
- 值班表矩阵预览和导出
- 巡检任务和结果提交
- 巡检现场图片上传
- 异常自动汇总
- Excel/PDF 导出
- 首页统计和统计 Excel 导出
- 操作日志、同步日志
