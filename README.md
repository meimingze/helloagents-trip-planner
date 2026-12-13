# HelloAgents 智能旅行助手

本项目基于 HelloAgents 和高德地图服务生成多日旅行计划。用户可以按目的地、日期和出行偏好规划景点、交通、住宿与餐饮，并查看天气、预算和地图。行程可导出为图片或 PDF。登录后，行程会保存到个人历史，可重新打开、修改或删除。

管理员可以查看账号及行程统计，按条件查询用户和行程，并启用或停用普通账号。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 前端 | Vue 3、TypeScript、Vite、Ant Design Vue |
| 后端 | Python、FastAPI、Uvicorn、HelloAgents |
| 数据存储 | SQLite |
| 外部服务 | 高德地图 Web 服务、JavaScript API 与 MCP 服务，以及兼容的模型服务 |

## 环境要求

- Python 3.10 或以上版本。
- Node.js 和 npm，建议使用 Node.js 22 或以上版本。
- 高德地图 Web 服务 Key，以及 Web 端 JavaScript API Key 和对应安全密钥。
- 模型服务的 API Key、服务地址和模型名称。

后端使用 `uvx` 启动高德地图 MCP 服务。安装后端依赖后，请确保启动后端的进程可以在 PATH 中找到 `uvx`，并能访问相关外部服务。

## 本地运行

### Windows

在项目根目录执行以下命令。复制配置模板后，分别编辑 `backend/.env` 和 `frontend/.env`，填写下一节列出的配置。已有 `.env` 时直接编辑对应文件。

```powershell
python -m venv backend/venv
.\backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci

Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env
```

配置完成后，在项目根目录运行 `python start.py`，也可以双击 `start.bat`。启动脚本会分别打开前端和后端窗口，服务就绪后打开 [旅行助手](http://127.0.0.1:5173/)。

| 命令 | 用途 |
| --- | --- |
| `python start.py --check` | 检查运行环境与配置 |
| `python stop.py` | 停止属于本项目的前后端服务，并检查端口是否释放 |
| `python stop.py --check` | 查看 8000 和 5173 端口占用及进程归属 |

### Linux 或 macOS

在第一个终端从项目根目录进入后端目录，安装依赖并准备配置文件。

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

填写 `backend/.env` 后，在同一终端启动后端。

```bash
python run.py
```

在第二个终端从项目根目录进入前端目录。

```bash
cd frontend
npm ci
cp -n .env.example .env
```

填写 `frontend/.env` 后，在同一终端启动前端。

```bash
npm run dev
```

启动后访问 [http://localhost:5173](http://localhost:5173)。停止开发服务时，在两个终端分别按 `Ctrl+C`。

## 环境变量

| 文件 | 变量 | 用途 |
| --- | --- | --- |
| `backend/.env` | `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL_ID` | 配置模型服务 |
| `backend/.env` | `AMAP_API_KEY` | 高德地图 Web 服务 Key，供后端和 MCP 服务使用 |
| `backend/.env` | `DATABASE_PATH` | SQLite 文件路径，默认是 `backend/data/trip_planner.sqlite3` |
| `backend/.env` | `SESSION_COOKIE_SECURE` | 本地 HTTP 开发默认为 `false`，HTTPS 部署时设为 `true` |
| `backend/.env` | `CORS_ORIGINS` | 前后端在同一站点的不同来源上部署时，配置允许访问 API 的前端来源 |
| `frontend/.env` | `VITE_AMAP_WEB_JS_KEY` | 高德地图 Web 端 JavaScript API Key |
| `frontend/.env` | `VITE_AMAP_SECURITY_JS_CODE` | JavaScript API Key 对应的安全密钥，供本地开发使用 |
| `frontend/.env` | `VITE_API_BASE_URL` | API 基础地址。本地 Vite 代理和生产同源部署均可留空 |

各环境的 `.env` 文件单独管理。模型密钥和后端地图密钥保存在服务器端的 `backend/.env` 中。

## 账号、行程和后台管理

1. 在网站首页注册或登录，填写目的地和出行日期，点击「生成我的行程」。
2. 登录后生成的行程会自动保存，在「行程历史」中可以查看、修改或删除。游客生成的临时行程保存在当前浏览器标签页。
3. 管理员登录后可通过导航栏进入「后台管理」。总览显示统计与最近记录，用户管理支持按角色和状态筛选，行程管理支持按目的地或所属账号查询。停用账号会撤销其登录会话，并保留已保存的行程。

### 创建管理员

在 Windows 上，从项目根目录执行以下命令，按提示输入用户名和至少 12 个字符的密码。

```powershell
cd backend
.\venv\Scripts\python.exe create_admin.py
```

Linux 或 macOS 用户在 `backend` 目录中激活虚拟环境后运行 `python create_admin.py`。创建完成后，用管理员账号登录并访问 [后台总览](http://localhost:5173/admin)。

### 数据持久化

后端首次启动时会创建数据库。账号、登录会话和行程均保存在 SQLite 文件中。部署时将数据库放在持久化存储上，定期备份。迁移或重新部署时，用 `DATABASE_PATH` 指向恢复后的数据库，以继续使用已有账号和行程。

## 生产部署

建议使用 Nginx 提供 `frontend/dist` 和 HTTPS，将 `/api/` 转发到监听 `127.0.0.1:8000` 的 FastAPI。前端配置单页应用回退到 `index.html`，以支持直接打开或刷新 `/admin`、`/history` 等页面。后端可用 systemd 管理，从 `backend` 目录运行以下命令。

```bash
./venv/bin/python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
```

部署到华为云时，可使用 ECS 运行服务，并将 SQLite 保存在加密的 EVS 数据盘上。公网入口由 Nginx 或接入的 WAF 提供，SSH 来源限制为管理地址。

公开访问前，应为生成行程接口配置频率和并发限制，启用 HTTPS 安全 Cookie，设置数据库与备份的访问权限。当前 SQLite 由标准驱动读写，数据库文件级加密需另行配置；高德地图 JS API 的生产接入应使用[高德服务端代理模式](https://lbs.amap.com/api/javascript-api-v2/guide/abc/jscode)。

## API 文档与测试

启动本地后端后，可访问 [Swagger UI](http://localhost:8000/docs) 或 [ReDoc](http://localhost:8000/redoc)。

| 接口 | 用途 |
| --- | --- |
| `GET /health` | 检查后端服务状态 |
| `POST /api/trip/plan` | 生成旅行计划 |
| `POST /api/auth/register`、`POST /api/auth/login` | 注册、登录 |
| `GET /api/history` | 查询当前账号的行程历史 |
| `GET /api/admin/overview` | 查询后台总览 |
| `GET /api/admin/users`、`GET /api/admin/trips` | 查询后台用户和行程列表 |

在 `frontend` 目录运行 `npm run build` 进行类型检查和前端构建。在 `backend` 目录激活虚拟环境后，运行 `python -m unittest discover -s tests -v` 执行后端集成测试。

## 项目结构

```text
helloagents-trip-planner/
├── backend/
│   ├── app/
│   │   ├── agents/             # 行程规划智能体
│   │   ├── api/routes/         # 规划、账号、历史和后台接口
│   │   ├── models/             # 请求和响应模型
│   │   ├── services/           # 地图、模型和图片服务
│   │   ├── auth.py             # 密码哈希和会话校验
│   │   └── storage.py          # SQLite 存储
│   ├── tests/                  # 后端集成测试
│   └── create_admin.py         # 管理员创建脚本
├── frontend/
│   └── src/views/              # 旅行页面和后台管理页面
├── start.py                    # Windows 启动脚本
└── stop.py                     # Windows 停止脚本
```

## 许可证

CC BY-NC-SA 4.0。

## 相关项目

- [HelloAgents 教程](https://github.com/datawhalechina/Hello-Agents)
- [HelloAgents 框架](https://github.com/jjyaoao/HelloAgents)
- [高德地图开放平台](https://lbs.amap.com/)
- [amap-mcp-server](https://github.com/sugarforever/amap-mcp-server)
